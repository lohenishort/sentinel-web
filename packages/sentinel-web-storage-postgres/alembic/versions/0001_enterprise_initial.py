"""Create tenant-scoped enterprise state tables.

Revision ID: 0001_enterprise_initial
Revises:
"""

from alembic import op

from sentinel_web_storage_postgres.tables import metadata

revision = "0001_enterprise_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create the initial enterprise schema."""
    metadata.create_all(op.get_bind())


def downgrade() -> None:
    """Drop the initial enterprise schema."""
    metadata.drop_all(op.get_bind())
