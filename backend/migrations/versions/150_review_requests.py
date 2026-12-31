"""Persist optional client request identity alongside the completed report."""
from alembic import op
import sqlalchemy as sa

revision = "150"
down_revision = "141"


def upgrade():
    op.add_column("reviews", sa.Column("request_key", sa.String(36)))
    op.add_column("reviews", sa.Column("request_hash", sa.String(64)))
    op.create_index("uq_review_request", "reviews", ["project_id", "request_key"], unique=True)


def downgrade():
    op.drop_index("uq_review_request", table_name="reviews")
    op.drop_column("reviews", "request_hash")
    op.drop_column("reviews", "request_key")
