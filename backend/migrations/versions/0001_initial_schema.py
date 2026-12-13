"""Initial production schema.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-11-24
"""
from alembic import op
import sqlalchemy as sa

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def enum(name, values):
    return sa.Enum(*values, name=name, native_enum=False, create_constraint=True)


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("full_name", sa.String(160), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("role", enum("user_role", ["admin", "manager", "technician"]), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "customers",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("company_name", sa.String(180), nullable=False),
        sa.Column("contact_name", sa.String(160), nullable=False),
        sa.Column("phone", sa.String(40), nullable=False),
        sa.Column("email", sa.String(255)),
        sa.Column("address", sa.String(255), nullable=False),
        sa.Column("city", sa.String(100), nullable=False),
        sa.Column("notes", sa.Text()),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_customers_company_name", "customers", ["company_name"])
    op.create_index("ix_customers_phone", "customers", ["phone"])
    op.create_index("ix_customers_city", "customers", ["city"])

    op.create_table(
        "equipment",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("customer_id", sa.Integer(), sa.ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("label", sa.String(160), nullable=False),
        sa.Column("category", sa.String(100), nullable=False),
        sa.Column("brand", sa.String(100)),
        sa.Column("model", sa.String(100)),
        sa.Column("serial_number", sa.String(120)),
        sa.Column("location", sa.String(160)),
        sa.Column("installation_date", sa.Date()),
        sa.Column("status", enum("equipment_status", ["active", "out_of_service", "retired"]), nullable=False),
        sa.Column("last_maintenance_at", sa.DateTime(timezone=True)),
        sa.Column("next_maintenance_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_equipment_customer_id", "equipment", ["customer_id"])
    op.create_index("ix_equipment_category", "equipment", ["category"])
    op.create_index("ix_equipment_serial_number", "equipment", ["serial_number"])

    op.create_table(
        "service_contracts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("customer_id", sa.Integer(), sa.ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("reference", sa.String(40), nullable=False),
        sa.Column("plan_name", sa.String(100), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("monthly_fee", sa.Numeric(12, 2), nullable=False),
        sa.Column("visit_frequency_months", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("status", enum("contract_status", ["draft", "active", "paused", "expired", "cancelled"]), nullable=False),
        sa.Column("terms", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_service_contracts_customer_id", "service_contracts", ["customer_id"])
    op.create_index("ix_service_contracts_reference", "service_contracts", ["reference"], unique=True)

    op.create_table(
        "interventions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("reference", sa.String(40), nullable=False),
        sa.Column("customer_id", sa.Integer(), sa.ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("equipment_id", sa.Integer(), sa.ForeignKey("equipment.id", ondelete="RESTRICT")),
        sa.Column("assigned_to_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("created_by_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("title", sa.String(180), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("priority", enum("intervention_priority", ["low", "normal", "high", "urgent"]), nullable=False),
        sa.Column("status", enum("intervention_status", ["requested", "scheduled", "in_progress", "completed", "cancelled"]), nullable=False),
        sa.Column("scheduled_at", sa.DateTime(timezone=True)),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column("diagnosis", sa.Text()),
        sa.Column("work_performed", sa.Text()),
        sa.Column("amount", sa.Numeric(12, 2)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_interventions_reference", "interventions", ["reference"], unique=True)
    op.create_index("ix_interventions_customer_id", "interventions", ["customer_id"])
    op.create_index("ix_interventions_equipment_id", "interventions", ["equipment_id"])
    op.create_index("ix_interventions_assigned_to_user_id", "interventions", ["assigned_to_user_id"])

    op.create_table(
        "intervention_logs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("intervention_id", sa.Integer(), sa.ForeignKey("interventions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("actor_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("from_status", enum("log_from_status", ["requested", "scheduled", "in_progress", "completed", "cancelled"])),
        sa.Column("to_status", enum("log_to_status", ["requested", "scheduled", "in_progress", "completed", "cancelled"]), nullable=False),
        sa.Column("note", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_intervention_logs_intervention_id", "intervention_logs", ["intervention_id"])


def downgrade() -> None:
    op.drop_table("intervention_logs")
    op.drop_index("ix_interventions_assigned_to_user_id", table_name="interventions")
    op.drop_index("ix_interventions_equipment_id", table_name="interventions")
    op.drop_index("ix_interventions_customer_id", table_name="interventions")
    op.drop_index("ix_interventions_reference", table_name="interventions")
    op.drop_table("interventions")
    op.drop_index("ix_service_contracts_reference", table_name="service_contracts")
    op.drop_index("ix_service_contracts_customer_id", table_name="service_contracts")
    op.drop_table("service_contracts")
    op.drop_index("ix_equipment_serial_number", table_name="equipment")
    op.drop_index("ix_equipment_category", table_name="equipment")
    op.drop_index("ix_equipment_customer_id", table_name="equipment")
    op.drop_table("equipment")
    op.drop_index("ix_customers_city", table_name="customers")
    op.drop_index("ix_customers_phone", table_name="customers")
    op.drop_index("ix_customers_company_name", table_name="customers")
    op.drop_table("customers")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
