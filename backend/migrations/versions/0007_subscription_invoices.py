"""subscription invoices

Revision ID: 0007_subscription_invoices
Revises: 0006_temperature_monitoring
"""
from alembic import op
import sqlalchemy as sa

revision = "0007_subscription_invoices"
down_revision = "0006_temperature_monitoring"
branch_labels = None
depends_on = None

PARTIAL = "contract_id IS NOT NULL AND period_start IS NOT NULL AND status <> 'cancelled'"


def upgrade() -> None:
    with op.batch_alter_table("invoices") as batch:
        batch.add_column(sa.Column("contract_id", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("period_start", sa.Date(), nullable=True))
        batch.add_column(sa.Column("period_end", sa.Date(), nullable=True))
        batch.create_foreign_key("fk_invoices_contract_id", "service_contracts", ["contract_id"], ["id"], ondelete="SET NULL")
    op.create_index("ix_invoices_contract_id", "invoices", ["contract_id"])
    op.create_index(
        "uq_invoice_contract_period", "invoices", ["contract_id", "period_start"], unique=True,
        sqlite_where=sa.text(PARTIAL), postgresql_where=sa.text(PARTIAL),
    )


def downgrade() -> None:
    op.drop_index("uq_invoice_contract_period", table_name="invoices")
    op.drop_index("ix_invoices_contract_id", table_name="invoices")
    with op.batch_alter_table("invoices") as batch:
        batch.drop_constraint("fk_invoices_contract_id", type_="foreignkey")
        batch.drop_column("period_end")
        batch.drop_column("period_start")
        batch.drop_column("contract_id")
