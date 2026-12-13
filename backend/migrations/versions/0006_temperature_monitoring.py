"""temperature monitoring

Revision ID: 0006_temperature_monitoring
Revises: 0005_billing_security_audit
"""
from alembic import op
import sqlalchemy as sa

revision = "0006_temperature_monitoring"
down_revision = "0005_billing_security_audit"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("equipment") as batch:
        batch.add_column(sa.Column("temp_min_c", sa.Numeric(5, 1), nullable=True))
        batch.add_column(sa.Column("temp_max_c", sa.Numeric(5, 1), nullable=True))
        batch.add_column(sa.Column("ingest_key_hash", sa.String(64), nullable=True))
        batch.add_column(sa.Column("ingest_key_user_id", sa.Integer(), nullable=True))
        batch.create_index("ix_equipment_ingest_key_hash", ["ingest_key_hash"], unique=True)
        batch.create_foreign_key("fk_equipment_ingest_user", "users", ["ingest_key_user_id"], ["id"], ondelete="SET NULL")
    with op.batch_alter_table("interventions") as batch:
        batch.add_column(sa.Column("auto_source", sa.String(32), nullable=True))
        batch.create_index("ix_interventions_auto_source", ["auto_source"])
    op.create_table(
        "temperature_readings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("equipment_id", sa.Integer(), sa.ForeignKey("equipment.id", ondelete="CASCADE"), nullable=False),
        sa.Column("value_c", sa.Numeric(5, 1), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source", sa.String(16), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("out_of_range", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_temp_equipment_time", "temperature_readings", ["equipment_id", "recorded_at"])


def downgrade() -> None:
    op.drop_index("ix_temp_equipment_time", table_name="temperature_readings")
    op.drop_table("temperature_readings")
    with op.batch_alter_table("interventions") as batch:
        batch.drop_index("ix_interventions_auto_source")
        batch.drop_column("auto_source")
    with op.batch_alter_table("equipment") as batch:
        batch.drop_constraint("fk_equipment_ingest_user", type_="foreignkey")
        batch.drop_index("ix_equipment_ingest_key_hash")
        batch.drop_column("ingest_key_user_id")
        batch.drop_column("ingest_key_hash")
        batch.drop_column("temp_max_c")
        batch.drop_column("temp_min_c")
