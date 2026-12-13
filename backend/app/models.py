from datetime import date, datetime, timezone
from decimal import Decimal
from enum import Enum

from sqlalchemy import Boolean, Date, DateTime, Enum as SAEnum, ForeignKey, Index, Integer, Numeric, String, Text, Table, Column, UniqueConstraint, false, text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import TypeDecorator

from app.db.base import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class UTCDateTime(TypeDecorator):
    """DateTime stocké en UTC, toujours restitué avec tzinfo=UTC.

    SQLite perd le fuseau horaire ; sans ce type, l'API renvoyait des dates « naïves »
    interprétées par le navigateur comme heure locale (décalage d'une heure en Algérie).
    """

    impl = DateTime
    cache_ok = True

    def __init__(self) -> None:
        super().__init__(timezone=True)

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)


def enum_type(enum_cls: type[Enum], name: str) -> SAEnum:
    return SAEnum(enum_cls, name=name, native_enum=False, create_constraint=True, values_callable=lambda items: [item.value for item in items])


class UserRole(str, Enum):
    ADMIN = "admin"
    MANAGER = "manager"
    TECHNICIAN = "technician"


class EquipmentStatus(str, Enum):
    ACTIVE = "active"
    OUT_OF_SERVICE = "out_of_service"
    RETIRED = "retired"


class ContractStatus(str, Enum):
    DRAFT = "draft"
    ACTIVE = "active"
    PAUSED = "paused"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


class InterventionStatus(str, Enum):
    REQUESTED = "requested"
    SCHEDULED = "scheduled"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class InterventionPriority(str, Enum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, onupdate=utcnow, nullable=False)


class Branch(TimestampMixin, Base):
    __tablename__ = "branches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(140), nullable=False)
    code: Mapped[str] = mapped_column(String(24), unique=True, index=True, nullable=False)
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    address: Mapped[str | None] = mapped_column(String(255), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(40), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    users: Mapped[list["User"]] = relationship(back_populates="branch")
    customers: Mapped[list["Customer"]] = relationship(back_populates="branch")


class AuthSession(Base):
    __tablename__ = "auth_sessions"

    jti: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, index=True)
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    created_ip: Mapped[str | None] = mapped_column(String(64), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(String(512), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)


class User(TimestampMixin, Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(enum_type(UserRole, "user_role"), default=UserRole.TECHNICIAN, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    branch_id: Mapped[int | None] = mapped_column(ForeignKey("branches.id", ondelete="SET NULL"), index=True, nullable=True)
    failed_login_count: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"), nullable=False)
    locked_until: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    mfa_secret: Mapped[str | None] = mapped_column(String(64), nullable=True)
    mfa_enabled: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false(), nullable=False)
    mfa_last_step: Mapped[int | None] = mapped_column(Integer, nullable=True)

    branch: Mapped[Branch | None] = relationship(back_populates="users")
    assigned_interventions: Mapped[list["Intervention"]] = relationship(back_populates="assigned_to", foreign_keys="Intervention.assigned_to_user_id")


class Customer(TimestampMixin, Base):
    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_name: Mapped[str] = mapped_column(String(180), index=True, nullable=False)
    contact_name: Mapped[str] = mapped_column(String(160), nullable=False)
    phone: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    address: Mapped[str] = mapped_column(String(255), nullable=False)
    city: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    branch_id: Mapped[int | None] = mapped_column(ForeignKey("branches.id", ondelete="RESTRICT"), index=True, nullable=True)
    nif: Mapped[str | None] = mapped_column(String(32), nullable=True)
    rc_number: Mapped[str | None] = mapped_column(String(40), nullable=True)
    nis: Mapped[str | None] = mapped_column(String(32), nullable=True)
    tax_article: Mapped[str | None] = mapped_column(String(32), nullable=True)

    branch: Mapped[Branch | None] = relationship(back_populates="customers")
    equipment: Mapped[list["Equipment"]] = relationship(back_populates="customer", cascade="all, delete-orphan")
    contracts: Mapped[list["ServiceContract"]] = relationship(back_populates="customer", cascade="all, delete-orphan")
    interventions: Mapped[list["Intervention"]] = relationship(back_populates="customer")


class Equipment(TimestampMixin, Base):
    __tablename__ = "equipment"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="RESTRICT"), index=True, nullable=False)
    label: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    brand: Mapped[str | None] = mapped_column(String(100), nullable=True)
    model: Mapped[str | None] = mapped_column(String(100), nullable=True)
    serial_number: Mapped[str | None] = mapped_column(String(120), nullable=True, index=True)
    location: Mapped[str | None] = mapped_column(String(160), nullable=True)
    installation_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[EquipmentStatus] = mapped_column(enum_type(EquipmentStatus, "equipment_status"), default=EquipmentStatus.ACTIVE, nullable=False)
    last_maintenance_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    next_maintenance_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    # Surveillance de température (facultative) : plage admise et clé d'envoi des relevés
    temp_min_c: Mapped[Decimal | None] = mapped_column(Numeric(5, 1), nullable=True)
    temp_max_c: Mapped[Decimal | None] = mapped_column(Numeric(5, 1), nullable=True)
    ingest_key_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=True, index=True)
    ingest_key_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    @property
    def has_ingest_key(self) -> bool:
        return bool(self.ingest_key_hash)

    customer: Mapped[Customer] = relationship(back_populates="equipment")
    service_contracts: Mapped[list["ServiceContract"]] = relationship(secondary="contract_equipment", back_populates="equipment")
    interventions: Mapped[list["Intervention"]] = relationship(back_populates="equipment")


class ServiceContract(TimestampMixin, Base):
    __tablename__ = "service_contracts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="RESTRICT"), index=True, nullable=False)
    reference: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    plan_name: Mapped[str] = mapped_column(String(100), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    monthly_fee: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    visit_frequency_months: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    status: Mapped[ContractStatus] = mapped_column(enum_type(ContractStatus, "contract_status"), default=ContractStatus.DRAFT, nullable=False)
    terms: Mapped[str | None] = mapped_column(Text, nullable=True)

    customer: Mapped[Customer] = relationship(back_populates="contracts")
    equipment: Mapped[list["Equipment"]] = relationship(secondary="contract_equipment", back_populates="service_contracts")


class Intervention(TimestampMixin, Base):
    __tablename__ = "interventions"
    __table_args__ = (UniqueConstraint("contract_id", "equipment_id", "maintenance_due_date", name="uq_contract_equipment_due"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    reference: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="RESTRICT"), index=True, nullable=False)
    equipment_id: Mapped[int | None] = mapped_column(ForeignKey("equipment.id", ondelete="RESTRICT"), index=True, nullable=True)
    assigned_to_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True, nullable=True)
    created_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    priority: Mapped[InterventionPriority] = mapped_column(enum_type(InterventionPriority, "intervention_priority"), default=InterventionPriority.NORMAL, nullable=False)
    status: Mapped[InterventionStatus] = mapped_column(enum_type(InterventionStatus, "intervention_status"), default=InterventionStatus.REQUESTED, nullable=False)
    scheduled_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    diagnosis: Mapped[str | None] = mapped_column(Text, nullable=True)
    work_performed: Mapped[str | None] = mapped_column(Text, nullable=True)
    amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    contract_id: Mapped[int | None] = mapped_column(ForeignKey("service_contracts.id", ondelete="SET NULL"), index=True, nullable=True)
    maintenance_due_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    auto_source: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)

    customer: Mapped[Customer] = relationship(back_populates="interventions")
    equipment: Mapped[Equipment | None] = relationship(back_populates="interventions")
    assigned_to: Mapped[User | None] = relationship(back_populates="assigned_interventions", foreign_keys=[assigned_to_user_id])
    logs: Mapped[list["InterventionLog"]] = relationship(back_populates="intervention", cascade="all, delete-orphan", order_by="InterventionLog.created_at")


class InterventionLog(Base):
    __tablename__ = "intervention_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    intervention_id: Mapped[int] = mapped_column(ForeignKey("interventions.id", ondelete="CASCADE"), index=True, nullable=False)
    actor_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    from_status: Mapped[InterventionStatus | None] = mapped_column(enum_type(InterventionStatus, "log_from_status"), nullable=True)
    to_status: Mapped[InterventionStatus] = mapped_column(enum_type(InterventionStatus, "log_to_status"), nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)

    intervention: Mapped[Intervention] = relationship(back_populates="logs")


# A contract may cover several pieces of equipment; an equipment item can be
# covered by more than one contract only when the business rules allow it.
contract_equipment = Table(
    "contract_equipment", Base.metadata,
    Column("contract_id", ForeignKey("service_contracts.id", ondelete="CASCADE"), primary_key=True),
    Column("equipment_id", ForeignKey("equipment.id", ondelete="CASCADE"), primary_key=True),
)


class Part(TimestampMixin, Base):
    __tablename__ = "parts"
    __table_args__ = (
        UniqueConstraint("branch_id", "sku", name="uq_parts_branch_sku"),
        Index(
            "uq_parts_central_sku", "sku", unique=True,
            sqlite_where=text("branch_id IS NULL"),
            postgresql_where=text("branch_id IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    branch_id: Mapped[int | None] = mapped_column(ForeignKey("branches.id", ondelete="SET NULL"), index=True, nullable=True)
    sku: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(180), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(100), nullable=False)
    unit: Mapped[str] = mapped_column(String(24), default="unité", nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    stock_quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), default=0, nullable=False)
    reorder_level: Mapped[Decimal] = mapped_column(Numeric(12, 3), default=0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    branch: Mapped[Branch | None] = relationship()
    movements: Mapped[list["PartStockMovement"]] = relationship(back_populates="part", cascade="all, delete-orphan", order_by="PartStockMovement.created_at")


class PartStockMovement(Base):
    __tablename__ = "part_stock_movements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    part_id: Mapped[int] = mapped_column(ForeignKey("parts.id", ondelete="RESTRICT"), index=True, nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    intervention_id: Mapped[int | None] = mapped_column(ForeignKey("interventions.id", ondelete="SET NULL"), index=True, nullable=True)
    movement_type: Mapped[str] = mapped_column(String(16), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    note: Mapped[str] = mapped_column(String(500), nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)

    part: Mapped[Part] = relationship(back_populates="movements")


class InterventionPart(Base):
    __tablename__ = "intervention_parts"
    __table_args__ = (UniqueConstraint("intervention_id", "part_id", name="uq_intervention_part"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    intervention_id: Mapped[int] = mapped_column(ForeignKey("interventions.id", ondelete="CASCADE"), index=True, nullable=False)
    part_id: Mapped[int] = mapped_column(ForeignKey("parts.id", ondelete="RESTRICT"), index=True, nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)

    part: Mapped[Part] = relationship()


class InterventionAttachment(Base):
    __tablename__ = "intervention_attachments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    intervention_id: Mapped[int] = mapped_column(ForeignKey("interventions.id", ondelete="CASCADE"), index=True, nullable=False)
    uploaded_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(100), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)


# ----------------------------------- Sécurité et traçabilité -----------------------------------

class PasswordResetToken(Base):
    __tablename__ = "password_reset_tokens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (Index("ix_audit_logs_created_at", "created_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
    actor_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True, nullable=True)
    actor_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    action: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    entity_type: Mapped[str | None] = mapped_column(String(48), nullable=True)
    entity_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    branch_id: Mapped[int | None] = mapped_column(Integer, index=True, nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    detail: Mapped[str | None] = mapped_column(Text, nullable=True)


# ----------------------------------- Facturation -----------------------------------

class QuoteStatus(str, Enum):
    DRAFT = "draft"
    SENT = "sent"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    EXPIRED = "expired"


class InvoiceStatus(str, Enum):
    DRAFT = "draft"
    ISSUED = "issued"
    PARTIALLY_PAID = "partially_paid"
    PAID = "paid"
    CANCELLED = "cancelled"


class PaymentMethod(str, Enum):
    CASH = "cash"
    BANK_TRANSFER = "bank_transfer"
    CHEQUE = "cheque"
    CARD = "card"
    OTHER = "other"


class DocumentSequence(Base):
    """Compteur annuel sans trou pour les devis et factures."""

    __tablename__ = "document_sequences"

    kind: Mapped[str] = mapped_column(String(16), primary_key=True)
    year: Mapped[int] = mapped_column(Integer, primary_key=True)
    last_number: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class Quote(TimestampMixin, Base):
    __tablename__ = "quotes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    number: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="RESTRICT"), index=True, nullable=False)
    branch_id: Mapped[int | None] = mapped_column(Integer, index=True, nullable=True)
    status: Mapped[QuoteStatus] = mapped_column(enum_type(QuoteStatus, "quote_status"), default=QuoteStatus.DRAFT, nullable=False)
    issue_date: Mapped[date] = mapped_column(Date, nullable=False)
    valid_until: Mapped[date] = mapped_column(Date, nullable=False)
    tva_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    subtotal_ht: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    tva_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    total_ttc: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)

    customer: Mapped[Customer] = relationship()
    lines: Mapped[list["QuoteLine"]] = relationship(back_populates="quote", cascade="all, delete-orphan", order_by="QuoteLine.position")


class QuoteLine(Base):
    __tablename__ = "quote_lines"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    quote_id: Mapped[int] = mapped_column(ForeignKey("quotes.id", ondelete="CASCADE"), index=True, nullable=False)
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    description: Mapped[str] = mapped_column(String(300), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    quote: Mapped[Quote] = relationship(back_populates="lines")


class Invoice(TimestampMixin, Base):
    __tablename__ = "invoices"
    __table_args__ = (
        Index(
            "uq_invoice_active_intervention", "intervention_id", unique=True,
            sqlite_where=text("intervention_id IS NOT NULL AND status <> 'cancelled'"),
            postgresql_where=text("intervention_id IS NOT NULL AND status <> 'cancelled'"),
        ),
        # Une seule facture vivante par contrat et par mois (abonnement).
        Index(
            "uq_invoice_contract_period", "contract_id", "period_start", unique=True,
            sqlite_where=text("contract_id IS NOT NULL AND period_start IS NOT NULL AND status <> 'cancelled'"),
            postgresql_where=text("contract_id IS NOT NULL AND period_start IS NOT NULL AND status <> 'cancelled'"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    number: Mapped[str | None] = mapped_column(String(32), unique=True, index=True, nullable=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="RESTRICT"), index=True, nullable=False)
    branch_id: Mapped[int | None] = mapped_column(Integer, index=True, nullable=True)
    intervention_id: Mapped[int | None] = mapped_column(ForeignKey("interventions.id", ondelete="SET NULL"), index=True, nullable=True)
    quote_id: Mapped[int | None] = mapped_column(ForeignKey("quotes.id", ondelete="SET NULL"), index=True, nullable=True)
    # Facturation d'abonnement : contrat source et mois couvert (immuable après création)
    contract_id: Mapped[int | None] = mapped_column(ForeignKey("service_contracts.id", ondelete="SET NULL"), index=True, nullable=True)
    period_start: Mapped[date | None] = mapped_column(Date, nullable=True)
    period_end: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[InvoiceStatus] = mapped_column(enum_type(InvoiceStatus, "invoice_status"), default=InvoiceStatus.DRAFT, nullable=False, index=True)
    issue_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    tva_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    subtotal_ht: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    tva_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    total_ttc: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    amount_paid: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Identité du client figée à l'émission (une facture émise ne change plus).
    bill_to_name: Mapped[str | None] = mapped_column(String(180), nullable=True)
    bill_to_address: Mapped[str | None] = mapped_column(String(300), nullable=True)
    bill_to_nif: Mapped[str | None] = mapped_column(String(32), nullable=True)
    bill_to_rc: Mapped[str | None] = mapped_column(String(40), nullable=True)
    bill_to_nis: Mapped[str | None] = mapped_column(String(32), nullable=True)
    bill_to_ai: Mapped[str | None] = mapped_column(String(32), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    cancel_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)

    customer: Mapped[Customer] = relationship()
    lines: Mapped[list["InvoiceLine"]] = relationship(back_populates="invoice", cascade="all, delete-orphan", order_by="InvoiceLine.position")
    payments: Mapped[list["Payment"]] = relationship(back_populates="invoice", cascade="all, delete-orphan", order_by="Payment.created_at")


class InvoiceLine(Base):
    __tablename__ = "invoice_lines"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("invoices.id", ondelete="CASCADE"), index=True, nullable=False)
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    description: Mapped[str] = mapped_column(String(300), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    invoice: Mapped[Invoice] = relationship(back_populates="lines")


class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("invoices.id", ondelete="CASCADE"), index=True, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    method: Mapped[PaymentMethod] = mapped_column(enum_type(PaymentMethod, "payment_method"), nullable=False)
    paid_on: Mapped[date] = mapped_column(Date, nullable=False)
    reference: Mapped[str | None] = mapped_column(String(120), nullable=True)
    recorded_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)

    invoice: Mapped[Invoice] = relationship(back_populates="payments")


class TemperatureReading(Base):
    __tablename__ = "temperature_readings"
    __table_args__ = (Index("ix_temp_equipment_time", "equipment_id", "recorded_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    equipment_id: Mapped[int] = mapped_column(ForeignKey("equipment.id", ondelete="CASCADE"), nullable=False)
    value_c: Mapped[Decimal] = mapped_column(Numeric(5, 1), nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
    source: Mapped[str] = mapped_column(String(16), default="manual", nullable=False)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    out_of_range: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false(), nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
