"""Keep the source references used for each answer."""
from alembic import op
import sqlalchemy as sa

revision = "120"
down_revision = "110"


def upgrade():
    op.add_column("messages", sa.Column("sources", sa.JSON(), nullable=True))


def downgrade():
    op.drop_column("messages", "sources")
