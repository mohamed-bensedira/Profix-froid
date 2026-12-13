"""Génération des maintenances préventives (partagée par l'API et le planificateur)."""
from __future__ import annotations

import asyncio
import calendar
import logging
from datetime import date, datetime
from secrets import token_hex
from zoneinfo import ZoneInfo

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.db.session import SessionLocal
from app.models import (
    ContractStatus,
    Intervention,
    InterventionLog,
    InterventionPriority,
    InterventionStatus,
    ServiceContract,
    User,
    UserRole,
)

logger = logging.getLogger("profix.scheduler")
LOCAL_TZ = ZoneInfo("Africa/Algiers")


def add_months(value: date, months: int) -> date:
    month_index = value.month - 1 + months
    year = value.year + month_index // 12
    month = month_index % 12 + 1
    day = min(value.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def generate_for_contract(db: Session, contract: ServiceContract, actor_user_id: int, months_ahead: int) -> list[Intervention]:
    """Crée (sans commit) les visites manquantes ; idempotent grâce à (contrat, équipement, échéance)."""
    today = datetime.now(LOCAL_TZ).date()
    horizon = min(add_months(today, months_ahead), contract.end_date)
    created: list[Intervention] = []
    for equipment in contract.equipment:
        base = (
            equipment.next_maintenance_at.astimezone(LOCAL_TZ).date() if equipment.next_maintenance_at
            else equipment.last_maintenance_at.astimezone(LOCAL_TZ).date() if equipment.last_maintenance_at
            else contract.start_date
        )
        due = base if base >= today else add_months(base, contract.visit_frequency_months)
        while due < today:
            due = add_months(due, contract.visit_frequency_months)
        while due <= horizon:
            existing = db.query(Intervention.id).filter(
                Intervention.contract_id == contract.id,
                Intervention.equipment_id == equipment.id,
                Intervention.maintenance_due_date == due,
            ).first()
            if not existing:
                intervention = Intervention(
                    reference=f"PF-MNT-{due:%y%m%d}-{token_hex(3).upper()}",
                    customer_id=contract.customer_id,
                    equipment_id=equipment.id,
                    created_by_user_id=actor_user_id,
                    title=f"Maintenance préventive — {equipment.label}",
                    description=f"Visite générée depuis le contrat {contract.reference}.",
                    priority=InterventionPriority.NORMAL,
                    status=InterventionStatus.REQUESTED,
                    contract_id=contract.id,
                    maintenance_due_date=due,
                )
                db.add(intervention)
                db.flush()
                db.add(InterventionLog(
                    intervention_id=intervention.id, actor_user_id=actor_user_id,
                    from_status=None, to_status=InterventionStatus.REQUESTED,
                    note=f"Visite préventive due le {due.isoformat()}",
                ))
                created.append(intervention)
            due = add_months(due, contract.visit_frequency_months)
    return created


def run_scheduled_generation(session_factory=SessionLocal) -> int:
    """Passe sur tous les contrats actifs. Retourne le nombre de visites créées."""
    db = session_factory()
    total = 0
    try:
        actor = db.query(User).filter(User.role == UserRole.ADMIN, User.is_active.is_(True)).order_by(User.id).first()
        if not actor:
            logger.warning("Planificateur : aucun administrateur actif, génération ignorée")
            return 0
        today = datetime.now(LOCAL_TZ).date()
        contracts = db.query(ServiceContract).options(joinedload(ServiceContract.equipment)).filter(
            ServiceContract.status == ContractStatus.ACTIVE, ServiceContract.end_date >= today,
        ).all()
        for contract in contracts:
            try:
                created = generate_for_contract(db, contract, actor.id, settings.scheduler_months_ahead) if contract.equipment else []
                db.commit()
                total += len(created)
            except IntegrityError:
                db.rollback()  # un autre processus a généré la même visite : sans conséquence
            except Exception:
                db.rollback()
                logger.exception("Planificateur : échec sur le contrat %s", contract.reference)
        if total:
            logger.info("Planificateur : %s visite(s) préventive(s) créée(s)", total)
        return total
    finally:
        db.close()


def run_scheduled_subscriptions() -> int:
    """Import tardif pour éviter un cycle d'imports entre les deux services."""
    from app.services.subscriptions import run_scheduled_subscriptions as run

    return run()


async def scheduler_loop() -> None:
    interval = settings.scheduler_interval_minutes * 60
    while True:
        try:
            await asyncio.to_thread(run_scheduled_generation)
        except Exception:
            logger.exception("Planificateur : erreur inattendue")
        try:
            await asyncio.to_thread(run_scheduled_subscriptions)
        except Exception:
            logger.exception("Planificateur : échec de la facturation d'abonnement")
        await asyncio.sleep(interval)
