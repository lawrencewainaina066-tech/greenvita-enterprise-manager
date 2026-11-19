"""Create GREENVITA schema baseline.

This first revision uses SQLAlchemy metadata with checkfirst=True so it can
initialize a fresh database and safely baseline databases created by the
previous development create_all startup. Future schema changes must use
explicit Alembic operations in new revisions.

New tables introduced after this baseline must be created by their own
revision, not implicitly by this metadata snapshot.
"""
from alembic import op

from app.core.database import Base
from app.models import entities  # noqa: F401

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    baseline_tables = [
        table for table in Base.metadata.sorted_tables
        if table.name != "audit_logs"
    ]
    Base.metadata.create_all(
        bind=op.get_bind(),
        tables=baseline_tables,
        checkfirst=True,
    )


def downgrade():
    raise RuntimeError(
        "The initial GREENVITA schema migration is intentionally non-reversible "
        "to prevent accidental deletion of enterprise records."
    )
