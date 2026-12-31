"""Keep optional pilot observations outside provider-visible report data."""
from alembic import op
import sqlalchemy as sa

revision = "160"
down_revision = "150"


def upgrade():
    op.add_column("reviews", sa.Column("pilot", sa.JSON(none_as_null=True), nullable=True))


def downgrade():
    op.drop_column("reviews", "pilot")
