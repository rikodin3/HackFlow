"""SQLAlchemy database models for user accounts, profiles, security, and activity logging."""

from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship
from pgvector.sqlalchemy import Vector

from src.web.database import Base


def utc_now():
    return datetime.now(timezone.utc)


class User(Base):
    """Core identity record for users."""

    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    role = Column(String, nullable=False, default="USER")  # E.g., 'USER', 'ADMIN'
    is_active = Column(Boolean, nullable=False, default=True)
    is_deleted = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )
    last_login_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    profile = relationship("UserProfile", back_populates="user", uselist=False, cascade="all, delete-orphan")
    credentials = relationship("UserCredentials", back_populates="user", uselist=False, cascade="all, delete-orphan")
    oauth_accounts = relationship("OAuthAccount", back_populates="user", cascade="all, delete-orphan")
    refresh_tokens = relationship("RefreshToken", back_populates="user", cascade="all, delete-orphan")
    files = relationship("UploadedFile", back_populates="owner", cascade="all, delete-orphan")
    recommendations = relationship("Recommendation", back_populates="user", cascade="all, delete-orphan")
    vector_record = relationship("UserVector", back_populates="user", uselist=False, cascade="all, delete-orphan")
    skill_evidence = relationship("SkillEvidenceRecord", back_populates="user", cascade="all, delete-orphan")
    skill_vectors = relationship("SkillVectorRecord", back_populates="user", cascade="all, delete-orphan")
    looking_for_team_statuses = relationship("LookingForTeamStatus", back_populates="user", cascade="all, delete-orphan")
    owned_teams = relationship("Team", back_populates="owner", cascade="all, delete-orphan")
    memberships = relationship("TeamMembership", back_populates="user", cascade="all, delete-orphan", foreign_keys="[TeamMembership.user_id]")
    github_token = relationship("GitHubUserToken", back_populates="user", uselist=False, cascade="all, delete-orphan")


class UserProfile(Base):
    """Personal details, bio, and portfolio connections."""

    __tablename__ = "user_profiles"

    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    full_name = Column(String, nullable=False, default="")
    display_name = Column(String, nullable=False, default="")
    bio = Column(Text, nullable=True)
    avatar_file_id = Column(Integer, ForeignKey("files.id", ondelete="SET NULL"), nullable=True)
    links = Column(JSONB, nullable=False, default=dict)  # {"github": "...", "linkedin": "..."}
    skills = Column(JSONB, nullable=False, default=list)  # ["Python", "FastAPI"]
    domains = Column(JSONB, nullable=False, default=list)  # ["Healthcare", "Finance"]
    location = Column(String, nullable=True)
    timezone = Column(String, nullable=True)
    onboarding_complete = Column(Boolean, nullable=False, default=False)

    # Relationships
    user = relationship("User", back_populates="profile")
    avatar = relationship("UploadedFile", foreign_keys=[avatar_file_id])


class UserCredentials(Base):
    """Security credentials, tokens, and 2FA secrets."""

    __tablename__ = "user_credentials"

    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    password_hash = Column(Text, nullable=True)  # Nullable for pure OAuth users
    password_changed_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    is_email_verified = Column(Boolean, nullable=False, default=False)
    email_verification_token_hash = Column(Text, nullable=True)
    email_verification_expires_at = Column(DateTime(timezone=True), nullable=True)
    password_reset_token_hash = Column(Text, nullable=True)
    password_reset_expires_at = Column(DateTime(timezone=True), nullable=True)
    two_factor_enabled = Column(Boolean, nullable=False, default=False)
    two_factor_secret_encrypted = Column(Text, nullable=True)
    recovery_codes_hash = Column(JSONB, nullable=True)  # List of hashed recovery codes

    # Relationships
    user = relationship("User", back_populates="credentials")


class OAuthAccount(Base):
    """External social login references (Google, GitHub)."""

    __tablename__ = "oauth_accounts"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    provider = Column(String, nullable=False)  # E.g., 'google', 'github'
    provider_user_id = Column(String, nullable=False)
    provider_email = Column(String, nullable=True)
    access_token_encrypted = Column(Text, nullable=True)
    refresh_token_encrypted = Column(Text, nullable=True)
    scopes = Column(JSONB, nullable=False, default=list)
    linked_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    last_used_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    __table_args__ = (
        UniqueConstraint("provider", "provider_user_id", name="uq_oauth_provider_user"),
    )

    # Relationships
    user = relationship("User", back_populates="oauth_accounts")


class RefreshToken(Base):
    """Hashed sessions tokens to control revocation and rotations."""

    __tablename__ = "refresh_tokens"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    token_hash = Column(String, unique=True, index=True, nullable=False)
    device_name = Column(String, nullable=True)
    device_fingerprint = Column(String, nullable=True)
    issued_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    revoked_at = Column(DateTime(timezone=True), nullable=True)
    replaced_by_token_id = Column(Integer, ForeignKey("refresh_tokens.id", ondelete="SET NULL"), nullable=True)

    # Relationships
    user = relationship("User", back_populates="refresh_tokens")


class AuditLog(Base):
    """Immutable log of privileged and security actions."""

    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    actor_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    action = Column(String, nullable=False)  # E.g. 'login', 'failed_login', 'change_role', 'delete_account'
    target_type = Column(String, nullable=False)  # E.g. 'user', 'team'
    target_id = Column(String, nullable=True)
    ip_address = Column(String, nullable=True)
    user_agent = Column(String, nullable=True)
    details = Column(JSONB, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)


class Team(Base):
    """Team grouping for collaborating on hackathons."""

    __tablename__ = "teams"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)
    owner_user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    
    # NEW FIELDS
    visibility = Column(String(10), nullable=False, default="private")  # 'private' | 'public'
    looking_for_members = Column(Boolean, nullable=False, default=False)
    required_skills = Column(JSONB, nullable=False, default=list)  # ["React", "Python", ...]
    max_members = Column(Integer, nullable=False, default=6)
    avatar_url = Column(String, nullable=True)  # Team avatar/logo
    
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    # Relationships
    owner = relationship("User", back_populates="owned_teams")
    memberships = relationship("TeamMembership", back_populates="team", cascade="all, delete-orphan")
    invite_links = relationship("TeamInviteLink", back_populates="team", cascade="all, delete-orphan")
    projects = relationship("Project", back_populates="team", cascade="all, delete-orphan")


class TeamMembership(Base):
    """Many-to-many junction table for teams and users with RBAC."""

    __tablename__ = "team_memberships"

    team_id = Column(Integer, ForeignKey("teams.id", ondelete="CASCADE"), primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    
    # CHANGED: 'leader'/'member' -> 'owner'/'contributor'/'viewer'
    membership_role = Column(String(20), nullable=False, default="contributor")
    
    # NEW FIELDS
    status = Column(String(20), nullable=False, default="active")  # 'active' | 'pending' | 'rejected'
    invited_by_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    
    joined_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    # Relationships
    team = relationship("Team", back_populates="memberships")
    user = relationship("User", back_populates="memberships", foreign_keys=[user_id])


class TeamInviteLink(Base):
    """Shareable invite links for team joining."""

    __tablename__ = "team_invite_links"

    id = Column(Integer, primary_key=True, index=True)
    team_id = Column(Integer, ForeignKey("teams.id", ondelete="CASCADE"), nullable=False)
    code = Column(String(24), unique=True, index=True, nullable=False)  # secrets.token_urlsafe(18)
    created_by_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    
    max_uses = Column(Integer, nullable=True)  # NULL = unlimited
    use_count = Column(Integer, nullable=False, default=0)
    default_role = Column(String(20), nullable=False, default="contributor")
    
    expires_at = Column(DateTime(timezone=True), nullable=True)  # NULL = never
    revoked_at = Column(DateTime(timezone=True), nullable=True)  # Non-null = revoked
    
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    # Relationships
    team = relationship("Team", back_populates="invite_links")


class Project(Base):
    """Central workspace for a team's hackathon submission."""

    __tablename__ = "projects"

    id = Column(Integer, primary_key=True, index=True)
    team_id = Column(Integer, ForeignKey("teams.id", ondelete="CASCADE"), nullable=False)
    hackathon_url = Column(String, nullable=True)  # URL of the hackathon (from scraper)
    hackathon_name = Column(String, nullable=True)  # Denormalized for display
    
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)  # Markdown
    
    status = Column(String(20), nullable=False, default="IDEATING")
    # Valid states: IDEATING, PLANNING, BUILDING, SUBMITTED, ARCHIVED
    
    submission_deadline = Column(DateTime(timezone=True), nullable=True)
    
    created_by_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    # Relationships
    team = relationship("Team", back_populates="projects")
    ideas = relationship("ProjectIdea", back_populates="project", cascade="all, delete-orphan")
    tasks = relationship("ProjectTask", back_populates="project", cascade="all, delete-orphan")
    notes = relationship("ProjectNote", back_populates="project", cascade="all, delete-orphan")
    activities = relationship("ProjectActivity", back_populates="project", cascade="all, delete-orphan")
    github_link = relationship("GitHubRepoLink", back_populates="project", uselist=False, cascade="all, delete-orphan")


class ProjectIdea(Base):
    """Ideas board entry for team brainstorming."""

    __tablename__ = "project_ideas"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)  # Markdown
    target_users = Column(JSONB, nullable=False, default=list)  # ["Students", "Developers"]
    mvp_features = Column(JSONB, nullable=False, default=list)  # ["Auth", "Dashboard"]
    
    source = Column(String(20), nullable=False, default="manual")  # 'ai_generated' | 'manual'
    status = Column(String(20), nullable=False, default="proposed")  # 'proposed' | 'accepted' | 'rejected'
    votes = Column(JSONB, nullable=False, default=dict)  # { "user_id_1": true, "user_id_2": false }
    # A feasibility snapshot is created as soon as an idea is proposed. Keeping it
    # with the idea prevents one idea's analysis leaking into another's assistant.
    metadata_json = Column(JSONB, nullable=False, default=dict)
    feasibility = Column(JSONB, nullable=False, default=dict)
    is_locked = Column(Boolean, nullable=False, default=False)
    
    created_by_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    # Relationships
    project = relationship("Project", back_populates="ideas")


class ProjectTask(Base):
    """Task board entry, derived from Planner output or manually created."""

    __tablename__ = "project_tasks"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    
    planner_task_id = Column(String, nullable=True)  # Original ID from PlannerOutput.tasks[].id
    title = Column(String(300), nullable=False)
    description = Column(Text, nullable=True)
    
    status = Column(String(20), nullable=False, default="TODO")
    # Valid states: TODO, IN_PROGRESS, IN_REVIEW, DONE
    
    assigned_to_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    estimated_hours = Column(Float, nullable=True)
    is_mvp = Column(Boolean, nullable=False, default=True)
    phase = Column(String(50), nullable=True)  # From PlannerOutput
    
    sort_order = Column(Integer, nullable=False, default=0)  # For ordering within a status column
    
    depends_on = Column(JSONB, nullable=False, default=list)  # [task_id, task_id, ...]
    
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    # Relationships
    project = relationship("Project", back_populates="tasks")
    assignee = relationship("User", foreign_keys=[assigned_to_user_id])


class ProjectNote(Base):
    """Versioned team notes document."""

    __tablename__ = "project_notes"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    
    version = Column(Integer, nullable=False, default=1)
    content = Column(Text, nullable=False, default="")  # Markdown
    
    edited_by_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    __table_args__ = (
        UniqueConstraint("project_id", "version", name="uq_project_note_version"),
    )

    # Relationships
    project = relationship("Project", back_populates="notes")


class ProjectActivity(Base):
    """Chronological activity feed for the workspace."""

    __tablename__ = "project_activities"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    
    activity_type = Column(String(30), nullable=False)
    # Types: 'task_moved', 'task_created', 'task_assigned', 'idea_created',
    #        'idea_voted', 'idea_accepted', 'project_status_changed', 'notes_updated',
    #        'member_joined', 'member_removed', 'github_push', 'github_pr', 'github_issue'
    
    actor_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    actor_display_name = Column(String, nullable=True)  # Denormalized for GitHub actors (username)
    
    summary = Column(String(500), nullable=False)  # Human-readable: "Priya moved 'Build login page' to IN_PROGRESS"
    extra_metadata = Column(JSONB, nullable=True)  # Type-specific structured data
    
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)

    # Relationships
    project = relationship("Project", back_populates="activities")


class GitHubRepoLink(Base):
    """GitHub repository connection for a project workspace."""

    __tablename__ = "github_repo_links"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, unique=True)
    
    github_repo_id = Column(Integer, nullable=False, index=True)  # GitHub's numeric repo ID
    repo_full_name = Column(String, nullable=False)  # "owner/repo-name"
    repo_url = Column(String, nullable=False)  # "https://github.com/owner/repo-name"
    default_branch = Column(String, nullable=False, default="main")
    
    # Sync state machine
    sync_status = Column(String(20), nullable=False, default="ACTIVE_SYNC")
    # Valid states: UNLINKED, REPO_CREATING, ACTIVE_SYNC, SYNC_ERROR, REPO_DELETED, ARCHIVED
    
    # Webhook management
    webhook_id = Column(Integer, nullable=True)  # GitHub's hook ID
    webhook_secret = Column(Text, nullable=False)  # HMAC secret (encrypted via Fernet)
    
    # Cached state (denormalized for fast reads)
    cached_commits = Column(JSONB, nullable=False, default=list)  # Last 20 commits summary
    cached_prs = Column(JSONB, nullable=False, default=list)  # Open PRs summary
    cached_issues = Column(JSONB, nullable=False, default=list)  # Open issues summary
    
    # Who connected this
    connected_by_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    last_synced_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    project = relationship("Project", back_populates="github_link")


class GitHubUserToken(Base):
    """Elevated GitHub OAuth tokens for repo operations (separate from login tokens)."""

    __tablename__ = "github_user_tokens"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True)
    
    access_token_encrypted = Column(Text, nullable=False)  # Fernet encrypted
    github_username = Column(String, nullable=False)
    github_user_id = Column(Integer, nullable=False)
    scopes = Column(JSONB, nullable=False, default=list)  # ["repo", "admin:repo_hook"]
    
    granted_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    last_used_at = Column(DateTime(timezone=True), nullable=True)
    revoked_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    user = relationship("User")


class UploadedFile(Base):
    """Reference metadata for user avatars or project file uploads."""

    __tablename__ = "files"

    id = Column(Integer, primary_key=True, index=True)
    owner_user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    filename = Column(String, nullable=False)
    storage_path = Column(String, nullable=False)
    mime_type = Column(String, nullable=False)
    size_bytes = Column(Integer, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    # Relationships
    owner = relationship("User", back_populates="files")


class Recommendation(Base):
    """Persistence model for recommendation history."""

    __tablename__ = "recommendations"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    input_json = Column(JSONB, nullable=False)
    result_json = Column(JSONB, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    model_version = Column(String, nullable=True)

    # Relationships
    user = relationship("User", back_populates="recommendations")


class UserVector(Base):
    """Semantic embedding index for user skills/domains (pgvector)."""

    __tablename__ = "user_vectors"

    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    vector = Column(Vector(384), nullable=True)  # 384 dimensions for SentenceTransformer all-MiniLM-L6-v2
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    # Relationships
    user = relationship("User", back_populates="vector_record")


class SkillEvidenceRecord(Base):
    """Evidence-backed, recency-weighted skill observations for semantic matching."""

    __tablename__ = "skill_evidence"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    source_type = Column(String(40), nullable=False)
    source_ref = Column(String, nullable=False, default="")
    raw_skill = Column(String, nullable=False)
    category = Column(String, nullable=False, index=True)
    concept = Column(String, nullable=False, index=True)
    tools = Column(JSONB, nullable=False, default=list)
    confidence = Column(Float, nullable=False, default=0.0)
    recency_weight = Column(Float, nullable=False, default=1.0)
    source_weight = Column(Float, nullable=False, default=1.0)
    contribution_weight = Column(Float, nullable=False, default=1.0)
    weighted_score = Column(Float, nullable=False, default=0.0)
    observed_at = Column(DateTime(timezone=True), nullable=True, index=True)
    extra_metadata = Column(JSONB, nullable=False, default=dict)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)

    user = relationship("User", back_populates="skill_evidence")

    __table_args__ = (
        UniqueConstraint("user_id", "source_type", "source_ref", "raw_skill", name="uq_skill_evidence_source"),
    )


class SkillVectorRecord(Base):
    """Hierarchical vector index: one global profile vector plus granular sub-vectors."""

    __tablename__ = "skill_vectors"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    vector_type = Column(String(20), nullable=False, index=True)  # GLOBAL | SUB_VECTOR
    skill_cluster_label = Column(String, nullable=False, default="")
    category = Column(String, nullable=True, index=True)
    concept = Column(String, nullable=True, index=True)
    vector = Column(Vector(384), nullable=True)
    vector_text = Column(Text, nullable=False, default="")
    weighted_score = Column(Float, nullable=False, default=0.0)
    last_observed_at = Column(DateTime(timezone=True), nullable=True)
    extra_metadata = Column(JSONB, nullable=False, default=dict)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)

    user = relationship("User", back_populates="skill_vectors")

    __table_args__ = (
        UniqueConstraint("user_id", "vector_type", "skill_cluster_label", name="uq_user_skill_vector_cluster"),
    )


class RoleArchetypeRecord(Base):
    """Reusable role templates used for team gap analysis and free-agent ranking."""

    __tablename__ = "role_archetypes"

    id = Column(Integer, primary_key=True, index=True)
    key = Column(String(80), nullable=False, unique=True, index=True)
    name = Column(String(120), nullable=False)
    required_concepts = Column(JSONB, nullable=False, default=list)
    optional_concepts = Column(JSONB, nullable=False, default=list)
    tools = Column(JSONB, nullable=False, default=list)
    minimum_fit_score = Column(Float, nullable=False, default=0.72)
    vector = Column(Vector(384), nullable=True)
    vector_text = Column(Text, nullable=False, default="")
    created_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)


class TeamRoleSlot(Base):
    """Filled or unfilled role slot for a team in a specific hackathon context."""

    __tablename__ = "team_role_slots"

    id = Column(Integer, primary_key=True, index=True)
    team_id = Column(Integer, ForeignKey("teams.id", ondelete="CASCADE"), nullable=False, index=True)
    role_archetype_id = Column(Integer, ForeignKey("role_archetypes.id", ondelete="CASCADE"), nullable=False)
    hackathon_key = Column(String, nullable=False, default="")
    status = Column(String(20), nullable=False, default="UNFILLED")
    filled_by_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    missing_role_vector = Column(Vector(384), nullable=True)
    fit_summary = Column(JSONB, nullable=False, default=dict)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)

    role_archetype = relationship("RoleArchetypeRecord")
    team = relationship("Team")
    filled_by = relationship("User")

    __table_args__ = (
        UniqueConstraint("team_id", "role_archetype_id", "hackathon_key", name="uq_team_role_slot"),
    )


class LookingForTeamStatus(Base):
    """Per-hackathon free-agent availability toggle."""

    __tablename__ = "looking_for_team_statuses"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    hackathon_key = Column(String, nullable=False, index=True)
    looking_for_team = Column(Boolean, nullable=False, default=True)
    preferred_roles = Column(JSONB, nullable=False, default=list)
    availability_hours = Column(Integer, nullable=False, default=12)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)

    user = relationship("User", back_populates="looking_for_team_statuses")

    __table_args__ = (
        UniqueConstraint("user_id", "hackathon_key", name="uq_user_hackathon_lft"),
    )


# =============================================================================
# HackFlow v2 — New Models
# =============================================================================


class HackathonContextRecord(Base):
    """Structured data extracted from a hackathon's rules page (Module A output)."""

    __tablename__ = "hackathon_contexts"

    id = Column(Integer, primary_key=True, index=True)
    hackathon_url = Column(String, nullable=False, unique=True, index=True)
    hackathon_name = Column(String, nullable=False, default="Unknown")
    organizer = Column(String, nullable=True, default="Unknown")

    # Structured JSON fields matching HackathonContext schema
    eligibility = Column(JSONB, nullable=False, default=dict)
    deadlines = Column(JSONB, nullable=False, default=dict)
    submission_deliverables = Column(JSONB, nullable=False, default=dict)
    technology_constraints = Column(JSONB, nullable=False, default=dict)
    judging_criteria = Column(JSONB, nullable=False, default=list)
    prizes = Column(JSONB, nullable=False, default=list)

    time_limit_hours = Column(Float, nullable=True)
    rules_summary = Column(Text, nullable=True, default="")
    extraction_confidence = Column(Float, nullable=False, default=0.0)
    warnings = Column(JSONB, nullable=False, default=list)
    raw_scraped_text = Column(Text, nullable=True, default="")
    source_urls = Column(JSONB, nullable=False, default=list)

    scraped_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)


class ProjectBlueprintRecord(Base):
    """Feasibility analysis and task dependency graph (Modules B+C output)."""

    __tablename__ = "project_blueprints"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    idea_id = Column(Integer, ForeignKey("project_ideas.id", ondelete="CASCADE"), nullable=True, index=True)

    feasibility_score = Column(Float, nullable=False, default=0.0)
    feasibility_verdict = Column(String, nullable=False, default="RISKY")
    verdict_explanation = Column(Text, nullable=True, default="")

    time_analysis = Column(JSONB, nullable=False, default=dict)
    rule_violations = Column(JSONB, nullable=False, default=list)
    judging_alignment = Column(JSONB, nullable=False, default=list)
    scope_recommendations = Column(JSONB, nullable=False, default=dict)

    # Task graph as JSONB array of task objects
    task_graph = Column(JSONB, nullable=False, default=list)

    risks = Column(JSONB, nullable=False, default=list)
    warnings = Column(JSONB, nullable=False, default=list)

    # Allocation results from Module C
    assignments = Column(JSONB, nullable=False, default=list)
    member_workload = Column(JSONB, nullable=False, default=list)
    bottlenecks = Column(JSONB, nullable=False, default=list)
    unassignable_tasks = Column(JSONB, nullable=False, default=list)

    version = Column(Integer, nullable=False, default=1)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)

    __table_args__ = (
        UniqueConstraint("project_id", "idea_id", "version", name="uq_blueprint_project_idea_version"),
    )

    # Relationships
    project = relationship("Project", foreign_keys=[project_id])


class ChatSessionModel(Base):
    """Stateful conversation session for the project copilot (Module D)."""

    __tablename__ = "chat_sessions"

    id = Column(String(36), primary_key=True)  # UUID
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    idea_id = Column(Integer, ForeignKey("project_ideas.id", ondelete="CASCADE"), nullable=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)

    # Cached context references
    hackathon_context_id = Column(Integer, ForeignKey("hackathon_contexts.id", ondelete="SET NULL"), nullable=True)
    blueprint_id = Column(Integer, ForeignKey("project_blueprints.id", ondelete="SET NULL"), nullable=True)

    created_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)

    # Relationships
    messages = relationship("ChatMessageModel", back_populates="session", cascade="all, delete-orphan", order_by="ChatMessageModel.created_at")
    project = relationship("Project", foreign_keys=[project_id])
    hackathon_context = relationship("HackathonContextRecord", foreign_keys=[hackathon_context_id])
    blueprint = relationship("ProjectBlueprintRecord", foreign_keys=[blueprint_id])


class ChatMessageModel(Base):
    """Individual message in a copilot chat session."""

    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String(36), ForeignKey("chat_sessions.id", ondelete="CASCADE"), nullable=False, index=True)

    role = Column(String(10), nullable=False)  # 'user', 'assistant', 'system'
    content = Column(Text, nullable=False)
    contains_violation = Column(Boolean, nullable=False, default=False)

    created_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)

    # Relationships
    session = relationship("ChatSessionModel", back_populates="messages")
