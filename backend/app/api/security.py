"""MFA, mot de passe oublié, déverrouillage et journal d'audit."""
from __future__ import annotations

import hashlib
import secrets
from datetime import date, datetime, timedelta, timezone
from math import ceil

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, Response
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core import mfa
from app.core.audit import audit
from app.core.config import settings
from app.core.deps import admin_only, admin_or_manager, get_current_user, get_db
from app.core.mail import send_email
from app.core.security import hash_password, verify_password
from app.models import AuditLog, AuthSession, PasswordResetToken, User, UserRole
from app.schemas import AuditLogRead, ForgotPassword, MfaCode, MfaDisable, MfaSetupRead, Page, ResetPassword, UserRead

router = APIRouter()


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _revoke_sessions(db: Session, user_id: int) -> None:
    db.query(AuthSession).filter(AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None)).update(
        {AuthSession.revoked_at: datetime.now(timezone.utc)}, synchronize_session=False,
    )


# ------------------------------------------------------------------ MFA ------------------------------------------------------------------

@router.post("/auth/mfa/setup", response_model=MfaSetupRead)
def mfa_setup(request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if user.mfa_enabled:
        raise HTTPException(status_code=409, detail="La double authentification est déjà activée")
    secret = mfa.new_secret()
    user.mfa_secret = secret
    user.mfa_last_step = None
    uri = mfa.provisioning_uri(secret, user.email)
    audit(db, request, user, "mfa.setup", "user", user.id)
    db.commit()
    return MfaSetupRead(secret=secret, otpauth_uri=uri, qr_svg=mfa.qr_svg(uri))


@router.post("/auth/mfa/enable", response_model=UserRead)
def mfa_enable(payload: MfaCode, request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if user.mfa_enabled:
        raise HTTPException(status_code=409, detail="La double authentification est déjà activée")
    if not user.mfa_secret:
        raise HTTPException(status_code=422, detail="Lancez d'abord la configuration")
    step = mfa.verify_code(user.mfa_secret, payload.code, user.mfa_last_step)
    if step is None:
        raise HTTPException(status_code=422, detail="Code invalide ou expiré")
    user.mfa_enabled = True
    user.mfa_last_step = step
    audit(db, request, user, "mfa.enable", "user", user.id)
    db.commit()
    db.refresh(user)
    return user


@router.post("/auth/mfa/disable", response_model=UserRead)
def mfa_disable(payload: MfaDisable, request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if not user.mfa_enabled or not user.mfa_secret:
        raise HTTPException(status_code=409, detail="La double authentification n'est pas activée")
    if not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=400, detail="Mot de passe incorrect")
    if mfa.verify_code(user.mfa_secret, payload.code, user.mfa_last_step) is None:
        raise HTTPException(status_code=422, detail="Code invalide ou expiré")
    user.mfa_enabled = False
    user.mfa_secret = None
    user.mfa_last_step = None
    audit(db, request, user, "mfa.disable", "user", user.id)
    db.commit()
    db.refresh(user)
    return user


@router.post("/users/{user_id}/mfa/reset", response_model=UserRead)
def admin_reset_mfa(user_id: int, request: Request, db: Session = Depends(get_db), actor: User = Depends(admin_only)):
    target = db.get(User, user_id)
    if not target:
        raise HTTPException(status_code=404, detail="Utilisateur introuvable")
    target.mfa_enabled = False
    target.mfa_secret = None
    target.mfa_last_step = None
    _revoke_sessions(db, target.id)
    audit(db, request, actor, "mfa.admin_reset", "user", target.id, {"target": target.email})
    db.commit()
    db.refresh(target)
    return target


# ------------------------------------------------------------------ déverrouillage ------------------------------------------------------------------

@router.post("/users/{user_id}/unlock", response_model=UserRead)
def unlock_user(user_id: int, request: Request, db: Session = Depends(get_db), actor: User = Depends(admin_or_manager)):
    target = db.get(User, user_id)
    if not target or (actor.role != UserRole.ADMIN and (target.branch_id != actor.branch_id or target.role == UserRole.ADMIN)):
        raise HTTPException(status_code=404, detail="Utilisateur introuvable")
    target.failed_login_count = 0
    target.locked_until = None
    audit(db, request, actor, "user.unlock", "user", target.id, {"target": target.email})
    db.commit()
    db.refresh(target)
    return target


# ------------------------------------------------------------------ mot de passe oublié ------------------------------------------------------------------

@router.post("/auth/forgot-password", status_code=204)
def forgot_password(payload: ForgotPassword, request: Request, background: BackgroundTasks, db: Session = Depends(get_db)):
    """Répond toujours 204 : ne révèle pas si l'adresse existe."""
    user = db.query(User).filter(func.lower(User.email) == payload.email.lower(), User.is_active.is_(True)).first()
    if user:
        recent = db.query(PasswordResetToken).filter(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.created_at > datetime.now(timezone.utc) - timedelta(hours=1),
        ).count()
        if recent < 3:
            raw = secrets.token_urlsafe(32)
            db.add(PasswordResetToken(
                user_id=user.id, token_hash=_hash(raw),
                expires_at=datetime.now(timezone.utc) + timedelta(minutes=settings.password_reset_minutes),
            ))
            link = f"{settings.public_base_url.rstrip('/')}/?reset_token={raw}"
            background.add_task(
                send_email, user.email, "ProFix Froid — réinitialisation du mot de passe",
                f"Bonjour {user.full_name},\n\nPour choisir un nouveau mot de passe, ouvrez ce lien "
                f"(valable {settings.password_reset_minutes} minutes, usage unique) :\n{link}\n\n"
                "Si vous n'êtes pas à l'origine de cette demande, ignorez ce message.",
            )
        audit(db, request, None, "auth.forgot_password", "user", user.id, actor_email=user.email, branch_id=user.branch_id)
    db.commit()
    return Response(status_code=204)


@router.post("/auth/reset-password", status_code=204)
def reset_password(payload: ResetPassword, request: Request, db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    token = db.query(PasswordResetToken).filter(PasswordResetToken.token_hash == _hash(payload.token)).with_for_update().first()
    if not token or token.used_at is not None or token.expires_at < now:
        raise HTTPException(status_code=400, detail="Lien invalide ou expiré")
    user = db.get(User, token.user_id)
    if not user or not user.is_active:
        raise HTTPException(status_code=400, detail="Lien invalide ou expiré")
    user.password_hash = hash_password(payload.new_password)
    user.failed_login_count = 0
    user.locked_until = None
    db.query(PasswordResetToken).filter(PasswordResetToken.user_id == user.id, PasswordResetToken.used_at.is_(None)).update({PasswordResetToken.used_at: now}, synchronize_session=False)
    _revoke_sessions(db, user.id)
    audit(db, request, None, "auth.reset_password", "user", user.id, actor_email=user.email, branch_id=user.branch_id)
    db.commit()
    return Response(status_code=204)


# ------------------------------------------------------------------ audit ------------------------------------------------------------------

@router.get("/audit-logs", response_model=Page[AuditLogRead])
def list_audit_logs(
    action: str | None = None, actor: str | None = None, date_from: date | None = None, date_to: date | None = None,
    page: int = Query(default=1, ge=1), page_size: int = Query(default=30, ge=1, le=100),
    db: Session = Depends(get_db), _: User = Depends(admin_only),
):
    query = db.query(AuditLog)
    if action:
        query = query.filter(AuditLog.action.ilike(f"{action.strip()}%"))
    if actor:
        query = query.filter(AuditLog.actor_email.ilike(f"%{actor.strip()}%"))
    if date_from:
        query = query.filter(AuditLog.created_at >= datetime.combine(date_from, datetime.min.time(), tzinfo=timezone.utc))
    if date_to:
        query = query.filter(AuditLog.created_at < datetime.combine(date_to + timedelta(days=1), datetime.min.time(), tzinfo=timezone.utc))
    total = query.count()
    items = query.order_by(AuditLog.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return {"items": items, "total": total, "page": page, "page_size": page_size, "pages": ceil(total / page_size) if total else 0}
