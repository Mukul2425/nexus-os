"""Account-wide budgets survive a restart."""
from alembic import op
import sqlalchemy as sa

revision = "130"
down_revision = "121"


def upgrade():
    op.create_table("usage_windows",
                    sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), primary_key=True),
                    sa.Column("hour", sa.Integer(), nullable=False),
                    sa.Column("used", sa.Integer(), nullable=False))


def downgrade():
    op.drop_table("usage_windows")
