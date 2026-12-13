from datetime import date, datetime
from decimal import Decimal
from typing import ClassVar, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, EmailStr, Field, computed_field, field_validator, model_validator

from app.models import ContractStatus, EquipmentStatus, InterventionPriority, InterventionStatus, InvoiceStatus, PaymentMethod, QuoteStatus, UserRole


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True, use_enum_values=True)


T = TypeVar("T")


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int
    pages: int


class StrictPatch(BaseModel):
    """Reject explicit null for non-nullable fields on partial update schemas."""

    non_nullable_patch_fields: ClassVar[frozenset[str]] = frozenset()

    @model_validator(mode="before")
    @classmethod
    def reject_explicit_nulls(cls, value):
        if isinstance(value, dict):
            invalid = sorted(
                field for field in cls.non_nullable_patch_fields
                if field in value and value[field] is None
            )
            if invalid:
                raise ValueError(f"Champs obligatoires ne pouvant pas être null : {', '.join(invalid)}")
        return value


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=256)
    totp_code: str | None = Field(default=None, max_length=12)


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=160)
    password: str = Field(min_length=12, max_length=128)
    role: UserRole = UserRole.TECHNICIAN
    branch_id: int | None = None


class UserUpdate(StrictPatch):
    non_nullable_patch_fields = frozenset({"full_name", "role", "is_active"})
    full_name: str | None = Field(default=None, min_length=2, max_length=160)
    role: UserRole | None = None
    branch_id: int | None = None
    is_active: bool | None = None


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=12, max_length=128)


class BranchCreate(BaseModel):
    name: str = Field(min_length=2, max_length=140)
    code: str = Field(min_length=2, max_length=24, pattern=r"^[A-Z0-9_-]+$")
    city: str = Field(min_length=2, max_length=100)
    address: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=40)


class BranchUpdate(StrictPatch):
    non_nullable_patch_fields = frozenset({"name", "city", "is_active"})
    name: str | None = Field(default=None, min_length=2, max_length=140)
    city: str | None = Field(default=None, min_length=2, max_length=100)
    address: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=40)
    is_active: bool | None = None


class BranchRead(ORMModel):
    id: int
    name: str
    code: str
    city: str
    address: str | None
    phone: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class UserRead(ORMModel):
    id: int
    email: EmailStr
    full_name: str
    role: UserRole
    is_active: bool
    created_at: datetime
    branch_id: int | None = None
    mfa_enabled: bool = False
    locked_until: datetime | None = None


class CustomerBase(BaseModel):
    company_name: str = Field(min_length=2, max_length=180)
    contact_name: str = Field(min_length=2, max_length=160)
    phone: str = Field(min_length=6, max_length=40)
    email: EmailStr | None = None
    address: str = Field(min_length=3, max_length=255)
    city: str = Field(min_length=2, max_length=100)
    notes: str | None = Field(default=None, max_length=4000)
    is_active: bool = True
    branch_id: int | None = None
    nif: str | None = Field(default=None, max_length=32)
    rc_number: str | None = Field(default=None, max_length=40)
    nis: str | None = Field(default=None, max_length=32)
    tax_article: str | None = Field(default=None, max_length=32)


class CustomerCreate(CustomerBase):
    pass


class CustomerUpdate(StrictPatch):
    non_nullable_patch_fields = frozenset({"company_name", "contact_name", "phone", "address", "city", "is_active"})
    branch_id: int | None = None
    company_name: str | None = Field(default=None, min_length=2, max_length=180)
    contact_name: str | None = Field(default=None, min_length=2, max_length=160)
    phone: str | None = Field(default=None, min_length=6, max_length=40)
    email: EmailStr | None = None
    address: str | None = Field(default=None, min_length=3, max_length=255)
    city: str | None = Field(default=None, min_length=2, max_length=100)
    notes: str | None = Field(default=None, max_length=4000)
    is_active: bool | None = None
    nif: str | None = Field(default=None, max_length=32)
    rc_number: str | None = Field(default=None, max_length=40)
    nis: str | None = Field(default=None, max_length=32)
    tax_article: str | None = Field(default=None, max_length=32)


class CustomerRead(ORMModel):
    id: int
    company_name: str
    contact_name: str
    phone: str
    email: EmailStr | None
    address: str
    city: str
    notes: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime
    branch_id: int | None = None
    nif: str | None = None
    rc_number: str | None = None
    nis: str | None = None
    tax_article: str | None = None


class EquipmentBase(BaseModel):
    customer_id: int
    label: str = Field(min_length=2, max_length=160)
    category: str = Field(min_length=2, max_length=100)
    brand: str | None = Field(default=None, max_length=100)
    model: str | None = Field(default=None, max_length=100)
    serial_number: str | None = Field(default=None, max_length=120)
    location: str | None = Field(default=None, max_length=160)
    installation_date: date | None = None
    status: EquipmentStatus = EquipmentStatus.ACTIVE
    next_maintenance_at: datetime | None = None
    temp_min_c: Decimal | None = Field(default=None, ge=-80, le=60)
    temp_max_c: Decimal | None = Field(default=None, ge=-80, le=60)

    @model_validator(mode="after")
    def _check_range(self):
        if self.temp_min_c is not None and self.temp_max_c is not None and self.temp_min_c >= self.temp_max_c:
            raise ValueError("Le minimum doit être inférieur au maximum")
        return self


class EquipmentCreate(EquipmentBase):
    pass


class EquipmentUpdate(StrictPatch):
    non_nullable_patch_fields = frozenset({"customer_id", "label", "category", "status"})
    customer_id: int | None = None
    label: str | None = Field(default=None, min_length=2, max_length=160)
    category: str | None = Field(default=None, min_length=2, max_length=100)
    brand: str | None = Field(default=None, max_length=100)
    model: str | None = Field(default=None, max_length=100)
    serial_number: str | None = Field(default=None, max_length=120)
    location: str | None = Field(default=None, max_length=160)
    installation_date: date | None = None
    status: EquipmentStatus | None = None
    next_maintenance_at: datetime | None = None
    temp_min_c: Decimal | None = Field(default=None, ge=-80, le=60)
    temp_max_c: Decimal | None = Field(default=None, ge=-80, le=60)


class EquipmentRead(ORMModel):
    id: int
    customer_id: int
    label: str
    category: str
    brand: str | None
    model: str | None
    serial_number: str | None
    location: str | None
    installation_date: date | None
    status: EquipmentStatus
    last_maintenance_at: datetime | None
    next_maintenance_at: datetime | None
    temp_min_c: Decimal | None = None
    temp_max_c: Decimal | None = None
    has_ingest_key: bool = False
    created_at: datetime
    updated_at: datetime


class ContractBase(BaseModel):
    customer_id: int
    reference: str = Field(min_length=3, max_length=40)
    plan_name: str = Field(min_length=2, max_length=100)
    start_date: date
    end_date: date
    monthly_fee: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    visit_frequency_months: int = Field(default=3, ge=1, le=12)
    status: ContractStatus = ContractStatus.DRAFT
    terms: str | None = Field(default=None, max_length=5000)

    @model_validator(mode="after")
    def check_dates(self):
        if self.end_date < self.start_date:
            raise ValueError("La date de fin doit être postérieure à la date de début")
        return self


class ContractCreate(ContractBase):
    pass


class ContractUpdate(StrictPatch):
    non_nullable_patch_fields = frozenset({"plan_name", "start_date", "end_date", "monthly_fee", "visit_frequency_months", "status"})
    plan_name: str | None = Field(default=None, min_length=2, max_length=100)
    start_date: date | None = None
    end_date: date | None = None
    monthly_fee: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    visit_frequency_months: int | None = Field(default=None, ge=1, le=12)
    status: ContractStatus | None = None
    terms: str | None = Field(default=None, max_length=5000)


class ContractEquipmentUpdate(BaseModel):
    equipment_ids: list[int] = Field(default_factory=list, max_length=200)


class ContractRead(ORMModel):
    id: int
    customer_id: int
    reference: str
    plan_name: str
    start_date: date
    end_date: date
    monthly_fee: Decimal
    visit_frequency_months: int
    status: ContractStatus
    terms: str | None
    created_at: datetime
    updated_at: datetime


class InterventionBase(BaseModel):
    customer_id: int
    equipment_id: int | None = None
    assigned_to_user_id: int | None = None
    title: str = Field(min_length=3, max_length=180)
    description: str | None = Field(default=None, max_length=5000)
    priority: InterventionPriority = InterventionPriority.NORMAL
    scheduled_at: datetime | None = None


class InterventionCreate(InterventionBase):
    pass


class InterventionUpdate(StrictPatch):
    non_nullable_patch_fields = frozenset({"title", "priority"})
    equipment_id: int | None = None
    assigned_to_user_id: int | None = None
    title: str | None = Field(default=None, min_length=3, max_length=180)
    description: str | None = Field(default=None, max_length=5000)
    priority: InterventionPriority | None = None
    scheduled_at: datetime | None = None
    diagnosis: str | None = Field(default=None, max_length=5000)
    work_performed: str | None = Field(default=None, max_length=5000)
    amount: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)

    @field_validator("diagnosis", "work_performed")
    @classmethod
    def normalize_report_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class InterventionStatusUpdate(BaseModel):
    status: InterventionStatus
    note: str | None = Field(default=None, max_length=2000)


class InterventionComplete(BaseModel):
    diagnosis: str = Field(min_length=3, max_length=5000)
    work_performed: str = Field(min_length=3, max_length=5000)
    amount: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    note: str | None = Field(default=None, max_length=2000)

    @field_validator("diagnosis", "work_performed")
    @classmethod
    def clean_report(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 3:
            raise ValueError("Le compte rendu doit contenir au moins 3 caractères")
        return value


class InterventionLogRead(ORMModel):
    id: int
    actor_user_id: int
    from_status: InterventionStatus | None
    to_status: InterventionStatus
    note: str | None
    created_at: datetime


class InterventionRead(ORMModel):
    id: int
    reference: str
    customer_id: int
    equipment_id: int | None
    assigned_to_user_id: int | None
    created_by_user_id: int
    title: str
    description: str | None
    priority: InterventionPriority
    status: InterventionStatus
    scheduled_at: datetime | None
    started_at: datetime | None
    completed_at: datetime | None
    diagnosis: str | None
    work_performed: str | None
    amount: Decimal | None
    created_at: datetime
    updated_at: datetime
    logs: list[InterventionLogRead] = Field(default_factory=list)
    contract_id: int | None = None
    maintenance_due_date: date | None = None
    auto_source: str | None = None


class PartCreate(BaseModel):
    branch_id: int | None = None
    sku: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=2, max_length=180)
    category: str = Field(min_length=2, max_length=100)
    unit: str = Field(default="unité", min_length=1, max_length=24)
    unit_price: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    stock_quantity: Decimal = Field(default=0, ge=0, max_digits=12, decimal_places=3)
    reorder_level: Decimal = Field(default=0, ge=0, max_digits=12, decimal_places=3)


class PartUpdate(StrictPatch):
    non_nullable_patch_fields = frozenset({"sku", "name", "category", "unit", "unit_price", "reorder_level", "is_active"})
    branch_id: int | None = None
    sku: str | None = Field(default=None, min_length=2, max_length=64)
    name: str | None = Field(default=None, min_length=2, max_length=180)
    category: str | None = Field(default=None, min_length=2, max_length=100)
    unit: str | None = Field(default=None, min_length=1, max_length=24)
    unit_price: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    reorder_level: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=3)
    is_active: bool | None = None


class PartRead(ORMModel):
    id: int
    branch_id: int | None
    sku: str
    name: str
    category: str
    unit: str
    unit_price: Decimal
    stock_quantity: Decimal
    reorder_level: Decimal
    is_active: bool
    created_at: datetime
    updated_at: datetime


class PartStockAdjustment(BaseModel):
    delta: Decimal = Field(max_digits=12, decimal_places=3)
    note: str = Field(min_length=3, max_length=500)

    @field_validator("delta")
    @classmethod
    def nonzero_delta(cls, value: Decimal) -> Decimal:
        if value == 0:
            raise ValueError("La variation de stock doit être différente de zéro")
        return value

    @field_validator("note")
    @classmethod
    def clean_note(cls, value: str) -> str:
        return value.strip()


class PartStockMovementRead(ORMModel):
    id: int
    part_id: int
    user_id: int
    intervention_id: int | None
    movement_type: str
    quantity: Decimal
    note: str
    created_at: datetime


class PartUsageCreate(BaseModel):
    part_id: int
    quantity: Decimal = Field(gt=0, max_digits=12, decimal_places=3)


class PartUsageRead(BaseModel):
    id: int
    part_id: int
    sku: str
    name: str
    quantity: Decimal
    unit: str
    unit_price: Decimal
    line_total: Decimal


class AttachmentRead(ORMModel):
    id: int
    intervention_id: int
    original_filename: str
    content_type: str
    size_bytes: int
    created_at: datetime


class DashboardSummary(BaseModel):
    customers_total: int
    equipment_total: int
    active_contracts: int
    open_interventions: int
    urgent_interventions: int
    scheduled_today: int
    invoiced_month: Decimal = Decimal("0")
    outstanding_total: Decimal = Decimal("0")
    overdue_invoices: int = 0
    low_stock_parts: int = 0


# ----------------------------------- Sécurité -----------------------------------

class MfaSetupRead(BaseModel):
    secret: str
    otpauth_uri: str
    qr_svg: str


class MfaCode(BaseModel):
    code: str = Field(min_length=6, max_length=12)


class MfaDisable(BaseModel):
    password: str = Field(min_length=1, max_length=128)
    code: str = Field(min_length=6, max_length=12)


class ForgotPassword(BaseModel):
    email: EmailStr


class ResetPassword(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    new_password: str = Field(min_length=12, max_length=128)


class AuditLogRead(ORMModel):
    id: int
    created_at: datetime
    actor_user_id: int | None
    actor_email: str | None
    action: str
    entity_type: str | None
    entity_id: int | None
    branch_id: int | None
    ip_address: str | None
    detail: str | None


# ----------------------------------- Facturation -----------------------------------

class LineIn(BaseModel):
    description: str = Field(min_length=2, max_length=300)
    quantity: Decimal = Field(gt=0, max_digits=12, decimal_places=3)
    unit_price: Decimal = Field(ge=0, max_digits=12, decimal_places=2)

    @field_validator("description")
    @classmethod
    def strip_description(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Description trop courte")
        return value


class LineRead(ORMModel):
    id: int
    position: int
    description: str
    quantity: Decimal
    unit_price: Decimal

    @computed_field  # type: ignore[prop-decorator]
    @property
    def line_total(self) -> Decimal:
        return (Decimal(self.quantity) * Decimal(self.unit_price)).quantize(Decimal("0.01"))


def _check_tva(value: Decimal | None) -> Decimal | None:
    if value is not None and value not in (Decimal("0"), Decimal("9"), Decimal("19")):
        raise ValueError("Taux de TVA autorisés : 0, 9 ou 19")
    return value


class QuoteCreate(BaseModel):
    customer_id: int
    valid_until: date | None = None
    tva_rate: Decimal | None = None
    notes: str | None = Field(default=None, max_length=2000)
    lines: list[LineIn] = Field(min_length=1, max_length=100)

    _tva = field_validator("tva_rate")(_check_tva)


class QuoteUpdate(BaseModel):
    valid_until: date | None = None
    tva_rate: Decimal | None = None
    notes: str | None = Field(default=None, max_length=2000)
    lines: list[LineIn] | None = Field(default=None, min_length=1, max_length=100)

    _tva = field_validator("tva_rate")(_check_tva)


class QuoteStatusUpdate(BaseModel):
    status: QuoteStatus


class QuoteRead(ORMModel):
    id: int
    number: str
    customer_id: int
    customer_name: str
    status: QuoteStatus
    issue_date: date
    valid_until: date
    tva_rate: Decimal
    subtotal_ht: Decimal
    tva_amount: Decimal
    total_ttc: Decimal
    notes: str | None
    invoice_id: int | None = None
    lines: list[LineRead]
    created_at: datetime
    updated_at: datetime


class InvoiceCreate(BaseModel):
    customer_id: int
    due_date: date | None = None
    tva_rate: Decimal | None = None
    notes: str | None = Field(default=None, max_length=2000)
    lines: list[LineIn] = Field(min_length=1, max_length=100)

    _tva = field_validator("tva_rate")(_check_tva)


class InvoiceFromIntervention(BaseModel):
    due_date: date | None = None
    tva_rate: Decimal | None = None
    notes: str | None = Field(default=None, max_length=2000)

    _tva = field_validator("tva_rate")(_check_tva)


class InvoiceUpdate(BaseModel):
    due_date: date | None = None
    tva_rate: Decimal | None = None
    notes: str | None = Field(default=None, max_length=2000)
    lines: list[LineIn] | None = Field(default=None, min_length=1, max_length=100)

    _tva = field_validator("tva_rate")(_check_tva)


class InvoiceCancel(BaseModel):
    reason: str = Field(min_length=5, max_length=500)


class PaymentCreate(BaseModel):
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    method: PaymentMethod
    paid_on: date | None = None
    reference: str | None = Field(default=None, max_length=120)


class PaymentRead(ORMModel):
    id: int
    amount: Decimal
    method: PaymentMethod
    paid_on: date
    reference: str | None
    recorded_by_user_id: int
    created_at: datetime


class InvoiceSummary(BaseModel):
    id: int
    number: str | None
    status: InvoiceStatus
    customer_id: int
    customer_name: str
    intervention_id: int | None
    contract_id: int | None = None
    period_start: date | None = None
    period_end: date | None = None
    issue_date: date | None
    due_date: date | None
    total_ttc: Decimal
    amount_paid: Decimal
    balance_due: Decimal
    overdue: bool


class InvoiceRead(InvoiceSummary):
    tva_rate: Decimal
    subtotal_ht: Decimal
    tva_amount: Decimal
    notes: str | None
    quote_id: int | None
    bill_to_name: str | None
    bill_to_address: str | None
    bill_to_nif: str | None
    bill_to_rc: str | None
    bill_to_nis: str | None
    bill_to_ai: str | None
    cancel_reason: str | None
    lines: list[LineRead]
    payments: list[PaymentRead]
    created_at: datetime
    updated_at: datetime


class ReadingCreate(BaseModel):
    value_c: Decimal = Field(ge=-80, le=60, decimal_places=1, max_digits=4)
    recorded_at: datetime | None = None


class ReadingRead(ORMModel):
    id: int
    equipment_id: int
    value_c: Decimal
    recorded_at: datetime
    source: str
    out_of_range: bool


class ReadingResult(BaseModel):
    reading: ReadingRead
    out_of_range: bool
    alert_intervention_id: int | None = None
    alert_created: bool = False


class IngestKeyRead(BaseModel):
    equipment_id: int
    key: str


class MonitoringItem(BaseModel):
    equipment_id: int
    label: str
    customer_id: int
    location: str | None
    temp_min_c: Decimal | None
    temp_max_c: Decimal | None
    last_value_c: Decimal | None
    last_at: datetime | None
    state: str  # ok | alert | no_data | stale
    open_alert_intervention_id: int | None = None


class SubscriptionInvoicingRequest(BaseModel):
    """Mois à facturer au format AAAA-MM (mois courant si absent)."""
    period: str | None = Field(default=None, pattern=r"^\d{4}-(0[1-9]|1[0-2])$")


class SubscriptionPreviewItem(BaseModel):
    contract_id: int
    contract_reference: str
    plan_name: str
    customer_id: int
    customer_name: str
    monthly_fee: Decimal
    amount_ht: Decimal
    already_invoiced: bool


class SubscriptionPreview(BaseModel):
    period_start: date
    period_end: date
    items: list[SubscriptionPreviewItem]
    total_ht: Decimal


class SubscriptionRun(BaseModel):
    period_start: date
    period_end: date
    created: list[InvoiceSummary]
    skipped: int
    total_ttc: Decimal
