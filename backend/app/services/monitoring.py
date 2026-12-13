"""Surveillance de température : évaluation d'un relevé et alerte (intervention urgente + e-mail)."""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from secrets import token_hex

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.mail import send_email
from app.models import (
    Customer, Equipment, Intervention, InterventionLog, InterventionPriority, InterventionStatus,
    TemperatureReading, User, UserRole,
)

logger = logging.getLogger("profix.monitoring")
AUTO_SOURCE = "temperature_alert"
OPEN_STATUSES = (InterventionStatus.REQUESTED, InterventionStatus.SCHEDULED, InterventionStatus.IN_PROGRESS)
STALE_AFTER = timedelta(hours=24)


def is_out_of_range(equipment: Equipment, value: Decimal) -> bool:
    if equipment.temp_min_c is not None and value < equipment.temp_min_c:
        return True
    return equipment.temp_max_c is not None and value > equipment.temp_max_c


def open_alert(db: Session, equipment_id: int) -> Intervention | None:
    return db.scalar(
        select(Intervention)
        .where(Intervention.equipment_id == equipment_id, Intervention.auto_source == AUTO_SOURCE, Intervention.status.in_(OPEN_STATUSES))
        .order_by(Intervention.created_at.desc())
    )


def _range_text(equipment: Equipment) -> str:
    low = "—" if equipment.temp_min_c is None else f"{equipment.temp_min_c} °C"
    high = "—" if equipment.temp_max_c is None else f"{equipment.temp_max_c} °C"
    return f"plage admise : {low} à {high}"


def record_reading(
    db: Session, equipment: Equipment, value: Decimal, *, source: str, creator_user_id: int | None, recorded_at: datetime | None = None,
) -> tuple[TemperatureReading, Intervention | None, bool]:
    """Enregistre le relevé. Retourne (relevé, intervention d'alerte ouverte, créée_maintenant)."""
    now = datetime.now(timezone.utc)
    when = recorded_at.astimezone(timezone.utc) if recorded_at and recorded_at.tzinfo else (recorded_at.replace(tzinfo=timezone.utc) if recorded_at else now)
    breach = is_out_of_range(equipment, value)
    reading = TemperatureReading(equipment_id=equipment.id, value_c=value, recorded_at=when, source=source, user_id=creator_user_id if source == "manual" else None, out_of_range=breach)
    db.add(reading)
    alert = open_alert(db, equipment.id) if breach else None
    created = False
    # Une alerte n'est créée que pour un relevé récent (pas pour un rattrapage d'historique) et sans doublon ouvert.
    if breach and alert is None and creator_user_id is not None and (now - when) <= timedelta(hours=2):
        customer = db.get(Customer, equipment.customer_id)
        alert = Intervention(
            reference=f"PF-{now:%y%m%d}-{token_hex(3).upper()}",
            customer_id=equipment.customer_id, equipment_id=equipment.id, created_by_user_id=creator_user_id,
            title=f"Alerte température : {equipment.label}",
            description=f"Relevé de {value} °C hors plage ({_range_text(equipment)}). Source : {'saisie manuelle' if source == 'manual' else 'capteur'}.",
            priority=InterventionPriority.URGENT, status=InterventionStatus.REQUESTED, auto_source=AUTO_SOURCE,
        )
        db.add(alert)
        db.flush()
        db.add(InterventionLog(intervention_id=alert.id, actor_user_id=creator_user_id, from_status=None, to_status=InterventionStatus.REQUESTED, note="Alerte automatique : relevé hors plage"))
        created = True
        _notify(db, equipment, customer, value, alert)
    return reading, alert, created


def _notify(db: Session, equipment: Equipment, customer: Customer | None, value: Decimal, alert: Intervention) -> None:
    if customer is None:
        return
    recipients = db.scalars(select(User).where(User.is_active.is_(True), User.role.in_([UserRole.MANAGER, UserRole.ADMIN]), (User.branch_id == customer.branch_id) | (User.role == UserRole.ADMIN))).all()
    subject = f"[ProFix] Alerte température — {equipment.label} ({customer.company_name})"
    body = f"Un relevé de {value} °C est hors plage ({_range_text(equipment)}).\nClient : {customer.company_name}\nÉquipement : {equipment.label}\nIntervention urgente créée : {alert.reference}\n"
    for user in recipients:
        try:
            send_email(user.email, subject, body)
        except Exception:  # l'alerte reste créée même si l'e-mail échoue
            logger.exception("Échec de notification pour %s", user.email)
