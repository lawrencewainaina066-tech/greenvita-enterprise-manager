"""Add organisation, membership, subscription and payment foundation tables.

This revision is additive. It deliberately does not assign existing operational
records to a tenant or enable tenant-facing routes. That requires a separate,
reviewed data migration and complete query scoping.
"""
from alembic import op

from app.core.database import Base
from app.models import entities  # noqa: F401

revision = "0002_saas_account_foundation"
down_revision = "0003_enterprise_workflows"
branch_labels = None
depends_on = None

NEW_TABLES = (
    "organisations",
    "organisation_memberships",
    "organisation_subscriptions",
    "payment_transactions",
)


def upgrade():
    tables = [Base.metadata.tables[name] for name in NEW_TABLES]
    Base.metadata.create_all(bind=op.get_bind(), tables=tables, checkfirst=True)


def downgrade():
    # Only remove these newly introduced empty foundation tables. Operational
    # tables and the legacy schema are intentionally untouched.
    for table_name in reversed(NEW_TABLES):
        op.drop_table(table_name)
