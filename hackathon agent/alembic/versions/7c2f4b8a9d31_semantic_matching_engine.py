"""semantic_matching_engine

Revision ID: 7c2f4b8a9d31
Revises: b689e5e7a5b4
Create Date: 2026-07-06 20:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from pgvector.sqlalchemy import Vector


revision: str = "7c2f4b8a9d31"
down_revision: Union[str, Sequence[str], None] = "b689e5e7a5b4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "skill_evidence",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("source_type", sa.String(length=40), nullable=False),
        sa.Column("source_ref", sa.String(), nullable=False),
        sa.Column("raw_skill", sa.String(), nullable=False),
        sa.Column("category", sa.String(), nullable=False),
        sa.Column("concept", sa.String(), nullable=False),
        sa.Column("tools", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("recency_weight", sa.Float(), nullable=False),
        sa.Column("source_weight", sa.Float(), nullable=False),
        sa.Column("contribution_weight", sa.Float(), nullable=False),
        sa.Column("weighted_score", sa.Float(), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("extra_metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "source_type", "source_ref", "raw_skill", name="uq_skill_evidence_source"),
    )
    op.create_index(op.f("ix_skill_evidence_id"), "skill_evidence", ["id"], unique=False)
    op.create_index(op.f("ix_skill_evidence_user_id"), "skill_evidence", ["user_id"], unique=False)
    op.create_index(op.f("ix_skill_evidence_category"), "skill_evidence", ["category"], unique=False)
    op.create_index(op.f("ix_skill_evidence_concept"), "skill_evidence", ["concept"], unique=False)
    op.create_index(op.f("ix_skill_evidence_observed_at"), "skill_evidence", ["observed_at"], unique=False)

    op.create_table(
        "skill_vectors",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("vector_type", sa.String(length=20), nullable=False),
        sa.Column("skill_cluster_label", sa.String(), nullable=False),
        sa.Column("category", sa.String(), nullable=True),
        sa.Column("concept", sa.String(), nullable=True),
        sa.Column("vector", Vector(384), nullable=True),
        sa.Column("vector_text", sa.Text(), nullable=False),
        sa.Column("weighted_score", sa.Float(), nullable=False),
        sa.Column("last_observed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("extra_metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "vector_type", "skill_cluster_label", name="uq_user_skill_vector_cluster"),
    )
    op.create_index(op.f("ix_skill_vectors_id"), "skill_vectors", ["id"], unique=False)
    op.create_index(op.f("ix_skill_vectors_user_id"), "skill_vectors", ["user_id"], unique=False)
    op.create_index(op.f("ix_skill_vectors_vector_type"), "skill_vectors", ["vector_type"], unique=False)
    op.create_index(op.f("ix_skill_vectors_category"), "skill_vectors", ["category"], unique=False)
    op.create_index(op.f("ix_skill_vectors_concept"), "skill_vectors", ["concept"], unique=False)

    op.create_table(
        "role_archetypes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("key", sa.String(length=80), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("required_concepts", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("optional_concepts", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("tools", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("minimum_fit_score", sa.Float(), nullable=False),
        sa.Column("vector", Vector(384), nullable=True),
        sa.Column("vector_text", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("key"),
    )
    op.create_index(op.f("ix_role_archetypes_id"), "role_archetypes", ["id"], unique=False)
    op.create_index(op.f("ix_role_archetypes_key"), "role_archetypes", ["key"], unique=True)

    op.create_table(
        "team_role_slots",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("team_id", sa.Integer(), nullable=False),
        sa.Column("role_archetype_id", sa.Integer(), nullable=False),
        sa.Column("hackathon_key", sa.String(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("filled_by_user_id", sa.Integer(), nullable=True),
        sa.Column("missing_role_vector", Vector(384), nullable=True),
        sa.Column("fit_summary", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["filled_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["role_archetype_id"], ["role_archetypes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["team_id"], ["teams.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("team_id", "role_archetype_id", "hackathon_key", name="uq_team_role_slot"),
    )
    op.create_index(op.f("ix_team_role_slots_id"), "team_role_slots", ["id"], unique=False)
    op.create_index(op.f("ix_team_role_slots_team_id"), "team_role_slots", ["team_id"], unique=False)

    op.create_table(
        "looking_for_team_statuses",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("hackathon_key", sa.String(), nullable=False),
        sa.Column("looking_for_team", sa.Boolean(), nullable=False),
        sa.Column("preferred_roles", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("availability_hours", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "hackathon_key", name="uq_user_hackathon_lft"),
    )
    op.create_index(op.f("ix_looking_for_team_statuses_id"), "looking_for_team_statuses", ["id"], unique=False)
    op.create_index(op.f("ix_looking_for_team_statuses_user_id"), "looking_for_team_statuses", ["user_id"], unique=False)
    op.create_index(op.f("ix_looking_for_team_statuses_hackathon_key"), "looking_for_team_statuses", ["hackathon_key"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_looking_for_team_statuses_hackathon_key"), table_name="looking_for_team_statuses")
    op.drop_index(op.f("ix_looking_for_team_statuses_user_id"), table_name="looking_for_team_statuses")
    op.drop_index(op.f("ix_looking_for_team_statuses_id"), table_name="looking_for_team_statuses")
    op.drop_table("looking_for_team_statuses")
    op.drop_index(op.f("ix_team_role_slots_team_id"), table_name="team_role_slots")
    op.drop_index(op.f("ix_team_role_slots_id"), table_name="team_role_slots")
    op.drop_table("team_role_slots")
    op.drop_index(op.f("ix_role_archetypes_key"), table_name="role_archetypes")
    op.drop_index(op.f("ix_role_archetypes_id"), table_name="role_archetypes")
    op.drop_table("role_archetypes")
    op.drop_index(op.f("ix_skill_vectors_concept"), table_name="skill_vectors")
    op.drop_index(op.f("ix_skill_vectors_category"), table_name="skill_vectors")
    op.drop_index(op.f("ix_skill_vectors_vector_type"), table_name="skill_vectors")
    op.drop_index(op.f("ix_skill_vectors_user_id"), table_name="skill_vectors")
    op.drop_index(op.f("ix_skill_vectors_id"), table_name="skill_vectors")
    op.drop_table("skill_vectors")
    op.drop_index(op.f("ix_skill_evidence_observed_at"), table_name="skill_evidence")
    op.drop_index(op.f("ix_skill_evidence_concept"), table_name="skill_evidence")
    op.drop_index(op.f("ix_skill_evidence_category"), table_name="skill_evidence")
    op.drop_index(op.f("ix_skill_evidence_user_id"), table_name="skill_evidence")
    op.drop_index(op.f("ix_skill_evidence_id"), table_name="skill_evidence")
    op.drop_table("skill_evidence")
