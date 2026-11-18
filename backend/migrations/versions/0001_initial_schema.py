"""Create GREENVITA schema baseline.

This first revision uses SQLAlchemy metadata with checkfirst=True so it can
initialize a fresh database and safely baseline databases created by the
previous development create_all startup. Future schema changes must use
explicit Alembic operations in new revisions.
"""
from alembic import op

from app.core.database import Base
from app.models import entities  # noqa: F401

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    Base.metadata.create_all(bind=op.get_bind(), checkfirst=True)


def downgrade():
    raise RuntimeError(
        "The initial GREENVITA schema migration is intentionally non-reversible "
        "to prevent accidental deletion of enterprise records."
    )
