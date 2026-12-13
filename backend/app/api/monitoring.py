"""Relevés de température : saisie manuelle, envoi par capteur (clé d'appareil), synthèse de surveillance."""
from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.audit import audit
from app.core.deps import admin_or_manager, get_current_user, get_db
from app.models import Customer, Equipment, EquipmentStatus, TemperatureReading, User, UserRole
from app.schemas import IngestKeyRead, MonitoringItem, ReadingCreate, ReadingRead, ReadingResult
from app.services.monitoring import STALE_AFTER, is_out_of_range, open_alert, record_reading

router = APIRouter(tags=["monitoring"])
MAX_FUTURE = timedelta(minutes=5)
MAX_HISTORY = timedelta(days=7)


def _scoped_equipment(db: Session, equipment_id: int, user: User) -> Equipment:
    equipment = db.get(Equipment, equipment_id)
    customer = db.get(Customer, equipment.customer_id) if equipment else None
    if not equipment or not customer or (user.role != UserRole.ADMIN and customer.branch_id != user.branch_id):
        raise HTTPException(status_code=404, detail="Équipement introuvable")
    return equipment


def _check_time(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    when = value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    now = datetime.now(timezone.utc)
    if when - now > MAX_FUTURE:
        raise HTTPException(status_code=422, detail="La date du relevé est dans le futur")
    if now - when > MAX_HISTORY:
        raise HTTPException(status_code=422, detail="La date du relevé est trop ancienne (7 jours maximum)")
    return when


def _result(reading, alert, created) -> dict:
    return {"reading": reading, "out_of_range": reading.out_of_range, "alert_intervention_id": alert.id if alert else None, "alert_created": created}


@router.post("/equipment/{equipment_id}/readings", response_model=ReadingResult, status_code=201)
def add_manual_reading(equipment_id: int, payload: ReadingCreate, request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    equipment = _scoped_equipment(db, equipment_id, user)
    if equipment.status != EquipmentStatus.ACTIVE:
        raise HTTPException(status_code=409, detail="Cet équipement n'est pas actif")
    reading, alert, created = record_reading(db, equipment, payload.value_c, source="manual", creator_user_id=user.id, recorded_at=_check_time(payload.recorded_at))
    if created:
        audit(db, request, user, "temperature.alert", "equipment", equipment.id, {"value_c": str(payload.value_c), "intervention_id": alert.id}, branch_id=user.branch_id)
    db.commit()
    db.refresh(reading)
    return _result(reading, alert, created)


@router.post("/ingest/readings", response_model=ReadingResult, status_code=201)
def ingest_reading(payload: ReadingCreate, request: Request, x_device_key: str = Header(default="", alias="X-Device-Key"), db: Session = Depends(get_db)):
    """Point d'entrée pour un capteur / une passerelle : la clé identifie l'équipement (aucune session)."""
    if len(x_device_key) < 32:
        raise HTTPException(status_code=401, detail="Clé d'appareil invalide")
    digest = hashlib.sha256(x_device_key.encode("utf-8")).hexdigest()
    equipment = db.scalar(select(Equipment).where(Equipment.ingest_key_hash == digest))
    if not equipment or equipment.status != EquipmentStatus.ACTIVE:
        raise HTTPException(status_code=401, detail="Clé d'appareil invalide")
    reading, alert, created = record_reading(db, equipment, payload.value_c, source="device", creator_user_id=equipment.ingest_key_user_id, recorded_at=_check_time(payload.recorded_at))
    if created:
        audit(db, request, None, "temperature.alert", "equipment", equipment.id, {"value_c": str(payload.value_c), "intervention_id": alert.id, "source": "device"}, actor_email="capteur", branch_id=None)
    db.commit()
    db.refresh(reading)
    return _result(reading, alert, created)


@router.post("/equipment/{equipment_id}/ingest-key", response_model=IngestKeyRead)
def rotate_ingest_key(equipment_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(admin_or_manager)):
    """Génère (ou remplace) la clé du capteur. Elle n'est affichée qu'une seule fois."""
    equipment = _scoped_equipment(db, equipment_id, user)
    key = secrets.token_urlsafe(32)
    equipment.ingest_key_hash = hashlib.sha256(key.encode("utf-8")).hexdigest()
    equipment.ingest_key_user_id = user.id
    audit(db, request, user, "equipment.ingest_key", "equipment", equipment.id, None, branch_id=user.branch_id)
    db.commit()
    return {"equipment_id": equipment.id, "key": key}


@router.delete("/equipment/{equipment_id}/ingest-key", status_code=204)
def revoke_ingest_key(equipment_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(admin_or_manager)):
    equipment = _scoped_equipment(db, equipment_id, user)
    equipment.ingest_key_hash = None
    equipment.ingest_key_user_id = None
    audit(db, request, user, "equipment.ingest_key_revoked", "equipment", equipment.id, None, branch_id=user.branch_id)
    db.commit()


@router.get("/equipment/{equipment_id}/readings", response_model=list[ReadingRead])
def list_readings(equipment_id: int, hours: int = Query(default=24, ge=1, le=168), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    equipment = _scoped_equipment(db, equipment_id, user)
    since = datetime.now(timezone.utc) - timedelta(hours=hours)
    return db.scalars(select(TemperatureReading).where(TemperatureReading.equipment_id == equipment.id, TemperatureReading.recorded_at >= since).order_by(TemperatureReading.recorded_at)).all()


@router.get("/monitoring/summary", response_model=list[MonitoringItem])
def monitoring_summary(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    query = (
        select(Equipment, Customer.branch_id).join(Customer, Customer.id == Equipment.customer_id)
        .where(Equipment.status == EquipmentStatus.ACTIVE, (Equipment.temp_min_c.is_not(None)) | (Equipment.temp_max_c.is_not(None)))
        .order_by(Equipment.label)
    )
    if user.role != UserRole.ADMIN:
        query = query.where(Customer.branch_id == user.branch_id)
    rows = db.execute(query).all()
    latest_ids = {}
    if rows:
        ids = [eq.id for eq, _ in rows]
        sub = select(func.max(TemperatureReading.id)).where(TemperatureReading.equipment_id.in_(ids)).group_by(TemperatureReading.equipment_id)
        for reading in db.scalars(select(TemperatureReading).where(TemperatureReading.id.in_(sub))):
            latest_ids[reading.equipment_id] = reading
    now = datetime.now(timezone.utc)
    items = []
    for equipment, _branch in rows:
        last = latest_ids.get(equipment.id)
        alert = open_alert(db, equipment.id)
        if last is None:
            state = "no_data"
        elif alert is not None or is_out_of_range(equipment, last.value_c):
            state = "alert"
        elif now - last.recorded_at > STALE_AFTER:
            state = "stale"
        else:
            state = "ok"
        items.append({
            "equipment_id": equipment.id, "label": equipment.label, "customer_id": equipment.customer_id, "location": equipment.location,
            "temp_min_c": equipment.temp_min_c, "temp_max_c": equipment.temp_max_c,
            "last_value_c": last.value_c if last else None, "last_at": last.recorded_at if last else None,
            "state": state, "open_alert_intervention_id": alert.id if alert else None,
        })
    order = {"alert": 0, "stale": 1, "no_data": 2, "ok": 3}
    items.sort(key=lambda i: (order[i["state"]], i["label"]))
    return items
