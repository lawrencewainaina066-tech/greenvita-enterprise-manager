"""Add research, sales, finance and reporting workflow tables."""
from alembic import op

from app.core.database import Base
from app.models import entities  # noqa: F401

revision = "0003_enterprise_workflows"
down_revision = "0002_audit_logs"
branch_labels = None
depends_on = None


def upgrade():
    names = {"crop_trials", "trial_observations", "customers", "sales_orders", "finance_entries"}
    tables = [table for table in Base.metadata.sorted_tables if table.name in names]
    Base.metadata.create_all(bind=op.get_bind(), tables=tables, checkfirst=True)


def downgrade():
    raise RuntimeError("Workflow data is retained intentionally; use a reviewed data migration.")
