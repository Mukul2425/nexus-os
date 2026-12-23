"""Save immutable evidence and user corrections by project."""
from alembic import op
import sqlalchemy as sa

revision = "121"
down_revision = "120"


def upgrade():
    op.create_table(
        "reviews",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("project_id", sa.String(36), sa.ForeignKey("projects.id"), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("report", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_reviews_project_id", "reviews", ["project_id"])


def downgrade():
    op.drop_table("reviews")
