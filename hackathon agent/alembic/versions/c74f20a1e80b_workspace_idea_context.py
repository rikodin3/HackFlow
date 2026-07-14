"""Bind feasibility, assistant sessions, and locking state to workspace ideas."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "c74f20a1e80b"
down_revision = "7c2f4b8a9d31"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("project_ideas", sa.Column("metadata_json", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")))
    op.add_column("project_ideas", sa.Column("feasibility", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")))
    op.add_column("project_ideas", sa.Column("is_locked", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("project_blueprints", sa.Column("idea_id", sa.Integer(), nullable=True))
    op.drop_constraint("uq_blueprint_project_version", "project_blueprints", type_="unique")
    op.create_unique_constraint("uq_blueprint_project_idea_version", "project_blueprints", ["project_id", "idea_id", "version"])
    op.create_foreign_key("fk_project_blueprints_idea", "project_blueprints", "project_ideas", ["idea_id"], ["id"], ondelete="CASCADE")
    op.create_index("ix_project_blueprints_idea_id", "project_blueprints", ["idea_id"])
    op.add_column("chat_sessions", sa.Column("idea_id", sa.Integer(), nullable=True))
    op.create_foreign_key("fk_chat_sessions_idea", "chat_sessions", "project_ideas", ["idea_id"], ["id"], ondelete="CASCADE")
    op.create_index("ix_chat_sessions_idea_id", "chat_sessions", ["idea_id"])


def downgrade() -> None:
    op.drop_index("ix_chat_sessions_idea_id", table_name="chat_sessions")
    op.drop_constraint("fk_chat_sessions_idea", "chat_sessions", type_="foreignkey")
    op.drop_column("chat_sessions", "idea_id")
    op.drop_index("ix_project_blueprints_idea_id", table_name="project_blueprints")
    op.drop_constraint("fk_project_blueprints_idea", "project_blueprints", type_="foreignkey")
    op.drop_constraint("uq_blueprint_project_idea_version", "project_blueprints", type_="unique")
    op.create_unique_constraint("uq_blueprint_project_version", "project_blueprints", ["project_id", "version"])
    op.drop_column("project_blueprints", "idea_id")
    op.drop_column("project_ideas", "is_locked")
    op.drop_column("project_ideas", "feasibility")
    op.drop_column("project_ideas", "metadata_json")
