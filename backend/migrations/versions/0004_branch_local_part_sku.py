"""Allow the same part SKU in different agencies.

Revision ID: 0004_branch_local_part_sku
Revises: 0003_branch_stock_ledger
"""
from alembic import op
import sqlalchemy as sa

revision = "0004_branch_local_part_sku"
down_revision = "0003_branch_stock_ledger"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("parts") as batch:
        batch.drop_index("ix_parts_sku")
        batch.create_unique_constraint("uq_parts_branch_sku", ["branch_id", "sku"])
    op.create_index(
        "uq_parts_central_sku", "parts", ["sku"], unique=True,
        sqlite_where=sa.text("branch_id IS NULL"),
        postgresql_where=sa.text("branch_id IS NULL"),
    )


def downgrade() -> None:
    op.drop_index("uq_parts_central_sku", table_name="parts")
    with op.batch_alter_table("parts") as batch:
        batch.drop_constraint("uq_parts_branch_sku", type_="unique")
        batch.create_index("ix_parts_sku", ["sku"], unique=True)
