"""Facturation mensuelle des abonnements (contrats actifs).

Un brouillon par contrat et par mois. L'unicité est garantie par l'index partiel
``uq_invoice_contract_period`` et par une vérification avant création.
"""
from __future__ import annotations

import calendar
import logging
from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.db.session import SessionLocal
from app.models import (
    ContractStatus,
    Customer,
    Invoice,
    InvoiceLine,
    InvoiceStatus,
    ServiceContract,
    User,
    UserRole,
)
from app.services.billing import compute_totals, money

logger = logging.getLogger("profix.subscriptions")
LOCAL_TZ = ZoneInfo("Africa/Algiers")
MONTHS_FR = (
    "janvier", "février", "mars", "avril", "mai", "juin",
    "juillet", "août", "septembre", "octobre", "novembre", "décembre",
)


def period_of(value: date | None = None) -> tuple[date, date]:
    """Premier et dernier jour du mois de ``value`` (mois courant par défaut)."""
    reference = value or datetime.now(LOCAL_TZ).date()
    first = reference.replace(day=1)
    return first, first.replace(day=calendar.monthrange(first.year, first.month)[1])


def subscription_invoice_exists(db: Session, contract_id: int, period_start: date) -> bool:
    return db.query(Invoice.id).filter(
        Invoice.contract_id == contract_id,
        Invoice.period_start == period_start,
        Invoice.status != InvoiceStatus.CANCELLED,
    ).first() is not None


def eligible_contracts(db: Session, period_start: date, period_end: date, branch_id: int | None = None) -> list[ServiceContract]:
    """Contrats actifs dont la période couvre au moins un jour du mois demandé."""
    query = db.query(ServiceContract).options(joinedload(ServiceContract.customer)).filter(
        ServiceContract.status == ContractStatus.ACTIVE,
        ServiceContract.start_date <= period_end,
        ServiceContract.end_date >= period_start,
    )
    if branch_id is not None:
        query = query.join(Customer, Customer.id == ServiceContract.customer_id).filter(Customer.branch_id == branch_id)
    return query.order_by(ServiceContract.reference).all()


def prorated_amount(contract: ServiceContract, period_start: date, period_end: date) -> tuple[Decimal, int, int]:
    """Montant HT du mois : plein tarif si le contrat couvre tout le mois, sinon prorata.

    Retourne (montant HT, jours facturés, jours du mois).
    """
    first = max(contract.start_date, period_start)
    last = min(contract.end_date, period_end)
    days = (last - first).days + 1
    month_days = (period_end - period_start).days + 1
    if days >= month_days:
        return money(contract.monthly_fee), month_days, month_days
    return money(Decimal(contract.monthly_fee) * Decimal(days) / Decimal(month_days)), days, month_days


def build_subscription_invoice(
    db: Session, contract: ServiceContract, actor_user_id: int, period_start: date, period_end: date,
) -> Invoice | None:
    """Ajoute (sans commit) le brouillon du mois ; ``None`` si déjà facturé."""
    if subscription_invoice_exists(db, contract.id, period_start):
        return None
    month_label = f"{MONTHS_FR[period_start.month - 1]} {period_start.year}"
    amount, billed_days, month_days = prorated_amount(contract, period_start, period_end)
    prorata_note = ""
    if billed_days < month_days:
        prorata_note = f" — au prorata ({billed_days}/{month_days} jours)"
    label = f"Abonnement {contract.plan_name} — {month_label} (contrat {contract.reference}){prorata_note}"
    invoice = Invoice(
        customer_id=contract.customer_id,
        branch_id=contract.customer.branch_id,
        contract_id=contract.id,
        period_start=period_start,
        period_end=period_end,
        status=InvoiceStatus.DRAFT,
        tva_rate=settings.default_tva_rate,
        notes=f"{label}.",
        created_by_user_id=actor_user_id,
    )
    invoice.lines.append(InvoiceLine(
        position=0,
        description=label[:300],
        quantity=Decimal("1"),
        unit_price=amount,
    ))
    invoice.subtotal_ht, invoice.tva_amount, invoice.total_ttc = compute_totals(
        ((line.quantity, line.unit_price) for line in invoice.lines), invoice.tva_rate,
    )
    db.add(invoice)
    return invoice


def run_subscription_generation(
    db: Session, actor_user_id: int, period: date | None = None, branch_id: int | None = None,
) -> tuple[list[Invoice], int]:
    """Crée les brouillons manquants du mois. Retourne (créés, déjà facturés)."""
    period_start, period_end = period_of(period)
    created: list[Invoice] = []
    skipped = 0
    for contract in eligible_contracts(db, period_start, period_end, branch_id):
        invoice: Invoice | None = None
        try:
            with db.begin_nested():
                invoice = build_subscription_invoice(db, contract, actor_user_id, period_start, period_end)
                if invoice is not None:
                    db.flush()
        except IntegrityError:
            # Un autre processus a créé la facture du même mois : sans conséquence.
            skipped += 1
            continue
        if invoice is None:
            skipped += 1
        else:
            created.append(invoice)
    return created, skipped


def run_scheduled_subscriptions(session_factory=SessionLocal) -> int:
    """Tâche planifiée : factures d'abonnement du mois courant. Retourne le nombre créé."""
    db = session_factory()
    try:
        actor = db.query(User).filter(User.role == UserRole.ADMIN, User.is_active.is_(True)).order_by(User.id).first()
        if not actor:
            logger.warning("Abonnements : aucun administrateur actif, génération ignorée")
            return 0
        created, _ = run_subscription_generation(db, actor.id)
        db.commit()
        if created:
            logger.info("Abonnements : %s brouillon(s) de facture créé(s)", len(created))
        return len(created)
    finally:
        db.close()
