"""Devis, factures, paiements, PDF et exports comptables."""
from __future__ import annotations

import csv
import io
from datetime import date, datetime, timedelta
from decimal import Decimal
from math import ceil
from xml.sax.saxutils import escape
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import StreamingResponse
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.audit import audit
from app.core.config import settings
from app.core.deps import admin_or_manager, get_db
from app.models import (
    Customer,
    Intervention,
    InterventionPart,
    InterventionStatus,
    Invoice,
    InvoiceLine,
    InvoiceStatus,
    Payment,
    Quote,
    QuoteLine,
    QuoteStatus,
    User,
    UserRole,
)
from app.schemas import (
    InvoiceCancel,
    InvoiceCreate,
    InvoiceFromIntervention,
    InvoiceRead,
    InvoiceSummary,
    InvoiceUpdate,
    Page,
    PaymentCreate,
    QuoteCreate,
    QuoteRead,
    QuoteStatusUpdate,
    QuoteUpdate,
    SubscriptionInvoicingRequest,
    SubscriptionPreview,
    SubscriptionPreviewItem,
    SubscriptionRun,
)
from app.services.billing import compute_totals, money, next_number
from app.services.subscriptions import (
    eligible_contracts,
    period_of,
    prorated_amount,
    run_subscription_generation,
    subscription_invoice_exists,
)

router = APIRouter()
export_router = APIRouter()  # inclus AVANT /customers/{id} pour éviter la capture de "export.csv"
LOCAL_TZ = ZoneInfo("Africa/Algiers")
OPEN_INVOICE_STATES = (InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID)


def today_local() -> date:
    return datetime.now(LOCAL_TZ).date()


def _page(items, total: int, page: int, page_size: int):
    return {"items": items, "total": total, "page": page, "page_size": page_size, "pages": ceil(total / page_size) if total else 0}


# ------------------------------------------------------------------ accès ------------------------------------------------------------------

def get_customer_for(db: Session, customer_id: int, user: User) -> Customer:
    customer = db.get(Customer, customer_id)
    if not customer or (user.role != UserRole.ADMIN and customer.branch_id != user.branch_id):
        raise HTTPException(status_code=404, detail="Client introuvable")
    if not customer.is_active:
        raise HTTPException(status_code=422, detail="Ce client est désactivé")
    return customer


def check_branch(doc, user: User, label: str) -> None:
    if user.role != UserRole.ADMIN and doc.branch_id != user.branch_id:
        raise HTTPException(status_code=404, detail=f"{label} introuvable")


def load_invoice(db: Session, invoice_id: int, user: User, *, lock: bool = False) -> Invoice:
    query = db.query(Invoice).options(joinedload(Invoice.lines), joinedload(Invoice.payments), joinedload(Invoice.customer)).filter(Invoice.id == invoice_id)
    if lock:
        query = query.with_for_update(of=Invoice)
    invoice = query.first()
    if not invoice:
        raise HTTPException(status_code=404, detail="Facture introuvable")
    check_branch(invoice, user, "Facture")
    return invoice


def load_quote(db: Session, quote_id: int, user: User) -> Quote:
    quote = db.query(Quote).options(joinedload(Quote.lines), joinedload(Quote.customer)).filter(Quote.id == quote_id).first()
    if not quote:
        raise HTTPException(status_code=404, detail="Devis introuvable")
    check_branch(quote, user, "Devis")
    return quote


# ------------------------------------------------------------------ sérialisation ------------------------------------------------------------------

def is_overdue(invoice: Invoice) -> bool:
    return invoice.status in OPEN_INVOICE_STATES and invoice.due_date is not None and invoice.due_date < today_local()


def summary(invoice: Invoice) -> dict:
    return {
        "id": invoice.id, "number": invoice.number, "status": invoice.status,
        "customer_id": invoice.customer_id, "customer_name": invoice.bill_to_name or invoice.customer.company_name,
        "intervention_id": invoice.intervention_id, "issue_date": invoice.issue_date, "due_date": invoice.due_date,
        "contract_id": invoice.contract_id, "period_start": invoice.period_start, "period_end": invoice.period_end,
        "total_ttc": invoice.total_ttc, "amount_paid": invoice.amount_paid,
        "balance_due": money(invoice.total_ttc - invoice.amount_paid) if invoice.status != InvoiceStatus.CANCELLED else Decimal("0.00"),
        "overdue": is_overdue(invoice),
    }


def serialize_invoice(invoice: Invoice) -> InvoiceRead:
    data = summary(invoice)
    data.update({
        "tva_rate": invoice.tva_rate, "subtotal_ht": invoice.subtotal_ht, "tva_amount": invoice.tva_amount, "notes": invoice.notes,
        "quote_id": invoice.quote_id, "bill_to_name": invoice.bill_to_name, "bill_to_address": invoice.bill_to_address,
        "bill_to_nif": invoice.bill_to_nif, "bill_to_rc": invoice.bill_to_rc, "bill_to_nis": invoice.bill_to_nis, "bill_to_ai": invoice.bill_to_ai,
        "cancel_reason": invoice.cancel_reason, "lines": invoice.lines, "payments": invoice.payments,
        "created_at": invoice.created_at, "updated_at": invoice.updated_at,
    })
    return InvoiceRead.model_validate(data)


def serialize_quote(db: Session, quote: Quote) -> QuoteRead:
    invoice_id = db.query(Invoice.id).filter(Invoice.quote_id == quote.id, Invoice.status != InvoiceStatus.CANCELLED).scalar()
    return QuoteRead.model_validate({
        "id": quote.id, "number": quote.number, "customer_id": quote.customer_id, "customer_name": quote.customer.company_name,
        "status": quote.status, "issue_date": quote.issue_date, "valid_until": quote.valid_until, "tva_rate": quote.tva_rate,
        "subtotal_ht": quote.subtotal_ht, "tva_amount": quote.tva_amount, "total_ttc": quote.total_ttc, "notes": quote.notes,
        "invoice_id": invoice_id, "lines": quote.lines, "created_at": quote.created_at, "updated_at": quote.updated_at,
    })


def _apply_lines(doc, line_model, lines_in) -> None:
    doc.lines.clear()
    for position, line in enumerate(lines_in):
        doc.lines.append(line_model(position=position, description=line.description, quantity=line.quantity, unit_price=line.unit_price))


def _recompute(doc) -> None:
    doc.subtotal_ht, doc.tva_amount, doc.total_ttc = compute_totals(((line.quantity, line.unit_price) for line in doc.lines), doc.tva_rate)


# ------------------------------------------------------------------ devis ------------------------------------------------------------------

@router.get("/quotes", response_model=Page[QuoteRead])
def list_quotes(
    status: QuoteStatus | None = None, customer_id: int | None = None, q: str | None = None,
    page: int = Query(default=1, ge=1), page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db), user: User = Depends(admin_or_manager),
):
    query = db.query(Quote).options(joinedload(Quote.lines), joinedload(Quote.customer))
    if user.role != UserRole.ADMIN:
        query = query.filter(Quote.branch_id == user.branch_id)
    if status:
        query = query.filter(Quote.status == status)
    if customer_id:
        query = query.filter(Quote.customer_id == customer_id)
    if q:
        query = query.filter(Quote.number.ilike(f"%{q.strip()}%"))
    total = query.count()
    rows = query.order_by(Quote.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return _page([serialize_quote(db, row) for row in rows], total, page, page_size)


@router.post("/quotes", response_model=QuoteRead, status_code=201)
def create_quote(payload: QuoteCreate, request: Request, db: Session = Depends(get_db), user: User = Depends(admin_or_manager)):
    customer = get_customer_for(db, payload.customer_id, user)
    issue = today_local()
    quote = Quote(
        number=next_number(db, "quote", "DV", issue.year), customer_id=customer.id, branch_id=customer.branch_id,
        status=QuoteStatus.DRAFT, issue_date=issue, valid_until=payload.valid_until or issue + timedelta(days=settings.quote_validity_days),
        tva_rate=payload.tva_rate if payload.tva_rate is not None else settings.default_tva_rate, notes=payload.notes, created_by_user_id=user.id,
    )
    if quote.valid_until < issue:
        raise HTTPException(status_code=422, detail="La date de validité ne peut pas être passée")
    _apply_lines(quote, QuoteLine, payload.lines)
    _recompute(quote)
    db.add(quote)
    db.flush()
    audit(db, request, user, "quote.create", "quote", quote.id, {"number": quote.number, "total_ttc": quote.total_ttc})
    db.commit()
    return serialize_quote(db, load_quote(db, quote.id, user))


@router.get("/quotes/{quote_id}", response_model=QuoteRead)
def get_quote(quote_id: int, db: Session = Depends(get_db), user: User = Depends(admin_or_manager)):
    return serialize_quote(db, load_quote(db, quote_id, user))


@router.patch("/quotes/{quote_id}", response_model=QuoteRead)
def update_quote(quote_id: int, payload: QuoteUpdate, request: Request, db: Session = Depends(get_db), user: User = Depends(admin_or_manager)):
    quote = load_quote(db, quote_id, user)
    if quote.status != QuoteStatus.DRAFT:
        raise HTTPException(status_code=422, detail="Seul un devis brouillon peut être modifié")
    changes = payload.model_dump(exclude_unset=True, exclude={"lines"})
    if "valid_until" in changes and changes["valid_until"] is not None:
        if changes["valid_until"] < quote.issue_date:
            raise HTTPException(status_code=422, detail="La date de validité précède la date du devis")
        quote.valid_until = changes["valid_until"]
    if changes.get("tva_rate") is not None:
        quote.tva_rate = changes["tva_rate"]
    if "notes" in changes:
        quote.notes = changes["notes"]
    if payload.lines is not None:
        _apply_lines(quote, QuoteLine, payload.lines)
    _recompute(quote)
    audit(db, request, user, "quote.update", "quote", quote.id, {"number": quote.number})
    db.commit()
    return serialize_quote(db, load_quote(db, quote_id, user))


QUOTE_TRANSITIONS = {
    QuoteStatus.DRAFT: {QuoteStatus.SENT},
    QuoteStatus.SENT: {QuoteStatus.ACCEPTED, QuoteStatus.REJECTED},
}


@router.post("/quotes/{quote_id}/status", response_model=QuoteRead)
def change_quote_status(quote_id: int, payload: QuoteStatusUpdate, request: Request, db: Session = Depends(get_db), user: User = Depends(admin_or_manager)):
    quote = load_quote(db, quote_id, user)
    if payload.status not in QUOTE_TRANSITIONS.get(quote.status, set()):
        raise HTTPException(status_code=422, detail=f"Transition impossible : {quote.status.value} → {payload.status.value}")
    if payload.status == QuoteStatus.ACCEPTED and quote.valid_until < today_local():
        raise HTTPException(status_code=422, detail="Ce devis a expiré")
    old = quote.status
    quote.status = payload.status
    audit(db, request, user, "quote.status", "quote", quote.id, {"from": old.value, "to": payload.status.value})
    db.commit()
    return serialize_quote(db, load_quote(db, quote_id, user))


@router.post("/quotes/{quote_id}/invoice", response_model=InvoiceRead, status_code=201)
def invoice_from_quote(quote_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(admin_or_manager)):
    quote = load_quote(db, quote_id, user)
    if quote.status != QuoteStatus.ACCEPTED:
        raise HTTPException(status_code=422, detail="Seul un devis accepté peut être facturé")
    if db.query(Invoice.id).filter(Invoice.quote_id == quote.id, Invoice.status != InvoiceStatus.CANCELLED).first():
        raise HTTPException(status_code=409, detail="Ce devis a déjà été facturé")
    invoice = Invoice(
        customer_id=quote.customer_id, branch_id=quote.branch_id, quote_id=quote.id, status=InvoiceStatus.DRAFT,
        tva_rate=quote.tva_rate, notes=quote.notes, created_by_user_id=user.id,
    )
    for position, line in enumerate(quote.lines):
        invoice.lines.append(InvoiceLine(position=position, description=line.description, quantity=line.quantity, unit_price=line.unit_price))
    _recompute(invoice)
    db.add(invoice)
    db.flush()
    audit(db, request, user, "invoice.create", "invoice", invoice.id, {"from_quote": quote.number})
    db.commit()
    return serialize_invoice(load_invoice(db, invoice.id, user))


# ------------------------------------------------------------------ factures ------------------------------------------------------------------

def _csv_safe(value) -> str:
    text = "" if value is None else str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


def _fr(value: Decimal) -> str:
    return f"{Decimal(value):.2f}".replace(".", ",")


def _invoice_query(db: Session, user: User, status, customer_id, q, date_from, date_to, overdue):
    query = db.query(Invoice).options(joinedload(Invoice.customer))
    if user.role != UserRole.ADMIN:
        query = query.filter(Invoice.branch_id == user.branch_id)
    if status:
        query = query.filter(Invoice.status == status)
    if customer_id:
        query = query.filter(Invoice.customer_id == customer_id)
    if q:
        term = f"%{q.strip()}%"
        query = query.filter(or_(Invoice.number.ilike(term), Invoice.bill_to_name.ilike(term)))
    if date_from:
        query = query.filter(Invoice.issue_date >= date_from)
    if date_to:
        query = query.filter(Invoice.issue_date <= date_to)
    if overdue:
        query = query.filter(Invoice.status.in_(OPEN_INVOICE_STATES), Invoice.due_date < today_local())
    return query


@router.get("/invoices/export.csv")
def export_invoices_csv(
    status: InvoiceStatus | None = None, date_from: date | None = None, date_to: date | None = None,
    request: Request = None, db: Session = Depends(get_db), user: User = Depends(admin_or_manager),
):
    rows = _invoice_query(db, user, status, None, None, date_from, date_to, False).filter(Invoice.status != InvoiceStatus.DRAFT).order_by(Invoice.issue_date, Invoice.number).limit(50000).all()
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";", lineterminator="\r\n")
    writer.writerow(["Numéro", "Date", "Échéance", "Client", "NIF", "RC", "NIS", "AI", "Total HT", "Taux TVA %", "TVA", "Total TTC", "Payé", "Reste dû", "Statut"])
    for inv in rows:
        data = summary(inv)
        writer.writerow([_csv_safe(v) for v in [
            inv.number, inv.issue_date, inv.due_date, inv.bill_to_name, inv.bill_to_nif, inv.bill_to_rc, inv.bill_to_nis, inv.bill_to_ai,
            _fr(inv.subtotal_ht), _fr(inv.tva_rate), _fr(inv.tva_amount), _fr(inv.total_ttc), _fr(inv.amount_paid), _fr(data["balance_due"]), inv.status.value,
        ]])
    audit(db, request, user, "invoice.export", "invoice", None, {"rows": len(rows)})
    db.commit()
    content = "﻿" + buffer.getvalue()
    return Response(content=content, media_type="text/csv; charset=utf-8", headers={"Content-Disposition": 'attachment; filename="factures.csv"'})


@export_router.get("/customers/export.csv")
def export_customers_csv(request: Request = None, db: Session = Depends(get_db), user: User = Depends(admin_or_manager)):
    query = db.query(Customer)
    if user.role != UserRole.ADMIN:
        query = query.filter(Customer.branch_id == user.branch_id)
    rows = query.order_by(Customer.company_name).limit(50000).all()
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";", lineterminator="\r\n")
    writer.writerow(["Entreprise", "Contact", "Téléphone", "E-mail", "Adresse", "Ville", "NIF", "RC", "NIS", "AI", "Actif"])
    for c in rows:
        writer.writerow([_csv_safe(v) for v in [c.company_name, c.contact_name, c.phone, c.email, c.address, c.city, c.nif, c.rc_number, c.nis, c.tax_article, "oui" if c.is_active else "non"]])
    audit(db, request, user, "customer.export", "customer", None, {"rows": len(rows)})
    db.commit()
    return Response(content="﻿" + buffer.getvalue(), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": 'attachment; filename="clients.csv"'})


@router.get("/invoices", response_model=Page[InvoiceSummary])
def list_invoices(
    status: InvoiceStatus | None = None, customer_id: int | None = None, q: str | None = None,
    date_from: date | None = None, date_to: date | None = None, overdue: bool = False,
    page: int = Query(default=1, ge=1), page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db), user: User = Depends(admin_or_manager),
):
    query = _invoice_query(db, user, status, customer_id, q, date_from, date_to, overdue)
    total = query.count()
    rows = query.order_by(Invoice.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return _page([summary(row) for row in rows], total, page, page_size)


@router.post("/invoices", response_model=InvoiceRead, status_code=201)
def create_invoice(payload: InvoiceCreate, request: Request, db: Session = Depends(get_db), user: User = Depends(admin_or_manager)):
    customer = get_customer_for(db, payload.customer_id, user)
    invoice = Invoice(
        customer_id=customer.id, branch_id=customer.branch_id, status=InvoiceStatus.DRAFT, due_date=payload.due_date,
        tva_rate=payload.tva_rate if payload.tva_rate is not None else settings.default_tva_rate, notes=payload.notes, created_by_user_id=user.id,
    )
    _apply_lines(invoice, InvoiceLine, payload.lines)
    _recompute(invoice)
    db.add(invoice)
    db.flush()
    audit(db, request, user, "invoice.create", "invoice", invoice.id, {"manual": True})
    db.commit()
    return serialize_invoice(load_invoice(db, invoice.id, user))


@router.post("/interventions/{intervention_id}/invoice", response_model=InvoiceRead, status_code=201)
def invoice_from_intervention(
    intervention_id: int, payload: InvoiceFromIntervention, request: Request,
    db: Session = Depends(get_db), user: User = Depends(admin_or_manager),
):
    intervention = db.query(Intervention).options(joinedload(Intervention.customer)).filter(Intervention.id == intervention_id).first()
    if not intervention:
        raise HTTPException(status_code=404, detail="Intervention introuvable")
    customer = intervention.customer
    if user.role != UserRole.ADMIN and customer.branch_id != user.branch_id:
        raise HTTPException(status_code=404, detail="Intervention introuvable")
    if intervention.status != InterventionStatus.COMPLETED:
        raise HTTPException(status_code=422, detail="Seule une intervention clôturée peut être facturée")
    if db.query(Invoice.id).filter(Invoice.intervention_id == intervention.id, Invoice.status != InvoiceStatus.CANCELLED).first():
        raise HTTPException(status_code=409, detail="Cette intervention est déjà facturée")
    invoice = Invoice(
        customer_id=customer.id, branch_id=customer.branch_id, intervention_id=intervention.id, status=InvoiceStatus.DRAFT,
        due_date=payload.due_date, tva_rate=payload.tva_rate if payload.tva_rate is not None else settings.default_tva_rate,
        notes=payload.notes, created_by_user_id=user.id,
    )
    position = 0
    if intervention.amount and intervention.amount > 0:
        invoice.lines.append(InvoiceLine(position=position, description=f"Intervention {intervention.reference} — {intervention.title}", quantity=Decimal("1"), unit_price=intervention.amount))
        position += 1
    parts = db.query(InterventionPart).options(joinedload(InterventionPart.part)).filter(InterventionPart.intervention_id == intervention.id).all()
    for item in parts:
        invoice.lines.append(InvoiceLine(position=position, description=f"{item.part.sku} · {item.part.name}", quantity=item.quantity, unit_price=item.unit_price))
        position += 1
    if not invoice.lines:
        raise HTTPException(status_code=422, detail="Aucun montant ni pièce à facturer sur cette intervention")
    _recompute(invoice)
    db.add(invoice)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Cette intervention est déjà facturée") from None
    audit(db, request, user, "invoice.create", "invoice", invoice.id, {"intervention": intervention.reference})
    db.commit()
    return serialize_invoice(load_invoice(db, invoice.id, user))


@router.get("/invoices/{invoice_id}", response_model=InvoiceRead)
def get_invoice(invoice_id: int, db: Session = Depends(get_db), user: User = Depends(admin_or_manager)):
    return serialize_invoice(load_invoice(db, invoice_id, user))


@router.patch("/invoices/{invoice_id}", response_model=InvoiceRead)
def update_invoice(invoice_id: int, payload: InvoiceUpdate, request: Request, db: Session = Depends(get_db), user: User = Depends(admin_or_manager)):
    invoice = load_invoice(db, invoice_id, user, lock=True)
    if invoice.status != InvoiceStatus.DRAFT:
        raise HTTPException(status_code=422, detail="Une facture émise n'est plus modifiable")
    changes = payload.model_dump(exclude_unset=True, exclude={"lines"})
    if "due_date" in changes:
        invoice.due_date = changes["due_date"]
    if changes.get("tva_rate") is not None:
        invoice.tva_rate = changes["tva_rate"]
    if "notes" in changes:
        invoice.notes = changes["notes"]
    if payload.lines is not None:
        _apply_lines(invoice, InvoiceLine, payload.lines)
    _recompute(invoice)
    audit(db, request, user, "invoice.update", "invoice", invoice.id)
    db.commit()
    return serialize_invoice(load_invoice(db, invoice_id, user))


@router.delete("/invoices/{invoice_id}", status_code=204)
def delete_draft_invoice(invoice_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(admin_or_manager)):
    invoice = load_invoice(db, invoice_id, user, lock=True)
    if invoice.status != InvoiceStatus.DRAFT:
        raise HTTPException(status_code=422, detail="Seul un brouillon peut être supprimé ; annulez une facture émise")
    audit(db, request, user, "invoice.delete_draft", "invoice", invoice.id)
    db.delete(invoice)
    db.commit()
    return Response(status_code=204)


@router.post("/invoices/{invoice_id}/issue", response_model=InvoiceRead)
def issue_invoice(invoice_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(admin_or_manager)):
    invoice = load_invoice(db, invoice_id, user, lock=True)
    if invoice.status != InvoiceStatus.DRAFT:
        raise HTTPException(status_code=422, detail="Cette facture est déjà émise")
    if settings.app_env == "production" and not settings.legal_identity_configured:
        raise HTTPException(status_code=422, detail="Renseignez les mentions légales de l'entreprise (COMPANY_NAME, COMPANY_NIF, COMPANY_ADDRESS) avant d'émettre une facture")
    if not invoice.lines:
        raise HTTPException(status_code=422, detail="Une facture doit contenir au moins une ligne")
    _recompute(invoice)
    if invoice.total_ttc <= 0:
        raise HTTPException(status_code=422, detail="Le total de la facture doit être supérieur à zéro")
    issue = today_local()
    due = invoice.due_date or issue + timedelta(days=settings.invoice_due_days)
    if due < issue:
        raise HTTPException(status_code=422, detail="L'échéance précède la date d'émission")
    customer = invoice.customer
    invoice.number = next_number(db, "invoice", "FA", issue.year)
    invoice.issue_date = issue
    invoice.due_date = due
    invoice.status = InvoiceStatus.ISSUED
    invoice.bill_to_name = customer.company_name
    invoice.bill_to_address = f"{customer.address}, {customer.city}"[:300]
    invoice.bill_to_nif, invoice.bill_to_rc, invoice.bill_to_nis, invoice.bill_to_ai = customer.nif, customer.rc_number, customer.nis, customer.tax_article
    audit(db, request, user, "invoice.issue", "invoice", invoice.id, {"number": invoice.number, "total_ttc": invoice.total_ttc})
    db.commit()
    return serialize_invoice(load_invoice(db, invoice_id, user))


@router.post("/invoices/{invoice_id}/cancel", response_model=InvoiceRead)
def cancel_invoice(invoice_id: int, payload: InvoiceCancel, request: Request, db: Session = Depends(get_db), user: User = Depends(admin_or_manager)):
    invoice = load_invoice(db, invoice_id, user, lock=True)
    if invoice.status not in OPEN_INVOICE_STATES:
        raise HTTPException(status_code=422, detail="Seule une facture émise peut être annulée")
    if invoice.amount_paid > 0:
        raise HTTPException(status_code=422, detail="Une facture avec paiement ne peut pas être annulée : émettez un avoir avec votre comptable")
    invoice.status = InvoiceStatus.CANCELLED
    invoice.cancelled_at = datetime.now(LOCAL_TZ)
    invoice.cancel_reason = payload.reason.strip()
    audit(db, request, user, "invoice.cancel", "invoice", invoice.id, {"number": invoice.number, "reason": invoice.cancel_reason})
    db.commit()
    return serialize_invoice(load_invoice(db, invoice_id, user))


@router.post("/invoices/{invoice_id}/payments", response_model=InvoiceRead, status_code=201)
def add_payment(invoice_id: int, payload: PaymentCreate, request: Request, db: Session = Depends(get_db), user: User = Depends(admin_or_manager)):
    invoice = load_invoice(db, invoice_id, user, lock=True)
    if invoice.status not in OPEN_INVOICE_STATES:
        raise HTTPException(status_code=422, detail="Cette facture n'accepte pas de paiement")
    amount = money(payload.amount)
    balance = money(invoice.total_ttc - invoice.amount_paid)
    if amount > balance:
        raise HTTPException(status_code=422, detail=f"Le paiement dépasse le solde dû ({balance} DA)")
    paid_on = payload.paid_on or today_local()
    if paid_on > today_local():
        raise HTTPException(status_code=422, detail="La date de paiement ne peut pas être dans le futur")
    invoice.payments.append(Payment(amount=amount, method=payload.method, paid_on=paid_on, reference=payload.reference, recorded_by_user_id=user.id))
    invoice.amount_paid = money(invoice.amount_paid + amount)
    invoice.status = InvoiceStatus.PAID if invoice.amount_paid >= invoice.total_ttc else InvoiceStatus.PARTIALLY_PAID
    audit(db, request, user, "payment.record", "invoice", invoice.id, {"number": invoice.number, "amount": amount, "method": payload.method.value})
    db.commit()
    return serialize_invoice(load_invoice(db, invoice_id, user))


# ------------------------------------------------------------------ abonnements ------------------------------------------------------------------

def _period_from(value: str | None) -> date:
    if not value:
        return today_local()
    return date(int(value[:4]), int(value[5:7]), 1)


def _subscription_scope(user: User) -> int | None:
    return None if user.role == UserRole.ADMIN else user.branch_id


@router.get("/subscriptions/preview", response_model=SubscriptionPreview)
def preview_subscription_invoices(
    period: str | None = Query(default=None, pattern=r"^\d{4}-(0[1-9]|1[0-2])$"),
    db: Session = Depends(get_db), user: User = Depends(admin_or_manager),
):
    start, end = period_of(_period_from(period))
    items = []
    total = Decimal("0.00")
    for contract in eligible_contracts(db, start, end, _subscription_scope(user)):
        already = subscription_invoice_exists(db, contract.id, start)
        amount, _, _ = prorated_amount(contract, start, end)
        items.append(SubscriptionPreviewItem(
            contract_id=contract.id, contract_reference=contract.reference, plan_name=contract.plan_name,
            customer_id=contract.customer_id, customer_name=contract.customer.company_name,
            monthly_fee=money(contract.monthly_fee), amount_ht=amount, already_invoiced=already,
        ))
        if not already:
            total += amount
    return SubscriptionPreview(period_start=start, period_end=end, items=items, total_ht=money(total))


@router.post("/subscriptions/generate", response_model=SubscriptionRun, status_code=201)
def generate_subscription_invoices(
    payload: SubscriptionInvoicingRequest, request: Request,
    db: Session = Depends(get_db), user: User = Depends(admin_or_manager),
):
    start, _ = period_of(_period_from(payload.period))
    created, skipped = run_subscription_generation(db, user.id, start, _subscription_scope(user))
    total = money(sum((invoice.total_ttc for invoice in created), Decimal("0.00")))
    audit(db, request, user, "invoice.generate_subscriptions", "invoice", None, {
        "period_start": start.isoformat(), "created": len(created), "skipped": skipped,
    })
    db.commit()
    return SubscriptionRun(
        period_start=start, period_end=period_of(start)[1], skipped=skipped, total_ttc=total,
        created=[summary(invoice) for invoice in created],
    )


# ------------------------------------------------------------------ PDF ------------------------------------------------------------------

def _dz(value) -> str:
    return f"{Decimal(value):,.2f}".replace(",", " ").replace(".", ",") + " DA"


def amount_in_words(value: Decimal) -> str:
    from num2words import num2words

    value = money(value)
    dinars = int(value)
    cents = int((value - dinars) * 100)
    words = f"{num2words(dinars, lang='fr')} dinar{'s' if dinars > 1 else ''} algérien{'s' if dinars > 1 else ''}"
    if cents:
        words += f" et {num2words(cents, lang='fr')} centime{'s' if cents > 1 else ''}"
    return words


def _render_pdf(kind: str, number: str, header_rows: list[tuple[str, str]], client_block: list[str], lines, totals: list[tuple[str, str]],
                total_ttc: Decimal, notes: str | None, footer_extra: list[str], banner: str | None = None) -> io.BytesIO:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    styles = getSampleStyleSheet()
    small = ParagraphStyle("small", parent=styles["BodyText"], fontSize=8.5, leading=11)
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=16 * mm, leftMargin=16 * mm, topMargin=14 * mm, bottomMargin=16 * mm, title=f"{kind} {number}")
    issuer = [f"<b>{escape(settings.company_name or 'ProFix Froid')}</b>"]
    for label, value in (("", settings.company_address), ("Tél : ", settings.company_phone), ("E-mail : ", settings.company_email),
                         ("NIF : ", settings.company_nif), ("RC : ", settings.company_rc), ("NIS : ", settings.company_nis), ("AI : ", settings.company_ai)):
        if value:
            issuer.append(escape(f"{label}{value}"))
    client = [f"<b>{escape(client_block[0])}</b>"] + [escape(x) for x in client_block[1:] if x]
    head = Table([[Paragraph("<br/>".join(issuer), small), Paragraph("<font size=9 color='#667085'>CLIENT</font><br/>" + "<br/>".join(client), small)]], colWidths=[90 * mm, 86 * mm])
    head.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("BOX", (1, 0), (1, 0), 0.6, colors.HexColor("#D4DCE5")), ("PADDING", (0, 0), (-1, -1), 8)]))
    story = [Paragraph(f"{kind} N° {escape(number)}", styles["Title"])]
    if banner:
        story.append(Paragraph(f"<font color='#B42318'><b>{escape(banner)}</b></font>", styles["Heading3"]))
    meta = Table([[Paragraph(f"<b>{escape(a)}</b>", small), Paragraph(escape(b), small)] for a, b in header_rows], colWidths=[40 * mm, 60 * mm])
    meta.setStyle(TableStyle([("PADDING", (0, 0), (-1, -1), 3)]))
    story += [meta, Spacer(1, 4 * mm), head, Spacer(1, 6 * mm)]
    rows = [["Désignation", "Qté", "PU HT", "Montant HT"]]
    for line in lines:
        total = money(Decimal(line.quantity) * Decimal(line.unit_price))
        rows.append([Paragraph(escape(line.description), small), f"{Decimal(line.quantity):.3f}".rstrip("0").rstrip("."), _dz(line.unit_price), _dz(total)])
    table = Table(rows, repeatRows=1, colWidths=[84 * mm, 18 * mm, 36 * mm, 38 * mm])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#163A5F")), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5), ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D4DCE5")),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("PADDING", (0, 0), (-1, -1), 5),
    ]))
    tot = Table([[a, b] for a, b in totals], colWidths=[40 * mm, 38 * mm], hAlign="RIGHT")
    tot.setStyle(TableStyle([("ALIGN", (1, 0), (1, -1), "RIGHT"), ("FONTSIZE", (0, 0), (-1, -1), 9), ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                             ("LINEABOVE", (0, -1), (-1, -1), 0.8, colors.HexColor("#163A5F")), ("PADDING", (0, 0), (-1, -1), 4)]))
    story += [table, Spacer(1, 4 * mm), tot, Spacer(1, 5 * mm),
              Paragraph(f"Arrêté le présent document à la somme de : <b>{escape(amount_in_words(total_ttc))}</b> (TTC).", small)]
    if notes:
        story += [Spacer(1, 3 * mm), Paragraph(f"<b>Notes :</b> {escape(notes)}", small)]
    for extra in footer_extra:
        story += [Spacer(1, 2 * mm), Paragraph(escape(extra), small)]
    story += [Spacer(1, 8 * mm), Paragraph("<font color='#667085'>Document généré par ProFix Froid.</font>", small)]
    doc.build(story)
    buffer.seek(0)
    return buffer


@router.get("/invoices/{invoice_id}/pdf")
def invoice_pdf(invoice_id: int, db: Session = Depends(get_db), user: User = Depends(admin_or_manager)):
    invoice = load_invoice(db, invoice_id, user)
    number = invoice.number or f"BROUILLON-{invoice.id}"
    customer = invoice.customer
    client = [invoice.bill_to_name or customer.company_name, invoice.bill_to_address or f"{customer.address}, {customer.city}"]
    for label, value in (("NIF", invoice.bill_to_nif or customer.nif), ("RC", invoice.bill_to_rc or customer.rc_number), ("NIS", invoice.bill_to_nis or customer.nis), ("AI", invoice.bill_to_ai or customer.tax_article)):
        if value:
            client.append(f"{label} : {value}")
    totals = [("Total HT", _dz(invoice.subtotal_ht)), (f"TVA {Decimal(invoice.tva_rate):.0f} %", _dz(invoice.tva_amount)), ("Total TTC", _dz(invoice.total_ttc))]
    extra = []
    if invoice.amount_paid > 0:
        extra.append(f"Déjà réglé : {_dz(invoice.amount_paid)} — Reste à payer : {_dz(invoice.total_ttc - invoice.amount_paid)}")
    if settings.company_rib:
        extra.append(f"Règlement par virement : {settings.company_rib}")
    meta = [("Date", invoice.issue_date.strftime("%d/%m/%Y") if invoice.issue_date else "—"), ("Échéance", invoice.due_date.strftime("%d/%m/%Y") if invoice.due_date else "—")]
    banner = "BROUILLON — non valable comme facture" if invoice.status == InvoiceStatus.DRAFT else "FACTURE ANNULÉE" if invoice.status == InvoiceStatus.CANCELLED else None
    buffer = _render_pdf("FACTURE", number, meta, client, invoice.lines, totals, invoice.total_ttc, invoice.notes, extra, banner)
    return StreamingResponse(buffer, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="facture-{number.lower()}.pdf"'})


@router.get("/quotes/{quote_id}/pdf")
def quote_pdf(quote_id: int, db: Session = Depends(get_db), user: User = Depends(admin_or_manager)):
    quote = load_quote(db, quote_id, user)
    customer = quote.customer
    client = [customer.company_name, f"{customer.address}, {customer.city}"]
    for label, value in (("NIF", customer.nif), ("RC", customer.rc_number), ("NIS", customer.nis), ("AI", customer.tax_article)):
        if value:
            client.append(f"{label} : {value}")
    totals = [("Total HT", _dz(quote.subtotal_ht)), (f"TVA {Decimal(quote.tva_rate):.0f} %", _dz(quote.tva_amount)), ("Total TTC", _dz(quote.total_ttc))]
    meta = [("Date", quote.issue_date.strftime("%d/%m/%Y")), ("Valable jusqu'au", quote.valid_until.strftime("%d/%m/%Y"))]
    buffer = _render_pdf("DEVIS", quote.number, meta, client, quote.lines, totals, quote.total_ttc, quote.notes, ["Bon pour accord (date, signature et cachet du client) :"])
    return StreamingResponse(buffer, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="devis-{quote.number.lower()}.pdf"'})
