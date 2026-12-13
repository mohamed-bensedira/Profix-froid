"""Journal d'audit : qui a fait quoi, quand, depuis quelle adresse."""
from __future__ import annotations

import json
from typing import Any

from fastapi import Request
from sqlalchemy.orm import Session

from app.models import AuditLog, User


def client_ip(request: Request | None) -> str | None:
    if request is None:
        return None
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()[:64]
    return request.client.host if request.client else None


def audit(
    db: Session,
    request: Request | None,
    actor: User | None,
    action: str,
    entity_type: str | None = None,
    entity_id: int | None = None,
    detail: dict[str, Any] | None = None,
    *,
    actor_email: str | None = None,
    branch_id: int | None = None,
) -> AuditLog:
    """Ajoute une ligne d'audit à la session courante (validée avec la transaction appelante)."""
    entry = AuditLog(
        actor_user_id=actor.id if actor else None,
        actor_email=(actor.email if actor else actor_email),
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        branch_id=branch_id if branch_id is not None else (actor.branch_id if actor else None),
        ip_address=client_ip(request),
        detail=json.dumps(detail, ensure_ascii=False, default=str)[:4000] if detail else None,
    )
    db.add(entry)
    return entry
