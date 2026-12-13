"""Calculs et numérotation des devis et factures."""
from __future__ import annotations

from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Iterable

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import DocumentSequence

CENT = Decimal("0.01")
ALLOWED_TVA_RATES = (Decimal("0"), Decimal("9"), Decimal("19"))


def money(value: Decimal | int | str) -> Decimal:
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


def line_total(quantity: Decimal, unit_price: Decimal) -> Decimal:
    return money(Decimal(quantity) * Decimal(unit_price))


def compute_totals(lines: Iterable[tuple[Decimal, Decimal]], tva_rate: Decimal) -> tuple[Decimal, Decimal, Decimal]:
    subtotal = sum((line_total(q, u) for q, u in lines), Decimal("0.00"))
    subtotal = money(subtotal)
    tva = money(subtotal * Decimal(tva_rate) / Decimal(100))
    return subtotal, tva, money(subtotal + tva)


def next_number(db: Session, kind: str, prefix: str, year: int | None = None) -> str:
    """Numéro séquentiel annuel (ex. FA-2026-0001). Verrou de ligne pour éviter les doublons."""
    year = year or date.today().year
    query = db.query(DocumentSequence).filter(DocumentSequence.kind == kind, DocumentSequence.year == year)
    seq = query.with_for_update().first()
    if not seq:
        try:
            with db.begin_nested():
                db.add(DocumentSequence(kind=kind, year=year, last_number=0))
        except IntegrityError:
            pass  # créé en parallèle par une autre transaction
        seq = query.with_for_update().first()
    seq.last_number += 1
    db.flush()
    return f"{prefix}-{year}-{seq.last_number:04d}"
