"""Project decisions are distinct from automatically extracted memories."""
from alembic import op
import sqlalchemy as sa

revision = "140"
down_revision = "130"


def upgrade():
    op.create_table("project_decisions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("project_id", sa.String(36), sa.ForeignKey("projects.id"), nullable=False),
        sa.Column("statement", sa.Text(), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("archived", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False))
    op.create_index("ix_project_decisions_project_id", "project_decisions", ["project_id"])


def downgrade():
    op.drop_table("project_decisions")
