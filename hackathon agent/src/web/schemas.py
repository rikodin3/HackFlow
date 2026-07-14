"""Pydantic schemas for request validation and response serialization."""

from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field, field_validator


class UserCreate(BaseModel):
    email: str = Field(..., description="Email address of the user")
    password: str = Field(..., min_length=8, description="User password (min 8 characters)")

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        v = v.strip().lower()
        if "@" not in v or "." not in v:
            raise ValueError("Invalid email address format")
        return v


class UserLogin(BaseModel):
    email: str
    password: str


class UserOut(BaseModel):
    id: int
    email: str
    role: str
    is_active: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class UserProfileUpdate(BaseModel):
    full_name: Optional[str] = None
    display_name: Optional[str] = None
    bio: Optional[str] = None
    links: Optional[dict] = None  # e.g., {"github": "...", "linkedin": "..."}
    skills: Optional[List[str]] = None
    domains: Optional[List[str]] = None
    location: Optional[str] = None
    timezone: Optional[str] = None


class UserProfileOut(BaseModel):
    user_id: int
    full_name: str
    display_name: str
    bio: Optional[str] = None
    links: dict
    skills: List[str]
    domains: List[str]
    location: Optional[str] = None
    timezone: Optional[str] = None
    onboarding_complete: bool
    avatar_url: Optional[str] = None
    role: str = "USER"
    linked_providers: List[str] = []

    class Config:
        from_attributes = True


class TOTPSetup(BaseModel):
    secret: str
    provisioning_uri: str


class TOTPVerify(BaseModel):
    code: str


class PasswordResetRequest(BaseModel):
    email: str


class PasswordReset(BaseModel):
    token: str
    new_password: str = Field(..., min_length=8)


class AuditLogOut(BaseModel):
    id: int
    actor_user_id: Optional[int] = None
    action: str
    target_type: str
    target_id: Optional[str] = None
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    details: Optional[dict] = None
    created_at: datetime

    class Config:
        from_attributes = True


from enum import Enum

class MembershipRole(str, Enum):
    OWNER = "owner"
    CONTRIBUTOR = "contributor"
    VIEWER = "viewer"

class TeamVisibility(str, Enum):
    PRIVATE = "private"
    PUBLIC = "public"

class ProjectStatus(str, Enum):
    IDEATING = "IDEATING"
    PLANNING = "PLANNING"
    BUILDING = "BUILDING"
    SUBMITTED = "SUBMITTED"
    ARCHIVED = "ARCHIVED"

class TaskStatus(str, Enum):
    TODO = "TODO"
    IN_PROGRESS = "IN_PROGRESS"
    IN_REVIEW = "IN_REVIEW"
    DONE = "DONE"

class IdeaSource(str, Enum):
    AI_GENERATED = "ai_generated"
    MANUAL = "manual"

class IdeaStatus(str, Enum):
    PROPOSED = "proposed"
    ACCEPTED = "accepted"
    REJECTED = "rejected"

class GitHubSyncStatus(str, Enum):
    UNLINKED = "UNLINKED"
    REPO_CREATING = "REPO_CREATING"
    ACTIVE_SYNC = "ACTIVE_SYNC"
    SYNC_ERROR = "SYNC_ERROR"
    REPO_DELETED = "REPO_DELETED"
    ARCHIVED = "ARCHIVED"

class VoteValue(str, Enum):
    UP = "up"
    DOWN = "down"
    NONE = "none"


class TeamCreate(BaseModel):
    name: str
    description: Optional[str] = None


class TeamMemberOut(BaseModel):
    user_id: int
    email: str
    role: str
    joined_at: datetime

    class Config:
        from_attributes = True


class TeamOut(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    owner_user_id: int
    created_at: datetime
    members: List[TeamMemberOut] = []

    class Config:
        from_attributes = True


class TeamCreateV2(BaseModel):
    name: str = Field(..., min_length=3, max_length=100)
    description: Optional[str] = Field(None, max_length=500)
    visibility: TeamVisibility = TeamVisibility.PRIVATE
    looking_for_members: bool = False
    required_skills: List[str] = []
    max_members: int = Field(default=6, ge=2, le=20)


class TeamUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=3, max_length=100)
    description: Optional[str] = Field(None, max_length=500)
    visibility: Optional[TeamVisibility] = None
    looking_for_members: Optional[bool] = None
    required_skills: Optional[List[str]] = None
    max_members: Optional[int] = Field(None, ge=2, le=20)


class TeamMemberOutV2(BaseModel):
    user_id: int
    email: str
    display_name: Optional[str] = None
    role: MembershipRole
    status: str
    joined_at: datetime

    class Config:
        from_attributes = True


class TeamOutV2(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    owner_user_id: int
    visibility: TeamVisibility
    looking_for_members: bool
    required_skills: List[str]
    max_members: int
    member_count: int
    members: List[TeamMemberOutV2] = []
    project_id: Optional[int] = None
    created_at: datetime

    class Config:
        from_attributes = True


class OwnershipTransfer(BaseModel):
    new_owner_user_id: int


class InviteLinkCreate(BaseModel):
    max_uses: Optional[int] = Field(None, ge=1, le=1000)
    default_role: MembershipRole = MembershipRole.CONTRIBUTOR
    expires_in_hours: Optional[int] = Field(None, ge=1, le=720)


class InviteLinkOut(BaseModel):
    id: int
    code: str
    url: str
    max_uses: Optional[int]
    use_count: int
    default_role: MembershipRole
    expires_at: Optional[datetime]
    created_at: datetime

    class Config:
        from_attributes = True


class TeamDiscoveryOut(BaseModel):
    id: int
    name: str
    description: Optional[str]
    required_skills: List[str]
    member_count: int
    max_members: int
    hackathon_name: Optional[str] = None
    owner_display_name: Optional[str] = None

    class Config:
        from_attributes = True


class ProjectCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=200)
    description: Optional[str] = None
    hackathon_url: str = Field(..., min_length=8, description="Official Devpost hackathon URL")
    hackathon_name: Optional[str] = None
    submission_deadline: Optional[datetime] = None


class ProjectUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=3, max_length=200)
    description: Optional[str] = None


class ProjectStatusUpdate(BaseModel):
    new_status: ProjectStatus


class ProjectOut(BaseModel):
    id: int
    team_id: int
    title: str
    description: Optional[str]
    status: ProjectStatus
    hackathon_url: Optional[str]
    hackathon_name: Optional[str]
    submission_deadline: Optional[datetime]
    github_linked: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class IdeaCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=200)
    description: Optional[str] = None
    target_users: List[str] = []
    mvp_features: List[str] = []
    source: IdeaSource = IdeaSource.MANUAL
    metadata: dict = Field(default_factory=dict)


class IdeaVote(BaseModel):
    vote: VoteValue


class IdeaStatusUpdate(BaseModel):
    status: IdeaStatus


class IdeaOut(BaseModel):
    id: int
    project_id: int
    title: str
    description: Optional[str]
    target_users: List[str]
    mvp_features: List[str]
    source: IdeaSource
    status: IdeaStatus
    votes: dict
    vote_score: int
    metadata: dict = Field(default_factory=dict)
    feasibility: dict = Field(default_factory=dict)
    is_locked: bool = False
    created_by_user_id: Optional[int]
    created_at: datetime

    class Config:
        from_attributes = True


class TaskCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=300)
    description: Optional[str] = None
    assigned_to_user_id: Optional[int] = None
    estimated_hours: Optional[float] = None
    is_mvp: bool = True
    phase: Optional[str] = None
    depends_on: List[int] = []


class TaskUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=300)
    description: Optional[str] = None
    assigned_to_user_id: Optional[int] = None
    estimated_hours: Optional[float] = None
    is_mvp: Optional[bool] = None


class TaskMove(BaseModel):
    new_status: TaskStatus


class TaskReorder(BaseModel):
    task_orders: List[dict]


class TaskImportFromPlan(BaseModel):
    tasks: List[dict]
    assignments: List[dict]


class TaskOut(BaseModel):
    id: int
    project_id: int
    planner_task_id: Optional[str]
    title: str
    description: Optional[str]
    status: TaskStatus
    assigned_to_user_id: Optional[int]
    assignee_display_name: Optional[str] = None
    estimated_hours: Optional[float]
    is_mvp: bool
    phase: Optional[str]
    sort_order: int
    depends_on: List[int]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class NotesUpdate(BaseModel):
    content: str
    expected_version: int


class NotesOut(BaseModel):
    project_id: int
    version: int
    content: str
    edited_by_user_id: Optional[int]
    edited_by_display_name: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class NotesVersionSummary(BaseModel):
    version: int
    edited_by_display_name: Optional[str] = None
    created_at: datetime
    preview: str


class GitHubCreateRepo(BaseModel):
    name: str = Field(..., min_length=1, max_length=100, pattern=r"^[a-zA-Z0-9._-]+$")
    private: bool = True
    auto_init: bool = True
    gitignore_template: Optional[str] = None
    description: Optional[str] = None


class GitHubLinkRepo(BaseModel):
    repo_full_name: str
    repo_id: int
    default_branch: str = "main"


class GitHubSyncStatusOut(BaseModel):
    sync_status: GitHubSyncStatus
    repo_full_name: Optional[str]
    repo_url: Optional[str]
    default_branch: Optional[str]
    cached_commits: List[dict]
    cached_prs: List[dict]
    cached_issues: List[dict]
    last_synced_at: Optional[datetime]

    class Config:
        from_attributes = True


class GitHubUserStatusOut(BaseModel):
    connected: bool
    github_username: Optional[str]
    scopes: List[str]
    granted_at: Optional[datetime]


class ActivityOut(BaseModel):
    id: int
    project_id: int
    activity_type: str
    actor_user_id: Optional[int]
    actor_display_name: Optional[str] = None
    summary: str
    metadata: Optional[dict]
    created_at: datetime

    class Config:
        from_attributes = True


class ActivityPage(BaseModel):
    items: List[ActivityOut]
    has_more: bool
    next_cursor: Optional[int]


class RecommendationOut(BaseModel):
    id: int
    user_id: int
    input_json: dict
    result_json: dict
    created_at: datetime
    model_version: Optional[str] = None

    class Config:
        from_attributes = True


# =============================================================================
# HackFlow v2 — API Request/Response Schemas
# =============================================================================


class ContextExtractRequest(BaseModel):
    """Request body for POST /api/v2/projects/{id}/context."""
    hackathon_url: str = Field(..., min_length=5, description="The base hackathon URL to scrape")
    force_rescrape: bool = Field(default=False, description="Bypass cache and re-scrape")


class ContextExtractResponse(BaseModel):
    """Response body for context extraction endpoints."""
    hackathon_name: str
    organizer: str
    url: str
    eligibility: dict
    deadlines: dict
    submission_deliverables: dict
    technology_constraints: dict
    judging_criteria: list
    prizes: list
    time_limit_hours: Optional[float]
    rules_summary: str
    extraction_confidence: float
    warnings: list
    source_urls: list
    scraped_at: str

    class Config:
        from_attributes = True


class BlueprintGenerateRequest(BaseModel):
    """Request body for POST /api/v2/projects/{id}/blueprint."""
    project_idea: dict = Field(..., description="Project idea with name, one_liner, core_features, etc.")
    team_profile: Optional[dict] = Field(None, description="Team profile override. If None, auto-loads from project team.")


class BlueprintResponse(BaseModel):
    """Response body for blueprint endpoints."""
    feasibility_score: float
    feasibility_verdict: str
    verdict_explanation: str
    time_analysis: dict
    rule_violations: list
    judging_alignment: list
    scope_recommendations: dict
    tasks: list
    risks: list
    warnings: list
    version: int = 1

    class Config:
        from_attributes = True


class AllocateRequest(BaseModel):
    """Request body for POST /api/v2/projects/{id}/allocate."""
    team_profile: Optional[dict] = Field(None, description="Team profile override. If None, auto-loads from project team.")


class AllocateResponse(BaseModel):
    """Response body for task allocation endpoint."""
    assignments: list
    member_workload: list
    bottlenecks: list
    unassignable_tasks: list

    class Config:
        from_attributes = True


class CopilotChatRequest(BaseModel):
    """Request body for POST /api/v2/projects/{id}/chat."""
    session_id: Optional[str] = Field(None, description="Existing session ID. Creates new session if None.")
    message: str = Field(..., min_length=1, max_length=4000, description="User message to the copilot")


class GuidedIdeaMessage(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    history: list[dict] = Field(default_factory=list)


class IdeaChangeRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)


class IdeaChangeApplyRequest(BaseModel):
    proposal: dict = Field(default_factory=dict)


class CopilotChatResponse(BaseModel):
    """Response body for copilot chat endpoint."""
    message: str
    contains_rule_violation: bool = False
    session_id: str


class ChatHistoryResponse(BaseModel):
    """Response body for GET /api/v2/projects/{id}/chat/history."""
    session_id: str
    messages: list
    total_messages: int


# =============================================================================
# HackFlow Semantic Matching — API Request/Response Schemas
# =============================================================================


class SemanticProfileRefreshRequest(BaseModel):
    include_github: bool = Field(default=False, description="Fetch GitHub evidence using the connected repo token")
    max_repositories: int = Field(default=20, ge=1, le=100)


class SkillEvidenceOut(BaseModel):
    id: int
    source_type: str
    source_ref: str
    raw_skill: str
    category: str
    concept: str
    tools: list
    confidence: float
    recency_weight: float
    weighted_score: float
    observed_at: Optional[datetime]

    class Config:
        from_attributes = True


class SkillVectorOut(BaseModel):
    id: int
    vector_type: str
    skill_cluster_label: str
    category: Optional[str]
    concept: Optional[str]
    weighted_score: float
    last_observed_at: Optional[datetime]

    class Config:
        from_attributes = True


class SemanticProfileOut(BaseModel):
    user_id: int
    normalized_skills: list
    global_embedding_text: str
    skill_clusters: list
    evidence: List[SkillEvidenceOut] = []
    vectors: List[SkillVectorOut] = []


class LookingForTeamRequest(BaseModel):
    hackathon_key: str = Field(..., min_length=1)
    looking_for_team: bool = True
    preferred_roles: List[str] = []
    availability_hours: int = Field(default=12, ge=0, le=168)


class LookingForTeamResponse(BaseModel):
    user_id: int
    hackathon_key: str
    looking_for_team: bool
    preferred_roles: List[str]
    availability_hours: int


class TeamRoleGapOut(BaseModel):
    role_key: str
    role_name: str
    status: str
    best_user_id: Optional[int]
    best_score: float
    minimum_fit_score: float
    reasons: list


class FreeAgentMatchOut(BaseModel):
    user_id: int
    display_name: str
    suggested_role: str
    fit_score: float
    reasons: list
    evidence: list


class TeamNeedMatchOut(BaseModel):
    team_id: int
    team_name: str
    missing_role: str
    fit_score: float
    reason: str
