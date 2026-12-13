"""Add branch structure, revocable sessions, contract coverage and parts inventory.

Revision ID: 0002_operations_hardening
Revises: 0001_initial_schema
"""
from alembic import op
import sqlalchemy as sa

revision = "0002_operations_hardening"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "branches",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(140), nullable=False),
        sa.Column("code", sa.String(24), nullable=False),
        sa.Column("city", sa.String(100), nullable=False),
        sa.Column("address", sa.String(255)),
        sa.Column("phone", sa.String(40)),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_branches_code", "branches", ["code"], unique=True)

    with op.batch_alter_table("users") as batch:
        batch.add_column(sa.Column("branch_id", sa.Integer(), nullable=True))
        batch.create_foreign_key("fk_users_branch_id", "branches", ["branch_id"], ["id"], ondelete="SET NULL")
    op.create_index("ix_users_branch_id", "users", ["branch_id"])
    with op.batch_alter_table("customers") as batch:
        batch.add_column(sa.Column("branch_id", sa.Integer(), nullable=True))
        batch.create_foreign_key("fk_customers_branch_id", "branches", ["branch_id"], ["id"], ondelete="RESTRICT")
    op.create_index("ix_customers_branch_id", "customers", ["branch_id"])

    op.create_table(
        "auth_sessions",
        sa.Column("jti", sa.String(64), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
        sa.Column("created_ip", sa.String(64)),
        sa.Column("user_agent", sa.String(512)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_auth_sessions_user_id", "auth_sessions", ["user_id"])
    op.create_index("ix_auth_sessions_expires_at", "auth_sessions", ["expires_at"])

    op.create_table(
        "contract_equipment",
        sa.Column("contract_id", sa.Integer(), sa.ForeignKey("service_contracts.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("equipment_id", sa.Integer(), sa.ForeignKey("equipment.id", ondelete="CASCADE"), primary_key=True),
    )

    with op.batch_alter_table("interventions") as batch:
        batch.add_column(sa.Column("contract_id", sa.Integer(), nullable=True))
        batch.create_foreign_key("fk_interventions_contract_id", "service_contracts", ["contract_id"], ["id"], ondelete="SET NULL")
        batch.add_column(sa.Column("maintenance_due_date", sa.Date(), nullable=True))
        batch.create_unique_constraint("uq_contract_equipment_due", ["contract_id", "equipment_id", "maintenance_due_date"])
    op.create_index("ix_interventions_contract_id", "interventions", ["contract_id"])
    op.create_index("ix_interventions_maintenance_due_date", "interventions", ["maintenance_due_date"])

    op.create_table(
        "parts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("sku", sa.String(64), nullable=False),
        sa.Column("name", sa.String(180), nullable=False),
        sa.Column("category", sa.String(100), nullable=False),
        sa.Column("unit", sa.String(24), nullable=False, server_default="unité"),
        sa.Column("unit_price", sa.Numeric(12, 2), nullable=False, server_default="0"),
        sa.Column("stock_quantity", sa.Numeric(12, 3), nullable=False, server_default="0"),
        sa.Column("reorder_level", sa.Numeric(12, 3), nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_parts_sku", "parts", ["sku"], unique=True)
    op.create_index("ix_parts_name", "parts", ["name"])

    op.create_table(
        "intervention_parts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("intervention_id", sa.Integer(), sa.ForeignKey("interventions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("part_id", sa.Integer(), sa.ForeignKey("parts.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("quantity", sa.Numeric(12, 3), nullable=False),
        sa.Column("unit_price", sa.Numeric(12, 2), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("intervention_id", "part_id", name="uq_intervention_part"),
    )
    op.create_index("ix_intervention_parts_intervention_id", "intervention_parts", ["intervention_id"])
    op.create_index("ix_intervention_parts_part_id", "intervention_parts", ["part_id"])

    op.create_table(
        "intervention_attachments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("intervention_id", sa.Integer(), sa.ForeignKey("interventions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("uploaded_by_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("storage_key", sa.String(80), nullable=False),
        sa.Column("original_filename", sa.String(255), nullable=False),
        sa.Column("content_type", sa.String(100), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("storage_key", name="uq_intervention_attachments_storage_key"),
    )
    op.create_index("ix_intervention_attachments_intervention_id", "intervention_attachments", ["intervention_id"])


def downgrade() -> None:
    op.drop_table("intervention_attachments")
    op.drop_table("intervention_parts")
    op.drop_table("parts")
    op.drop_index("ix_interventions_maintenance_due_date", table_name="interventions")
    op.drop_index("ix_interventions_contract_id", table_name="interventions")
    with op.batch_alter_table("interventions") as batch:
        batch.drop_constraint("uq_contract_equipment_due", type_="unique")
        batch.drop_column("maintenance_due_date")
        batch.drop_constraint("fk_interventions_contract_id", type_="foreignkey")
        batch.drop_column("contract_id")
    op.drop_table("contract_equipment")
    op.drop_table("auth_sessions")
    op.drop_index("ix_customers_branch_id", table_name="customers")
    with op.batch_alter_table("customers") as batch:
        batch.drop_constraint("fk_customers_branch_id", type_="foreignkey")
        batch.drop_column("branch_id")
    op.drop_index("ix_users_branch_id", table_name="users")
    with op.batch_alter_table("users") as batch:
        batch.drop_constraint("fk_users_branch_id", type_="foreignkey")
        batch.drop_column("branch_id")
    op.drop_index("ix_branches_code", table_name="branches")
    op.drop_table("branches")
