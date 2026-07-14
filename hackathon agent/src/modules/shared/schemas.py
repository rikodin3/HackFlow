"""Pydantic data models for all HackFlow v2 modules.

These schemas define the exact input/output contracts between modules.
They are used for:
  - Validating LLM JSON outputs
  - API request/response serialization
  - Database persistence via .model_dump()
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Literal, Optional

from pydantic import BaseModel, Field


# =============================================================================
# MODULE A — HackathonContext (output of Smart Scraper & Context Engine)
# =============================================================================


class Eligibility(BaseModel):
    age_restriction: Optional[str] = None
    geographic_restriction: Optional[str] = None
    team_size_min: Optional[int] = None
    team_size_max: Optional[int] = None
    other_requirements: List[str] = Field(default_factory=list)


class Deadlines(BaseModel):
    registration_opens: Optional[str] = None
    registration_closes: Optional[str] = None
    submission_deadline: Optional[str] = None
    judging_period: Optional[str] = None
    winners_announced: Optional[str] = None


class SubmissionDeliverables(BaseModel):
    required: List[str] = Field(default_factory=list)
    optional: List[str] = Field(default_factory=list)
    submission_platform: Optional[str] = None


class TechnologyConstraints(BaseModel):
    required_technologies: List[str] = Field(default_factory=list)
    prohibited_technologies: List[str] = Field(default_factory=list)
    suggested_technologies: List[str] = Field(default_factory=list)
    api_constraints: Optional[str] = None


class JudgingCriterion(BaseModel):
    criterion: str
    weight_percent: Optional[int] = None
    description: Optional[str] = None


class Prize(BaseModel):
    place: str
    amount: Optional[float] = None
    currency: str = "USD"
    description: Optional[str] = None


class HackathonContext(BaseModel):
    """The complete structured extraction from a hackathon's rules page.

    This is the single source of truth for all downstream modules.
    """

    hackathon_name: str = "Unknown"
    organizer: str = "Unknown"
    url: str = ""

    eligibility: Eligibility = Field(default_factory=Eligibility)
    deadlines: Deadlines = Field(default_factory=Deadlines)
    submission_deliverables: SubmissionDeliverables = Field(
        default_factory=SubmissionDeliverables
    )
    technology_constraints: TechnologyConstraints = Field(
        default_factory=TechnologyConstraints
    )
    judging_criteria: List[JudgingCriterion] = Field(default_factory=list)
    prizes: List[Prize] = Field(default_factory=list)

    time_limit_hours: Optional[float] = None
    rules_summary: str = ""
    extraction_confidence: float = 0.0
    warnings: List[str] = Field(default_factory=list)

    raw_scraped_text: str = ""
    scraped_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    source_urls: List[str] = Field(default_factory=list)


# =============================================================================
# MODULE B — ProjectBlueprint (output of Feasibility & Blueprint Engine)
# =============================================================================


class TimeAnalysis(BaseModel):
    total_estimated_hours: float = 0.0
    total_available_hours: float = 0.0
    utilization_percent: float = 0.0
    buffer_hours: float = 0.0
    is_overtime: bool = False


class RuleViolation(BaseModel):
    rule: str
    violation: str
    severity: Literal["BLOCKING", "WARNING"] = "WARNING"
    suggested_fix: str = ""


class JudgingAlignment(BaseModel):
    criterion: str
    weight_percent: Optional[int] = None
    project_coverage: Literal["STRONG", "MODERATE", "WEAK", "MISSING"] = "WEAK"
    recommendation: str = ""


class ScopeRecommendations(BaseModel):
    must_cut: List[str] = Field(default_factory=list)
    must_keep: List[str] = Field(default_factory=list)
    nice_to_have: List[str] = Field(default_factory=list)
    mvp_definition: str = ""


class BlueprintTask(BaseModel):
    """A single task in the dependency graph."""

    id: str
    phase: Literal["SETUP", "CORE", "INTEGRATION", "POLISH", "SUBMISSION"] = "CORE"
    title: str
    description: str = ""
    estimated_hours: float = 2.0
    is_mvp: bool = True
    required_skills: List[str] = Field(default_factory=list)
    acceptance_criteria: List[str] = Field(default_factory=list)
    depends_on: List[str] = Field(default_factory=list)
    deliverable: str = ""


class BlueprintRisk(BaseModel):
    risk: str
    likelihood: Literal["HIGH", "MEDIUM", "LOW"] = "MEDIUM"
    impact: Literal["HIGH", "MEDIUM", "LOW"] = "MEDIUM"
    mitigation: str = ""


class ProjectBlueprint(BaseModel):
    """The complete feasibility analysis and task dependency graph."""

    feasibility_score: float = 0.0
    feasibility_verdict: Literal[
        "INFEASIBLE", "RISKY", "FEASIBLE", "COMFORTABLE"
    ] = "RISKY"
    verdict_explanation: str = ""

    time_analysis: TimeAnalysis = Field(default_factory=TimeAnalysis)
    rule_violations: List[RuleViolation] = Field(default_factory=list)
    judging_alignment: List[JudgingAlignment] = Field(default_factory=list)
    scope_recommendations: ScopeRecommendations = Field(
        default_factory=ScopeRecommendations
    )

    tasks: List[BlueprintTask] = Field(default_factory=list)
    risks: List[BlueprintRisk] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)


# =============================================================================
# MODULE B Input — What the user provides to generate a blueprint
# =============================================================================


class ProjectIdeaInput(BaseModel):
    name: str = ""
    one_liner: str = ""
    problem_statement: str = ""
    target_users: List[str] = Field(default_factory=list)
    core_features: List[str] = Field(default_factory=list)
    non_goals: List[str] = Field(default_factory=list)
    tech_stack_preference: List[str] = Field(default_factory=list)


class TeamMemberInput(BaseModel):
    name: str
    role: str = ""
    skills: List[str] = Field(default_factory=list)
    available_hours: float = 0.0


class TeamProfileInput(BaseModel):
    team_name: str = ""
    members: List[TeamMemberInput] = Field(default_factory=list)

    @property
    def total_available_hours(self) -> float:
        return sum(m.available_hours for m in self.members)


class BlueprintInput(BaseModel):
    hackathon_context: HackathonContext
    project_idea: ProjectIdeaInput
    team_profile: TeamProfileInput


# =============================================================================
# MODULE C — AllocationResult (output of Skill-Based Workforce Allocator)
# =============================================================================


class TaskAssignment(BaseModel):
    task_id: str
    task_title: str = ""
    assigned_to: str  # member name
    rationale: str = ""
    skill_match_score: float = 0.0
    estimated_hours: float = 0.0


class MemberWorkload(BaseModel):
    member_name: str
    total_assigned_hours: float = 0.0
    available_hours: float = 0.0
    utilization_percent: float = 0.0
    is_overloaded: bool = False
    unmatched_skills_needed: List[str] = Field(default_factory=list)


class Bottleneck(BaseModel):
    description: str
    affected_tasks: List[str] = Field(default_factory=list)
    suggestion: str = ""


class UnassignableTask(BaseModel):
    task_id: str
    reason: str
    suggestion: str = ""


class AllocationResult(BaseModel):
    """Complete task allocation output with workload analysis."""

    assignments: List[TaskAssignment] = Field(default_factory=list)
    member_workload: List[MemberWorkload] = Field(default_factory=list)
    bottlenecks: List[Bottleneck] = Field(default_factory=list)
    unassignable_tasks: List[UnassignableTask] = Field(default_factory=list)


# =============================================================================
# MODULE D — CopilotResponse (output of Context-Aware Chat)
# =============================================================================


class CopilotResponse(BaseModel):
    message: str
    contains_rule_violation: bool = False
    session_id: str = ""


class ChatMessageRecord(BaseModel):
    """Schema for individual chat messages in a session."""

    role: Literal["user", "assistant", "system"]
    content: str
    contains_violation: bool = False
    timestamp: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


__all__ = [
    # Module A
    "Eligibility",
    "Deadlines",
    "SubmissionDeliverables",
    "TechnologyConstraints",
    "JudgingCriterion",
    "Prize",
    "HackathonContext",
    # Module B
    "TimeAnalysis",
    "RuleViolation",
    "JudgingAlignment",
    "ScopeRecommendations",
    "BlueprintTask",
    "BlueprintRisk",
    "ProjectBlueprint",
    "ProjectIdeaInput",
    "TeamMemberInput",
    "TeamProfileInput",
    "BlueprintInput",
    # Module C
    "TaskAssignment",
    "MemberWorkload",
    "Bottleneck",
    "UnassignableTask",
    "AllocationResult",
    # Module D
    "CopilotResponse",
    "ChatMessageRecord",
]
