"""Add GREENVITA sales, finance, research and organisation tables."""
from alembic import op

from app.core.database import Base
from app.models import entities  # noqa: F401

revision = "0002_enterprise_modules"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None

TABLE_NAMES = (
    "customers",
    "sales_orders",
    "finance_entries",
    "crop_trials",
    "trial_observations",
    "organization_settings",
)


def upgrade():
    tables = [Base.metadata.tables[name] for name in TABLE_NAMES]
    Base.metadata.create_all(bind=op.get_bind(), tables=tables, checkfirst=True)


def downgrade():
    # This migration is presentation-scope and reversible, but only its own
    # tables are removed. Existing operational tables are never touched.
    for name in reversed(TABLE_NAMES):
        Base.metadata.tables[name].drop(bind=op.get_bind(), checkfirst=True)
