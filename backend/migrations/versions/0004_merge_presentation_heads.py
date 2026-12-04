"""Merge the existing enterprise workflow and presentation module heads.

This preserves databases already stamped at 0003_enterprise_workflows while
also applying the presentation branch's organization settings migration.
"""
revision = "0004_merge_presentation_heads"
down_revision = ("0003_enterprise_workflows", "0002_enterprise_modules")
branch_labels = None
depends_on = None


def upgrade():
    pass


def downgrade():
    pass
