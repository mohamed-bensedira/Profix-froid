from collections.abc import Generator
from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.models import AuthSession, Branch, User, UserRole
from app.core.security import decode_access_token


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    token = request.cookies.get("profix_session")
    if not token:
        auth_header = request.headers.get("Authorization", "")
        if auth_header.lower().startswith("bearer "):
            token = auth_header[7:].strip()
    claims = decode_access_token(token) if token else None
    if not claims:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentification requise")
    session = db.query(AuthSession).filter(
        AuthSession.jti == claims["jti"],
        AuthSession.revoked_at.is_(None),
    ).first()
    # JWT validation checks its expiry; the server-side session table enables revocation.
    if not session:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expirée ou révoquée")
    user = db.query(User).filter(User.id == int(claims["sub"]), User.is_active.is_(True)).first()
    if not user or session.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session invalide")
    if user.role != UserRole.ADMIN and user.branch_id is not None:
        branch = db.get(Branch, user.branch_id)
        if not branch or not branch.is_active:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Agence inactive ou indisponible")
    return user


def require_roles(*roles: UserRole):
    def checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Permission insuffisante")
        return user

    return checker


admin_or_manager = require_roles(UserRole.ADMIN, UserRole.MANAGER)
admin_only = require_roles(UserRole.ADMIN)
