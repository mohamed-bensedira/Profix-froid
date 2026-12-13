from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from math import ceil
from secrets import token_hex
from zoneinfo import ZoneInfo
from pathlib import Path as FilePath
import re
from io import BytesIO
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, Response, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.api.billing import export_router as customer_export_router
from app.api.billing import router as billing_router
from app.api.security import router as security_router
from app.api.monitoring import router as monitoring_router
from app.core import mfa as mfa_core
from app.core.audit import audit
from app.core.config import settings
from app.core.deps import admin_only, admin_or_manager, get_current_user, get_db
from app.core.security import create_access_token, decode_access_token, hash_password, verify_password
from app.models import (
    AuthSession,
    Branch,
    ContractStatus,
    Customer,
    Equipment,
    EquipmentStatus,
    Intervention,
    InterventionLog,
    InterventionAttachment,
    InterventionPart,
    Part,
    PartStockMovement,
    InterventionPriority,
    InterventionStatus,
    Invoice,
    InvoiceStatus,
    ServiceContract,
    User,
    UserRole,
)
from app.schemas import (
    AttachmentRead,
    BranchCreate,
    BranchRead,
    BranchUpdate,
    ContractCreate,
    ContractRead,
    ContractUpdate,
    CustomerCreate,
    CustomerRead,
    CustomerUpdate,
    DashboardSummary,
    EquipmentCreate,
    EquipmentRead,
    EquipmentUpdate,
    InterventionComplete,
    InterventionCreate,
    InterventionRead,
    InterventionStatusUpdate,
    InterventionUpdate,
    LoginRequest,
    Page,
    PasswordChange,
    PartCreate,
    PartRead,
    PartUpdate,
    PartUsageCreate,
    PartUsageRead,
    PartStockAdjustment,
    PartStockMovementRead,
    ContractEquipmentUpdate,
    UserCreate,
    UserRead,
    UserUpdate,
)

from app.services.maintenance import add_months, generate_for_contract  # noqa: E402

router = APIRouter()
router.include_router(customer_export_router)
DUMMY_HASH = hash_password("profix-timing-equalizer")


def make_page(items, total: int, page: int, page_size: int):
    return {"items": items, "total": total, "page": page, "page_size": page_size, "pages": ceil(total / page_size) if total else 0}


def ensure_customer(db: Session, customer_id: int, user: User | None = None) -> Customer:
    customer = db.get(Customer, customer_id)
    if not customer:
        raise HTTPException(status_code=404, detail="Client introuvable")
    if user and user.role != UserRole.ADMIN and customer.branch_id != user.branch_id:
        raise HTTPException(status_code=404, detail="Client introuvable")
    return customer


def ensure_branch(db: Session, branch_id: int | None) -> Branch | None:
    if branch_id is None:
        return None
    branch = db.get(Branch, branch_id)
    if not branch or not branch.is_active:
        raise HTTPException(status_code=422, detail="Agence introuvable ou inactive")
    return branch


def scope_customer_query(query, user: User):
    if user.role != UserRole.ADMIN:
        if user.branch_id is None:
            return query.filter(Customer.branch_id.is_(None))
        return query.filter(Customer.branch_id == user.branch_id)
    return query


def ensure_branch_assignment(user: User, branch_id: int | None) -> None:
    if user.role != UserRole.ADMIN and branch_id != user.branch_id:
        raise HTTPException(status_code=403, detail="Cette agence ne relève pas de votre périmètre")


def ensure_equipment_for_customer(db: Session, equipment_id: int | None, customer_id: int) -> None:
    if equipment_id is None:
        return
    equipment = db.get(Equipment, equipment_id)
    if not equipment or equipment.customer_id != customer_id:
        raise HTTPException(status_code=422, detail="L'équipement ne correspond pas au client sélectionné")


def ensure_technician(db: Session, user_id: int | None) -> None:
    if user_id is None:
        return
    user = db.get(User, user_id)
    if not user or not user.is_active or user.role != UserRole.TECHNICIAN:
        raise HTTPException(status_code=422, detail="Technicien introuvable ou inactif")


@router.post("/auth/login", response_model=UserRead)
def login(payload: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    email = payload.email.lower()
    user = db.query(User).filter(func.lower(User.email) == email).first()
    now = datetime.now(timezone.utc)
    if user and user.locked_until and user.locked_until > now:
        audit(db, request, None, "auth.login_locked", "user", user.id, actor_email=user.email, branch_id=user.branch_id)
        db.commit()
        wait = max(1, int((user.locked_until - now).total_seconds()))
        raise HTTPException(status_code=429, detail="Trop de tentatives. Réessayez dans quelques minutes.", headers={"Retry-After": str(wait)})
    password_ok = verify_password(payload.password, user.password_hash if user else DUMMY_HASH) and user is not None
    if not user or not user.is_active or not password_ok:
        _register_failure(db, request, user, email, now)
        raise HTTPException(status_code=401, detail="Adresse e-mail ou mot de passe incorrect")
    if user.mfa_enabled and user.mfa_secret:
        if not payload.totp_code:
            raise HTTPException(status_code=401, detail="MFA_REQUIRED")
        step = mfa_core.verify_code(user.mfa_secret, payload.totp_code, user.mfa_last_step)
        if step is None:
            _register_failure(db, request, user, email, now, reason="mfa")
            raise HTTPException(status_code=401, detail="Code de vérification invalide ou expiré")
        user.mfa_last_step = step
    user.failed_login_count = 0
    user.locked_until = None
    token, jti, expires_at = create_access_token(str(user.id))
    # Keep the revocation table bounded without deleting still-valid sessions.
    db.query(AuthSession).filter(
        or_(
            AuthSession.expires_at < now,
            AuthSession.revoked_at < now - timedelta(days=60),
        )
    ).delete(synchronize_session=False)
    db.add(AuthSession(
        jti=jti,
        user_id=user.id,
        expires_at=expires_at,
        created_ip=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent", "")[:512],
    ))
    audit(db, request, user, "auth.login", "user", user.id, {"mfa": bool(user.mfa_enabled)})
    db.commit()
    response.set_cookie(
        key="profix_session", value=token, httponly=True, secure=settings.cookie_secure,
        samesite="strict", max_age=settings.access_token_minutes * 60, path="/",
    )
    return user


def _register_failure(db: Session, request: Request, user: User | None, email: str, now: datetime, reason: str = "password") -> None:
    if user:
        user.failed_login_count = (user.failed_login_count or 0) + 1
        locked = user.failed_login_count >= settings.max_failed_logins
        if locked:
            user.locked_until = now + timedelta(minutes=settings.lockout_minutes)
            user.failed_login_count = 0
        audit(db, request, None, "auth.login_failed", "user", user.id, {"reason": reason, "locked": locked}, actor_email=user.email, branch_id=user.branch_id)
    else:
        audit(db, request, None, "auth.login_failed", None, None, {"reason": "unknown_user"}, actor_email=email[:255])
    db.commit()


@router.post("/auth/logout", status_code=204)
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    token = request.cookies.get("profix_session")
    claims = decode_access_token(token) if token else None
    if claims:
        session = db.get(AuthSession, claims["jti"])
        if session and session.revoked_at is None:
            session.revoked_at = datetime.now(timezone.utc)
            owner = db.get(User, session.user_id)
            audit(db, request, owner, "auth.logout", "user", session.user_id)
            db.commit()
    response.delete_cookie("profix_session", path="/", httponly=True, secure=settings.cookie_secure, samesite="strict")


@router.post("/auth/change-password", status_code=204)
def change_password(payload: PasswordChange, request: Request, response: Response, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="Le mot de passe actuel est incorrect")
    if payload.current_password == payload.new_password:
        raise HTTPException(status_code=422, detail="Le nouveau mot de passe doit être différent")
    user.password_hash = hash_password(payload.new_password)
    now = datetime.now(timezone.utc)
    db.query(AuthSession).filter(AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None)).update({AuthSession.revoked_at: now})
    audit(db, request, user, "auth.password_change", "user", user.id)
    db.commit()
    response.delete_cookie("profix_session", path="/", httponly=True, secure=settings.cookie_secure, samesite="strict")
    response.status_code = 204
    return response


@router.get("/auth/me", response_model=UserRead)
def me(user: User = Depends(get_current_user)):
    return user


@router.get("/branches", response_model=list[BranchRead])
def list_branches(active: bool | None = None, db: Session = Depends(get_db), user: User = Depends(admin_or_manager)):
    query = db.query(Branch)
    if user.role != UserRole.ADMIN:
        query = query.filter(Branch.id == user.branch_id, Branch.is_active.is_(True))
    elif active is not None:
        query = query.filter(Branch.is_active.is_(active))
    return query.order_by(Branch.city, Branch.name).all()


@router.post("/branches", response_model=BranchRead, status_code=201)
def create_branch(payload: BranchCreate, request: Request, db: Session = Depends(get_db), actor: User = Depends(admin_only)):
    if db.query(Branch).filter(Branch.code == payload.code).first():
        raise HTTPException(status_code=409, detail="Ce code d'agence existe déjà")
    branch = Branch(**payload.model_dump())
    db.add(branch)
    db.flush()
    audit(db, request, actor, "branch.create", "branch", branch.id, {"code": branch.code})
    db.commit()
    db.refresh(branch)
    return branch


@router.patch("/branches/{branch_id}", response_model=BranchRead)
def update_branch(branch_id: int, payload: BranchUpdate, request: Request, db: Session = Depends(get_db), actor: User = Depends(admin_only)):
    branch = db.get(Branch, branch_id)
    if not branch:
        raise HTTPException(status_code=404, detail="Agence introuvable")
    changes = payload.model_dump(exclude_unset=True)
    if changes.get("is_active") is False:
        active_users = db.query(User).filter(User.branch_id == branch.id, User.is_active.is_(True)).count()
        if active_users:
            raise HTTPException(status_code=409, detail="Réaffectez ou désactivez les utilisateurs de cette agence avant de la désactiver")
    for key, value in changes.items():
        setattr(branch, key, value)
    audit(db, request, actor, "branch.update", "branch", branch.id, changes)
    db.commit()
    db.refresh(branch)
    return branch


@router.get("/users", response_model=list[UserRead])
def list_users(
    db: Session = Depends(get_db),
    user: User = Depends(admin_or_manager),
    role: UserRole | None = None,
    active: bool | None = True,
):
    query = db.query(User)
    if user.role != UserRole.ADMIN:
        query = query.filter(User.branch_id == user.branch_id)
    if role:
        query = query.filter(User.role == role)
    if active is not None:
        query = query.filter(User.is_active.is_(active))
    return query.order_by(User.full_name).all()


@router.post("/users", response_model=UserRead, status_code=201)
def create_user(payload: UserCreate, request: Request, db: Session = Depends(get_db), actor: User = Depends(admin_only)):
    if db.query(User).filter(func.lower(User.email) == payload.email.lower()).first():
        raise HTTPException(status_code=409, detail="Cette adresse e-mail est déjà utilisée")
    if payload.role != UserRole.ADMIN and payload.branch_id is None:
        raise HTTPException(status_code=422, detail="Une agence est obligatoire pour un gestionnaire ou technicien")
    ensure_branch(db, payload.branch_id)
    user = User(
        email=payload.email.lower(), full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password), role=payload.role, branch_id=payload.branch_id,
    )
    db.add(user)
    db.flush()
    audit(db, request, actor, "user.create", "user", user.id, {"email": user.email, "role": user.role.value})
    db.commit()
    db.refresh(user)
    return user


@router.patch("/users/{user_id}", response_model=UserRead)
def update_user(user_id: int, payload: UserUpdate, request: Request, db: Session = Depends(get_db), actor: User = Depends(admin_only)):
    target = db.get(User, user_id)
    if not target:
        raise HTTPException(status_code=404, detail="Utilisateur introuvable")
    changes = payload.model_dump(exclude_unset=True)
    new_role = changes.get("role", target.role)
    new_branch = changes.get("branch_id", target.branch_id)
    if new_role != UserRole.ADMIN and new_branch is None:
        raise HTTPException(status_code=422, detail="Une agence est obligatoire pour un gestionnaire ou technicien")
    if "branch_id" in changes:
        ensure_branch(db, new_branch)
    if target.id == actor.id and changes.get("is_active") is False:
        raise HTTPException(status_code=422, detail="Vous ne pouvez pas désactiver votre propre compte")
    for key, value in changes.items():
        setattr(target, key, value)
    if changes.get("is_active") is False or "role" in changes or "branch_id" in changes:
        db.query(AuthSession).filter(AuthSession.user_id == target.id, AuthSession.revoked_at.is_(None)).update({AuthSession.revoked_at: datetime.now(timezone.utc)})
    audit(db, request, actor, "user.update", "user", target.id, {k: (v.value if hasattr(v, "value") else v) for k, v in changes.items()})
    db.commit()
    db.refresh(target)
    return target


@router.get("/customers", response_model=Page[CustomerRead])
def list_customers(
    q: str | None = None,
    city: str | None = None,
    active: bool | None = True,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(admin_or_manager),
):
    query = scope_customer_query(db.query(Customer), user)
    if q:
        term = f"%{q.strip()}%"
        query = query.filter(or_(Customer.company_name.ilike(term), Customer.contact_name.ilike(term), Customer.phone.ilike(term), Customer.email.ilike(term)))
    if city:
        query = query.filter(Customer.city.ilike(f"%{city.strip()}%"))
    if active is not None:
        query = query.filter(Customer.is_active.is_(active))
    total = query.count()
    items = query.order_by(Customer.company_name).offset((page - 1) * page_size).limit(page_size).all()
    return make_page(items, total, page, page_size)


@router.post("/customers", response_model=CustomerRead, status_code=201)
def create_customer(payload: CustomerCreate, request: Request, db: Session = Depends(get_db), user: User = Depends(admin_or_manager)):
    values = payload.model_dump()
    if user.role != UserRole.ADMIN:
        values["branch_id"] = user.branch_id
    ensure_branch(db, values.get("branch_id"))
    customer = Customer(**values)
    db.add(customer)
    db.flush()
    audit(db, request, user, "customer.create", "customer", customer.id, {"name": customer.company_name}, branch_id=customer.branch_id)
    db.commit()
    db.refresh(customer)
    return customer


@router.get("/customers/{customer_id}", response_model=CustomerRead)
def get_customer(customer_id: int, db: Session = Depends(get_db), user: User = Depends(admin_or_manager)):
    return ensure_customer(db, customer_id, user)


@router.patch("/customers/{customer_id}", response_model=CustomerRead)
def update_customer(customer_id: int, payload: CustomerUpdate, request: Request, db: Session = Depends(get_db), user: User = Depends(admin_or_manager)):
    customer = ensure_customer(db, customer_id, user)
    changes = payload.model_dump(exclude_unset=True)
    if "branch_id" in changes:
        ensure_branch_assignment(user, changes["branch_id"])
        ensure_branch(db, changes["branch_id"])
    for key, value in changes.items():
        setattr(customer, key, value)
    audit(db, request, user, "customer.update", "customer", customer.id, {"fields": sorted(changes)}, branch_id=customer.branch_id)
    db.commit()
    db.refresh(customer)
    return customer


@router.get("/equipment", response_model=Page[EquipmentRead])
def list_equipment(
    q: str | None = None,
    customer_id: int | None = None,
    equipment_status: EquipmentStatus | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(admin_or_manager),
):
    query = db.query(Equipment).join(Customer, Equipment.customer_id == Customer.id)
    if user.role != UserRole.ADMIN:
        query = query.filter(Customer.branch_id == user.branch_id)
    if q:
        term = f"%{q.strip()}%"
        query = query.filter(or_(Equipment.label.ilike(term), Equipment.brand.ilike(term), Equipment.model.ilike(term), Equipment.serial_number.ilike(term), Equipment.category.ilike(term)))
    if customer_id:
        query = query.filter(Equipment.customer_id == customer_id)
    if equipment_status:
        query = query.filter(Equipment.status == equipment_status)
    total = query.count()
    items = query.order_by(Equipment.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return make_page(items, total, page, page_size)


@router.post("/equipment", response_model=EquipmentRead, status_code=201)
def create_equipment(payload: EquipmentCreate, db: Session = Depends(get_db), user: User = Depends(admin_or_manager)):
    ensure_customer(db, payload.customer_id, user)
    equipment = Equipment(**payload.model_dump())
    db.add(equipment)
    db.commit()
    db.refresh(equipment)
    return equipment


@router.get("/equipment/{equipment_id}", response_model=EquipmentRead)
def get_equipment(equipment_id: int, db: Session = Depends(get_db), user: User = Depends(admin_or_manager)):
    equipment = db.get(Equipment, equipment_id)
    if not equipment:
        raise HTTPException(status_code=404, detail="Équipement introuvable")
    ensure_customer(db, equipment.customer_id, user)
    return equipment


@router.patch("/equipment/{equipment_id}", response_model=EquipmentRead)
def update_equipment(equipment_id: int, payload: EquipmentUpdate, db: Session = Depends(get_db), user: User = Depends(admin_or_manager)):
    equipment = db.get(Equipment, equipment_id)
    if not equipment:
        raise HTTPException(status_code=404, detail="Équipement introuvable")
    ensure_customer(db, equipment.customer_id, user)
    changes = payload.model_dump(exclude_unset=True)
    if "customer_id" in changes and changes["customer_id"] is not None:
        ensure_customer(db, changes["customer_id"], user)
    for key, value in changes.items():
        setattr(equipment, key, value)
    if equipment.temp_min_c is not None and equipment.temp_max_c is not None and equipment.temp_min_c >= equipment.temp_max_c:
        db.rollback()
        raise HTTPException(status_code=422, detail="Le minimum doit être inférieur au maximum")
    db.commit()
    db.refresh(equipment)
    return equipment


@router.get("/contracts", response_model=Page[ContractRead])
def list_contracts(
    customer_id: int | None = None,
    contract_status: ContractStatus | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(admin_or_manager),
):
    query = db.query(ServiceContract).join(Customer, ServiceContract.customer_id == Customer.id)
    if user.role != UserRole.ADMIN:
        query = query.filter(Customer.branch_id == user.branch_id)
    if customer_id:
        query = query.filter(ServiceContract.customer_id == customer_id)
    if contract_status:
        query = query.filter(ServiceContract.status == contract_status)
    total = query.count()
    items = query.order_by(ServiceContract.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return make_page(items, total, page, page_size)


@router.post("/contracts", response_model=ContractRead, status_code=201)
def create_contract(payload: ContractCreate, db: Session = Depends(get_db), user: User = Depends(admin_or_manager)):
    ensure_customer(db, payload.customer_id, user)
    if db.query(ServiceContract).filter(ServiceContract.reference == payload.reference).first():
        raise HTTPException(status_code=409, detail="Cette référence de contrat existe déjà")
    contract = ServiceContract(**payload.model_dump())
    db.add(contract)
    db.commit()
    db.refresh(contract)
    return contract


@router.patch("/contracts/{contract_id}", response_model=ContractRead)
def update_contract(contract_id: int, payload: ContractUpdate, db: Session = Depends(get_db), user: User = Depends(admin_or_manager)):
    contract = db.get(ServiceContract, contract_id)
    if not contract:
        raise HTTPException(status_code=404, detail="Contrat introuvable")
    ensure_customer(db, contract.customer_id, user)
    changes = payload.model_dump(exclude_unset=True)
    new_start = changes.get("start_date") or contract.start_date
    new_end = changes.get("end_date") or contract.end_date
    if new_end < new_start:
        raise HTTPException(status_code=422, detail="La date de fin doit être postérieure à la date de début")
    for key, value in changes.items():
        setattr(contract, key, value)
    db.commit()
    db.refresh(contract)
    return contract


@router.get("/interventions", response_model=Page[InterventionRead])
def list_interventions(
    q: str | None = None,
    intervention_status: InterventionStatus | None = None,
    priority: InterventionPriority | None = None,
    customer_id: int | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    query = db.query(Intervention).options(joinedload(Intervention.logs))
    if user.role == UserRole.TECHNICIAN:
        query = query.filter(Intervention.assigned_to_user_id == user.id)
    elif user.role != UserRole.ADMIN:
        query = query.join(Customer, Intervention.customer_id == Customer.id).filter(Customer.branch_id == user.branch_id)
    if q:
        term = f"%{q.strip()}%"
        query = query.filter(or_(Intervention.reference.ilike(term), Intervention.title.ilike(term), Intervention.description.ilike(term)))
    if intervention_status:
        query = query.filter(Intervention.status == intervention_status)
    if priority:
        query = query.filter(Intervention.priority == priority)
    if customer_id:
        query = query.filter(Intervention.customer_id == customer_id)
    total = query.count()
    items = query.order_by(Intervention.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return make_page(items, total, page, page_size)


@router.post("/interventions", response_model=InterventionRead, status_code=201)
def create_intervention(payload: InterventionCreate, db: Session = Depends(get_db), user: User = Depends(admin_or_manager)):
    ensure_customer(db, payload.customer_id, user)
    ensure_equipment_for_customer(db, payload.equipment_id, payload.customer_id)
    ensure_technician(db, payload.assigned_to_user_id)
    if payload.assigned_to_user_id:
        technician = db.get(User, payload.assigned_to_user_id)
        customer = ensure_customer(db, payload.customer_id, user)
        if technician and technician.branch_id != customer.branch_id:
            raise HTTPException(status_code=422, detail="Le technicien et le client doivent appartenir à la même agence")
    reference = f"PF-{datetime.now(timezone.utc):%y%m%d}-{token_hex(3).upper()}"
    intervention = Intervention(**payload.model_dump(), reference=reference, created_by_user_id=user.id)
    db.add(intervention)
    db.flush()
    db.add(InterventionLog(intervention_id=intervention.id, actor_user_id=user.id, from_status=None, to_status=InterventionStatus.REQUESTED, note="Demande créée"))
    db.commit()
    db.refresh(intervention)
    return intervention


@router.get("/interventions/{intervention_id}", response_model=InterventionRead)
def get_intervention(intervention_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    intervention = db.query(Intervention).options(joinedload(Intervention.logs)).filter(Intervention.id == intervention_id).first()
    if not intervention:
        raise HTTPException(status_code=404, detail="Intervention introuvable")
    if user.role == UserRole.TECHNICIAN and intervention.assigned_to_user_id != user.id:
        raise HTTPException(status_code=403, detail="Cette intervention ne vous est pas attribuée")
    if user.role == UserRole.MANAGER:
        ensure_customer(db, intervention.customer_id, user)
    return intervention


@router.patch("/interventions/{intervention_id}", response_model=InterventionRead)
def update_intervention(intervention_id: int, payload: InterventionUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    intervention = db.get(Intervention, intervention_id)
    if not intervention:
        raise HTTPException(status_code=404, detail="Intervention introuvable")
    changes = payload.model_dump(exclude_unset=True)
    if user.role == UserRole.MANAGER:
        ensure_customer(db, intervention.customer_id, user)
    if user.role == UserRole.TECHNICIAN:
        if intervention.assigned_to_user_id != user.id:
            raise HTTPException(status_code=404, detail="Intervention introuvable")
        if intervention.status != InterventionStatus.IN_PROGRESS:
            raise HTTPException(status_code=422, detail="Le compte rendu ne peut être modifié que pendant une intervention en cours")
        if set(changes) - {"diagnosis", "work_performed", "amount"}:
            raise HTTPException(status_code=403, detail="Un technicien ne peut modifier que son compte rendu d'intervention")
    elif user.role not in {UserRole.ADMIN, UserRole.MANAGER}:
        raise HTTPException(status_code=403, detail="Permission insuffisante")
    target_equipment = changes.get("equipment_id", intervention.equipment_id)
    ensure_equipment_for_customer(db, target_equipment, intervention.customer_id)
    if "assigned_to_user_id" in changes:
        ensure_technician(db, changes["assigned_to_user_id"])
        if changes["assigned_to_user_id"] is not None:
            target_user = db.get(User, changes["assigned_to_user_id"])
            customer = ensure_customer(db, intervention.customer_id, user)
            if target_user and target_user.branch_id != customer.branch_id:
                raise HTTPException(status_code=422, detail="Le technicien et le client doivent appartenir à la même agence")
    for key, value in changes.items():
        setattr(intervention, key, value)
    db.commit()
    db.refresh(intervention)
    return intervention


_ALLOWED_TRANSITIONS = {
    InterventionStatus.REQUESTED: {InterventionStatus.SCHEDULED, InterventionStatus.CANCELLED},
    InterventionStatus.SCHEDULED: {InterventionStatus.IN_PROGRESS, InterventionStatus.CANCELLED},
    InterventionStatus.IN_PROGRESS: {InterventionStatus.SCHEDULED, InterventionStatus.CANCELLED},
    InterventionStatus.COMPLETED: set(),
    InterventionStatus.CANCELLED: set(),
}


@router.patch("/interventions/{intervention_id}/status", response_model=InterventionRead)
def change_intervention_status(
    intervention_id: int,
    payload: InterventionStatusUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    intervention = db.query(Intervention).options(joinedload(Intervention.logs)).filter(Intervention.id == intervention_id).first()
    if not intervention:
        raise HTTPException(status_code=404, detail="Intervention introuvable")
    if user.role == UserRole.TECHNICIAN and intervention.assigned_to_user_id != user.id:
        raise HTTPException(status_code=403, detail="Cette intervention ne vous est pas attribuée")
    if user.role == UserRole.MANAGER:
        ensure_customer(db, intervention.customer_id, user)
    old_status = intervention.status
    if payload.status not in _ALLOWED_TRANSITIONS[old_status]:
        raise HTTPException(status_code=422, detail=f"Transition impossible : {old_status.value} vers {payload.status.value}")
    if payload.status == InterventionStatus.SCHEDULED and (not intervention.assigned_to_user_id or not intervention.scheduled_at):
        raise HTTPException(status_code=422, detail="Affectez un technicien et renseignez une date avant de planifier")
    if payload.status == InterventionStatus.COMPLETED:
        raise HTTPException(status_code=422, detail="Utilisez l'endpoint de clôture avec le rapport technique")
    now = datetime.now(timezone.utc)
    intervention.status = payload.status
    if payload.status == InterventionStatus.IN_PROGRESS:
        intervention.started_at = now
    db.add(InterventionLog(intervention_id=intervention.id, actor_user_id=user.id, from_status=old_status, to_status=payload.status, note=payload.note))
    db.commit()
    db.refresh(intervention)
    return intervention



@router.post("/interventions/{intervention_id}/complete", response_model=InterventionRead)
def complete_intervention(
    intervention_id: int,
    payload: InterventionComplete,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    intervention = db.query(Intervention).filter(Intervention.id == intervention_id).with_for_update().first()
    if not intervention:
        raise HTTPException(status_code=404, detail="Intervention introuvable")
    if user.role == UserRole.TECHNICIAN and intervention.assigned_to_user_id != user.id:
        raise HTTPException(status_code=404, detail="Intervention introuvable")
    if user.role == UserRole.MANAGER:
        ensure_customer(db, intervention.customer_id, user)
    if intervention.status != InterventionStatus.IN_PROGRESS:
        raise HTTPException(status_code=422, detail="Seule une intervention en cours peut être clôturée")
    old_status = intervention.status
    now = datetime.now(timezone.utc)
    intervention.diagnosis = payload.diagnosis
    intervention.work_performed = payload.work_performed
    intervention.amount = payload.amount
    intervention.status = InterventionStatus.COMPLETED
    intervention.completed_at = now
    db.add(InterventionLog(
        intervention_id=intervention.id, actor_user_id=user.id,
        from_status=old_status, to_status=InterventionStatus.COMPLETED,
        note=payload.note or "Rapport technique enregistré et intervention clôturée.",
    ))
    if intervention.equipment_id:
        equipment = db.get(Equipment, intervention.equipment_id)
        if equipment:
            equipment.last_maintenance_at = now
            if intervention.contract_id:
                contract = db.get(ServiceContract, intervention.contract_id)
                if contract:
                    next_due = add_months(now.astimezone(ZoneInfo("Africa/Algiers")).date(), contract.visit_frequency_months)
                    equipment.next_maintenance_at = datetime.combine(next_due, time(9), tzinfo=ZoneInfo("Africa/Algiers"))
    audit(db, request, user, "intervention.complete", "intervention", intervention.id, {"reference": intervention.reference, "amount": payload.amount})
    db.commit()
    return db.query(Intervention).options(joinedload(Intervention.logs)).filter(Intervention.id == intervention_id).first()


@router.get("/dashboard/summary", response_model=DashboardSummary)
def dashboard_summary(db: Session = Depends(get_db), user: User = Depends(admin_or_manager)):
    local_tz = ZoneInfo("Africa/Algiers")
    today = datetime.now(local_tz).date()
    today_start = datetime.combine(today, time.min).replace(tzinfo=local_tz)
    tomorrow = today_start + timedelta(days=1)
    customers = db.query(Customer)
    equipment = db.query(Equipment).join(Customer, Equipment.customer_id == Customer.id)
    contracts = db.query(ServiceContract).join(Customer, ServiceContract.customer_id == Customer.id)
    interventions = db.query(Intervention).join(Customer, Intervention.customer_id == Customer.id)
    if user.role != UserRole.ADMIN:
        customers = customers.filter(Customer.branch_id == user.branch_id)
        equipment = equipment.filter(Customer.branch_id == user.branch_id)
        contracts = contracts.filter(Customer.branch_id == user.branch_id)
        interventions = interventions.filter(Customer.branch_id == user.branch_id)
    open_states = [InterventionStatus.REQUESTED, InterventionStatus.SCHEDULED, InterventionStatus.IN_PROGRESS]
    return DashboardSummary(
        customers_total=customers.filter(Customer.is_active.is_(True)).count(),
        equipment_total=equipment.filter(Equipment.status != EquipmentStatus.RETIRED).count(),
        active_contracts=contracts.filter(ServiceContract.status == ContractStatus.ACTIVE).count(),
        open_interventions=interventions.filter(Intervention.status.in_(open_states)).count(),
        urgent_interventions=interventions.filter(Intervention.priority == InterventionPriority.URGENT, Intervention.status.in_(open_states)).count(),
        scheduled_today=interventions.filter(Intervention.scheduled_at >= today_start, Intervention.scheduled_at < tomorrow, Intervention.status == InterventionStatus.SCHEDULED).count(),
        **billing_metrics(db, user, today),
    )


def billing_metrics(db: Session, user: User, today: date) -> dict:
    invoices = db.query(Invoice)
    parts = db.query(Part).filter(Part.is_active.is_(True), Part.stock_quantity <= Part.reorder_level)
    if user.role != UserRole.ADMIN:
        invoices = invoices.filter(Invoice.branch_id == user.branch_id)
        parts = parts.filter(Part.branch_id == user.branch_id)
    open_states = (InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID)
    month_start = today.replace(day=1)
    invoiced = invoices.filter(Invoice.status.in_((InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID, InvoiceStatus.PAID)), Invoice.issue_date >= month_start)
    invoiced_total = invoiced.with_entities(func.coalesce(func.sum(Invoice.total_ttc), 0)).scalar()
    outstanding = invoices.filter(Invoice.status.in_(open_states)).with_entities(func.coalesce(func.sum(Invoice.total_ttc - Invoice.amount_paid), 0)).scalar()
    return {
        "invoiced_month": Decimal(str(invoiced_total or 0)),
        "outstanding_total": Decimal(str(outstanding or 0)),
        "overdue_invoices": invoices.filter(Invoice.status.in_(open_states), Invoice.due_date < today).count(),
        "low_stock_parts": parts.count(),
    }


# ------------------------- Contract equipment and preventive maintenance -------------------------

@router.get("/contracts/{contract_id}/equipment", response_model=list[int])
def get_contract_equipment(contract_id: int, db: Session = Depends(get_db), user: User = Depends(admin_or_manager)):
    contract = db.query(ServiceContract).options(joinedload(ServiceContract.equipment)).filter(ServiceContract.id == contract_id).first()
    if not contract:
        raise HTTPException(status_code=404, detail="Contrat introuvable")
    ensure_customer(db, contract.customer_id, user)
    return sorted(item.id for item in contract.equipment)


@router.put("/contracts/{contract_id}/equipment", response_model=list[int])
def set_contract_equipment(
    contract_id: int,
    payload: ContractEquipmentUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(admin_or_manager),
):
    contract = db.get(ServiceContract, contract_id)
    if not contract:
        raise HTTPException(status_code=404, detail="Contrat introuvable")
    ensure_customer(db, contract.customer_id, user)
    unique_ids = sorted(set(payload.equipment_ids))
    if unique_ids:
        equipment = db.query(Equipment).filter(Equipment.id.in_(unique_ids)).all()
        if len(equipment) != len(unique_ids) or any(item.customer_id != contract.customer_id for item in equipment):
            raise HTTPException(status_code=422, detail="Tous les équipements doivent appartenir au client du contrat")
        contract.equipment = equipment
    else:
        contract.equipment = []
    db.commit()
    return unique_ids


@router.post("/contracts/{contract_id}/generate-maintenance", response_model=list[InterventionRead])
def generate_preventive_maintenance(
    contract_id: int,
    request: Request,
    months_ahead: int = Query(default=3, ge=1, le=12),
    db: Session = Depends(get_db),
    user: User = Depends(admin_or_manager),
):
    contract = db.query(ServiceContract).options(joinedload(ServiceContract.equipment)).filter(ServiceContract.id == contract_id).first()
    if not contract:
        raise HTTPException(status_code=404, detail="Contrat introuvable")
    ensure_customer(db, contract.customer_id, user)
    if contract.status != ContractStatus.ACTIVE:
        raise HTTPException(status_code=422, detail="Seuls les contrats actifs peuvent générer des maintenances")
    if not contract.equipment:
        raise HTTPException(status_code=422, detail="Associez au moins un équipement au contrat")
    created = generate_for_contract(db, contract, user.id, months_ahead)
    audit(db, request, user, "contract.generate_maintenance", "contract", contract.id, {"created": len(created)}, branch_id=None)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Génération concurrente détectée, réessayez") from None
    for item in created:
        db.refresh(item)
    return created


# -------------------------------------- Spare parts --------------------------------------

@router.get("/parts", response_model=Page[PartRead])
def list_parts(
    q: str | None = None,
    low_stock: bool = False,
    active: bool | None = True,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    query = db.query(Part)
    if active is not None:
        query = query.filter(Part.is_active.is_(active))
    if user.role != UserRole.ADMIN:
        query = query.filter(Part.branch_id == user.branch_id)
    if q:
        term = f"%{q.strip()}%"
        query = query.filter(or_(Part.sku.ilike(term), Part.name.ilike(term), Part.category.ilike(term)))
    if low_stock:
        query = query.filter(Part.stock_quantity <= Part.reorder_level)
    total = query.count()
    items = query.order_by(Part.name).offset((page - 1) * page_size).limit(page_size).all()
    return make_page(items, total, page, page_size)


@router.post("/parts", response_model=PartRead, status_code=201)
def create_part(payload: PartCreate, db: Session = Depends(get_db), user: User = Depends(admin_or_manager)):
    branch_id = payload.branch_id if user.role == UserRole.ADMIN else user.branch_id
    if user.role != UserRole.ADMIN and branch_id is None:
        raise HTTPException(status_code=403, detail="Votre compte doit être rattaché à une agence")
    ensure_branch(db, branch_id)
    duplicate_query = db.query(Part).filter(func.lower(Part.sku) == payload.sku.lower())
    duplicate_query = duplicate_query.filter(Part.branch_id.is_(None)) if branch_id is None else duplicate_query.filter(Part.branch_id == branch_id)
    if duplicate_query.first():
        raise HTTPException(status_code=409, detail="Cette référence SKU existe déjà dans cette agence")
    values = payload.model_dump(exclude={"branch_id"})
    part = Part(**values, branch_id=branch_id)
    db.add(part)
    db.flush()
    if part.stock_quantity > 0:
        db.add(PartStockMovement(
            part_id=part.id, user_id=user.id, movement_type="IN",
            quantity=part.stock_quantity, note="Stock initial à la création de la référence",
        ))
    db.commit()
    db.refresh(part)
    return part


@router.patch("/parts/{part_id}", response_model=PartRead)
def update_part(part_id: int, payload: PartUpdate, db: Session = Depends(get_db), user: User = Depends(admin_or_manager)):
    part = db.get(Part, part_id)
    if not part or (user.role != UserRole.ADMIN and part.branch_id != user.branch_id):
        raise HTTPException(status_code=404, detail="Pièce introuvable")
    values = payload.model_dump(exclude_unset=True)
    target_branch_id = values.get("branch_id", part.branch_id)
    target_sku = values.get("sku", part.sku)
    if "sku" in values or "branch_id" in values:
        duplicate_query = db.query(Part).filter(
            Part.id != part.id, func.lower(Part.sku) == target_sku.lower(),
        )
        duplicate_query = duplicate_query.filter(Part.branch_id.is_(None)) if target_branch_id is None else duplicate_query.filter(Part.branch_id == target_branch_id)
        if duplicate_query.first():
            raise HTTPException(status_code=409, detail="Cette référence SKU existe déjà dans cette agence")
    if "branch_id" in values:
        if user.role != UserRole.ADMIN:
            raise HTTPException(status_code=403, detail="Seul un administrateur peut déplacer un stock entre agences")
        ensure_branch(db, values["branch_id"])
        if values["branch_id"] != part.branch_id:
            raise HTTPException(status_code=422, detail="Le transfert de stock entre agences doit être effectué via une opération de transfert dédiée ; cette action directe est désactivée")
    for key, value in values.items():
        setattr(part, key, value)
    db.commit()
    db.refresh(part)
    return part


@router.post("/parts/{part_id}/adjust-stock", response_model=PartStockMovementRead, status_code=201)
def adjust_part_stock(part_id: int, payload: PartStockAdjustment, request: Request, db: Session = Depends(get_db), user: User = Depends(admin_or_manager)):
    part = db.get(Part, part_id)
    if not part or (user.role != UserRole.ADMIN and part.branch_id != user.branch_id):
        raise HTTPException(status_code=404, detail="Pièce introuvable")
    updated = db.query(Part).filter(
        Part.id == part.id,
        Part.stock_quantity + payload.delta >= 0,
    ).update({Part.stock_quantity: Part.stock_quantity + payload.delta}, synchronize_session=False)
    if not updated:
        raise HTTPException(status_code=422, detail="Le stock ne peut pas devenir négatif")
    movement = PartStockMovement(
        part_id=part.id, user_id=user.id, movement_type="IN" if payload.delta > 0 else "OUT",
        quantity=abs(payload.delta), note=payload.note,
    )
    db.add(movement)
    audit(db, request, user, "stock.adjust", "part", part.id, {"delta": payload.delta, "note": payload.note}, branch_id=part.branch_id)
    db.commit()
    db.refresh(movement)
    return movement


@router.get("/parts/{part_id}/movements", response_model=list[PartStockMovementRead])
def list_part_movements(part_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    part = db.get(Part, part_id)
    if not part or (user.role != UserRole.ADMIN and part.branch_id != user.branch_id):
        raise HTTPException(status_code=404, detail="Pièce introuvable")
    return db.query(PartStockMovement).filter(PartStockMovement.part_id == part_id).order_by(PartStockMovement.created_at.desc()).limit(100).all()


@router.post("/interventions/{intervention_id}/parts", response_model=PartUsageRead, status_code=201)
def add_part_to_intervention(
    intervention_id: int,
    payload: PartUsageCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    intervention = db.get(Intervention, intervention_id)
    if not intervention:
        raise HTTPException(status_code=404, detail="Intervention introuvable")
    ensure_customer(db, intervention.customer_id, user)
    if user.role == UserRole.TECHNICIAN and intervention.assigned_to_user_id != user.id:
        raise HTTPException(status_code=404, detail="Intervention introuvable")
    if intervention.status in {InterventionStatus.COMPLETED, InterventionStatus.CANCELLED}:
        raise HTTPException(status_code=422, detail="Impossible de modifier les pièces d'une intervention clôturée")
    part = db.query(Part).filter(Part.id == payload.part_id, Part.is_active.is_(True)).with_for_update().first()
    if not part or (user.role != UserRole.ADMIN and part.branch_id != user.branch_id):
        raise HTTPException(status_code=404, detail="Pièce introuvable ou inactive")
    updated = db.query(Part).filter(
        Part.id == part.id, Part.stock_quantity >= payload.quantity,
    ).update({Part.stock_quantity: Part.stock_quantity - payload.quantity}, synchronize_session=False)
    if not updated:
        raise HTTPException(status_code=422, detail="Stock insuffisant")
    usage = db.query(InterventionPart).filter(
        InterventionPart.intervention_id == intervention.id, InterventionPart.part_id == part.id,
    ).first()
    if usage:
        usage.quantity += payload.quantity
    else:
        usage = InterventionPart(
            intervention_id=intervention.id, part_id=part.id,
            quantity=payload.quantity, unit_price=part.unit_price,
        )
        db.add(usage)
    db.add(PartStockMovement(
        part_id=part.id, user_id=user.id, intervention_id=intervention.id,
        movement_type="OUT", quantity=payload.quantity,
        note=f"Consommation sur intervention {intervention.reference}",
    ))
    db.commit()
    db.refresh(usage)
    return PartUsageRead(
        id=usage.id, part_id=part.id, sku=part.sku, name=part.name,
        quantity=usage.quantity, unit=part.unit, unit_price=usage.unit_price,
        line_total=usage.quantity * usage.unit_price,
    )


@router.get("/interventions/{intervention_id}/parts", response_model=list[PartUsageRead])
def list_intervention_parts(intervention_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    intervention = db.get(Intervention, intervention_id)
    if not intervention:
        raise HTTPException(status_code=404, detail="Intervention introuvable")
    if user.role == UserRole.TECHNICIAN and intervention.assigned_to_user_id != user.id:
        raise HTTPException(status_code=404, detail="Intervention introuvable")
    if user.role == UserRole.MANAGER:
        ensure_customer(db, intervention.customer_id, user)
    usages = db.query(InterventionPart).options(joinedload(InterventionPart.part)).filter(InterventionPart.intervention_id == intervention_id).all()
    return [PartUsageRead(
        id=item.id, part_id=item.part_id, sku=item.part.sku, name=item.part.name,
        quantity=item.quantity, unit=item.part.unit, unit_price=item.unit_price,
        line_total=item.quantity * item.unit_price,
    ) for item in usages]



# -------------------------------------- Private attachments --------------------------------------

_ALLOWED_UPLOADS = {
    "image/jpeg": (".jpg", lambda data: data.startswith(b"\xff\xd8\xff")),
    "image/png": (".png", lambda data: data.startswith(b"\x89PNG\r\n\x1a\n")),
    "image/webp": (".webp", lambda data: len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP"),
    "application/pdf": (".pdf", lambda data: data.startswith(b"%PDF-")),
}


def ensure_intervention_access(db: Session, intervention_id: int, user: User) -> Intervention:
    intervention = db.get(Intervention, intervention_id)
    if not intervention:
        raise HTTPException(status_code=404, detail="Intervention introuvable")
    if user.role == UserRole.TECHNICIAN and intervention.assigned_to_user_id != user.id:
        raise HTTPException(status_code=404, detail="Intervention introuvable")
    if user.role == UserRole.MANAGER:
        ensure_customer(db, intervention.customer_id, user)
    return intervention


@router.post("/interventions/{intervention_id}/attachments", response_model=AttachmentRead, status_code=201)
def upload_intervention_attachment(
    intervention_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    intervention = ensure_intervention_access(db, intervention_id, user)
    if intervention.status in {InterventionStatus.COMPLETED, InterventionStatus.CANCELLED}:
        raise HTTPException(status_code=422, detail="Impossible d'ajouter un fichier à une intervention clôturée")
    content_type = (file.content_type or "").lower()
    rule = _ALLOWED_UPLOADS.get(content_type)
    if not rule:
        raise HTTPException(status_code=415, detail="Formats autorisés : JPG, PNG, WEBP et PDF")
    content = file.file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    if not content or len(content) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"Fichier vide ou supérieur à {settings.max_upload_mb} Mo")
    extension, signature_check = rule
    if not signature_check(content):
        raise HTTPException(status_code=415, detail="Le contenu du fichier ne correspond pas à son type déclaré")
    storage_key = f"{uuid4().hex}{extension}"
    upload_dir = FilePath(settings.upload_dir).resolve()
    upload_dir.mkdir(parents=True, exist_ok=True)
    destination = upload_dir / storage_key
    filename = FilePath(file.filename or f"document{extension}").name
    filename = re.sub(r"[^A-Za-z0-9._ -]", "_", filename)[:255] or f"document{extension}"
    try:
        destination.write_bytes(content)
        attachment = InterventionAttachment(
            intervention_id=intervention.id, uploaded_by_user_id=user.id,
            storage_key=storage_key, original_filename=filename,
            content_type=content_type, size_bytes=len(content),
        )
        db.add(attachment)
        db.commit()
        db.refresh(attachment)
        return attachment
    except Exception:
        destination.unlink(missing_ok=True)
        db.rollback()
        raise


@router.get("/interventions/{intervention_id}/attachments", response_model=list[AttachmentRead])
def list_intervention_attachments(intervention_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    ensure_intervention_access(db, intervention_id, user)
    return db.query(InterventionAttachment).filter(InterventionAttachment.intervention_id == intervention_id).order_by(InterventionAttachment.created_at.desc()).all()


@router.get("/attachments/{attachment_id}/download")
def download_attachment(attachment_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    attachment = db.get(InterventionAttachment, attachment_id)
    if not attachment:
        raise HTTPException(status_code=404, detail="Fichier introuvable")
    ensure_intervention_access(db, attachment.intervention_id, user)
    path = (FilePath(settings.upload_dir) / attachment.storage_key).resolve()
    if path.parent != FilePath(settings.upload_dir).resolve() or not path.is_file():
        raise HTTPException(status_code=404, detail="Fichier introuvable")
    return FileResponse(path, media_type=attachment.content_type, filename=attachment.original_filename)


# -------------------------------------- PDF service report --------------------------------------

@router.get("/interventions/{intervention_id}/report.pdf")
def intervention_pdf_report(intervention_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    intervention = db.query(Intervention).options(
        joinedload(Intervention.customer), joinedload(Intervention.equipment), joinedload(Intervention.logs),
    ).filter(Intervention.id == intervention_id).first()
    if not intervention:
        raise HTTPException(status_code=404, detail="Intervention introuvable")
    if user.role == UserRole.TECHNICIAN and intervention.assigned_to_user_id != user.id:
        raise HTTPException(status_code=404, detail="Intervention introuvable")
    if user.role == UserRole.MANAGER:
        ensure_customer(db, intervention.customer_id, user)
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    from reportlab.lib import colors
    from xml.sax.saxutils import escape

    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=18 * mm, leftMargin=18 * mm, topMargin=18 * mm, bottomMargin=18 * mm)
    styles = getSampleStyleSheet()
    story = [Paragraph("PROFIX FROID — RAPPORT D'INTERVENTION", styles["Title"]), Spacer(1, 8 * mm)]
    rows = [
        ["Référence", intervention.reference],
        ["Client", intervention.customer.company_name],
        ["Contact", intervention.customer.contact_name],
        ["Équipement", intervention.equipment.label if intervention.equipment else "Non spécifié"],
        ["Statut", intervention.status.value],
        ["Date prévue", intervention.scheduled_at.strftime("%d/%m/%Y %H:%M") if intervention.scheduled_at else "Non planifiée"],
        ["Date de clôture", intervention.completed_at.strftime("%d/%m/%Y %H:%M") if intervention.completed_at else "Non clôturée"],
        ["Priorité", intervention.priority.value],
    ]
    table = Table([[Paragraph(escape(str(a)), styles["BodyText"]), Paragraph(escape(str(b)), styles["BodyText"])] for a, b in rows], colWidths=[42 * mm, 120 * mm])
    table.setStyle(TableStyle([("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#EEF2F7")), ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D4DCE5")), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("PADDING", (0, 0), (-1, -1), 7)]))
    story.extend([table, Spacer(1, 8 * mm), Paragraph("Diagnostic", styles["Heading2"]), Paragraph(escape(intervention.diagnosis or "Non renseigné"), styles["BodyText"]), Spacer(1, 4 * mm), Paragraph("Travaux effectués", styles["Heading2"]), Paragraph(escape(intervention.work_performed or "Non renseigné"), styles["BodyText"]), Spacer(1, 4 * mm), Paragraph(f"Montant : {intervention.amount or 0} DA", styles["Heading2"])])
    parts = db.query(InterventionPart).options(joinedload(InterventionPart.part)).filter(InterventionPart.intervention_id == intervention_id).all()
    if parts:
        story.extend([Spacer(1, 6 * mm), Paragraph("Pièces utilisées", styles["Heading2"])])
        part_rows = [["Référence", "Désignation", "Qté", "Prix unit. (DA)"]]
        part_rows.extend([[item.part.sku, item.part.name, str(item.quantity), str(item.unit_price)] for item in parts])
        part_table = Table(part_rows, repeatRows=1, colWidths=[30 * mm, 75 * mm, 22 * mm, 35 * mm])
        part_table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#163A5F")), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("GRID", (0, 0), (-1, -1), 0.4, colors.grey), ("PADDING", (0, 0), (-1, -1), 6)]))
        story.append(part_table)
    story.extend([Spacer(1, 12 * mm), Paragraph("Document généré par ProFix Froid. Ce rapport décrit l'intervention enregistrée dans la plateforme.", styles["Italic"])])
    doc.build(story)
    buffer.seek(0)
    filename = f"rapport-{intervention.reference.lower()}.pdf"
    return StreamingResponse(buffer, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{filename}"'})


router.include_router(security_router)
router.include_router(billing_router)
router.include_router(monitoring_router)
