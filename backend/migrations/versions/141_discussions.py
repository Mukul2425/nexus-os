"""Keep report discussions separate from general project conversations."""
from alembic import op
import sqlalchemy as sa

revision = "141"
down_revision = "140"


def upgrade():
    op.create_table("review_turns",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("review_id", sa.String(36), sa.ForeignKey("reviews.id", ondelete="CASCADE"), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("answer", sa.Text(), nullable=False),
        sa.Column("lines", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False))
    op.create_index("ix_review_turns_review_id", "review_turns", ["review_id"])


def downgrade():
    op.drop_table("review_turns")
