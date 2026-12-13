"""Scope spare parts to branches and add stock movement ledger.

Revision ID: 0003_branch_stock_ledger
Revises: 0002_operations_hardening
"""
from alembic import op
import sqlalchemy as sa

revision = "0003_branch_stock_ledger"
down_revision = "0002_operations_hardening"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("parts") as batch:
        batch.add_column(sa.Column("branch_id", sa.Integer(), nullable=True))
        batch.create_foreign_key("fk_parts_branch_id", "branches", ["branch_id"], ["id"], ondelete="SET NULL")
    op.create_index("ix_parts_branch_id", "parts", ["branch_id"])
    op.create_table(
        "part_stock_movements",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("part_id", sa.Integer(), sa.ForeignKey("parts.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("intervention_id", sa.Integer(), sa.ForeignKey("interventions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("movement_type", sa.String(16), nullable=False),
        sa.Column("quantity", sa.Numeric(12, 3), nullable=False),
        sa.Column("note", sa.String(500), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_part_stock_movements_part_id", "part_stock_movements", ["part_id"])
    op.create_index("ix_part_stock_movements_intervention_id", "part_stock_movements", ["intervention_id"])


def downgrade() -> None:
    op.drop_index("ix_part_stock_movements_intervention_id", table_name="part_stock_movements")
    op.drop_index("ix_part_stock_movements_part_id", table_name="part_stock_movements")
    op.drop_table("part_stock_movements")
    op.drop_index("ix_parts_branch_id", table_name="parts")
    with op.batch_alter_table("parts") as batch:
        batch.drop_constraint("fk_parts_branch_id", type_="foreignkey")
        batch.drop_column("branch_id")
