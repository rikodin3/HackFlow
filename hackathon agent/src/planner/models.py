"""Planner data models."""

from __future__ import annotations

from typing import Any, Optional

from pydantic import AliasChoices, BaseModel, ConfigDict, Field


class PlannerBaseModel(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)


class HackathonRules(PlannerBaseModel):
    name: str = ""
    url: str = ""
    brief: str = ""
    rules_text: str = ""
    description: str = ""
    time_limit_hours: float = 0.0
    team_size_limit: int = 0
    allowed_tools: list[str] = Field(default_factory=list)
    prohibited_tools: list[str] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    judging_criteria: list[str] = Field(default_factory=list)
    source: str = ""


class IdeaInput(PlannerBaseModel):
    name: str = Field(default="", validation_alias=AliasChoices("name", "idea_name"))
    one_liner: str = Field(default="", validation_alias=AliasChoices("one_liner", "description"))
    problem_statement: str = Field(default="", validation_alias=AliasChoices("problem_statement", "problem_solved"))
    target_users: list[str] = Field(default_factory=list)
    core_features: list[str] = Field(default_factory=list, validation_alias=AliasChoices("core_features", "features", "mvp_scope"))
    non_goals: list[str] = Field(default_factory=list, validation_alias=AliasChoices("non_goals", "excluded_features"))
    success_criteria: list[str] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    differentiators: list[str] = Field(default_factory=list)


class TeamMember(PlannerBaseModel):
    name: str
    role: str = ""
    skills: list[str] = Field(default_factory=list)
    availability_hours: float = Field(default=0.0, validation_alias=AliasChoices("availability_hours", "available_hours"))
    notes: str = ""


class TeamInput(PlannerBaseModel):
    members: list[TeamMember] = Field(default_factory=list, validation_alias=AliasChoices("members", "team"))
    team_name: str = ""
    notes: str = ""

    @property
    def total_available_hours(self) -> float:
        return float(sum(member.availability_hours for member in self.members))


class PlannerForm(PlannerBaseModel):
    hackathon: HackathonRules
    idea: IdeaInput
    team: TeamInput


class Task(PlannerBaseModel):
    id: str
    name: str
    description: str = ""
    estimated_hours: float = 0.0
    owner_role: str = ""
    is_mvp: bool = True
    phase: str = ""
    acceptance_criteria: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class Dependency(PlannerBaseModel):
    task_id: str = Field(default="", validation_alias=AliasChoices("task_id", "task_name"))
    depends_on_task_id: str = Field(default="", validation_alias=AliasChoices("depends_on_task_id", "depends_on_task_name", "depends_on"))
    reason: str = ""


class Assignment(PlannerBaseModel):
    task_id: str = Field(default="", validation_alias=AliasChoices("task_id", "task_name", "task"))
    task_name: str = ""
    member_name: str = Field(default="", validation_alias=AliasChoices("member_name", "member"))
    member_role: str = ""
    estimated_hours: float = 0.0
    rationale: str = ""


class TimelineItem(PlannerBaseModel):
    time_offset_hours: float = 0.0
    title: str = Field(default="", validation_alias=AliasChoices("title", "event_description"))
    details: str = ""
    task_ids: list[str] = Field(default_factory=list)
    member_names: list[str] = Field(default_factory=list)


class ScheduleItem(PlannerBaseModel):
    member_name: str
    tasks_timeline: list[str] = Field(default_factory=list)
    time_window: str = ""
    notes: list[str] = Field(default_factory=list)


class RiskItem(PlannerBaseModel):
    name: str
    description: str
    likelihood: str = ""
    impact: str = ""
    mitigation: str = ""
    owner: str = ""


class ScopeCheck(PlannerBaseModel):
    is_feasible: bool = False
    time_required_hours: float = 0.0
    time_available_hours: float = 0.0
    rule_violations: list[str] = Field(default_factory=list)
    report: str = ""
    mvp_focus: bool = True
    recommendation: str = ""
    warnings: list[str] = Field(default_factory=list)


class IdeaUpdate(PlannerBaseModel):
    proposed_changes: list[str] = Field(default_factory=list)
    rationale: list[str] = Field(default_factory=list)
    impact: str = ""
    tradeoffs: list[str] = Field(default_factory=list)


class PlannerOutput(PlannerBaseModel):
    scope_check: ScopeCheck
    tasks: list[Task] = Field(default_factory=list)
    dependencies: list[Dependency] = Field(default_factory=list)
    assignments: list[Assignment] = Field(default_factory=list)
    timeline: list[TimelineItem] = Field(default_factory=list)
    schedule: list[ScheduleItem] = Field(default_factory=list)
    risks: list[RiskItem] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class PlannerChatResponse(PlannerBaseModel):
    answer: str
    used_web_search: bool = False
    sources: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class PlannerState(PlannerBaseModel):
    form: PlannerForm
    rules: HackathonRules
    tasks: list[Task] = Field(default_factory=list)
    dependencies: list[Dependency] = Field(default_factory=list)
    assignments: list[Assignment] = Field(default_factory=list)
    timeline: list[TimelineItem] = Field(default_factory=list)
    schedule: list[ScheduleItem] = Field(default_factory=list)
    risks: list[RiskItem] = Field(default_factory=list)
    scope_check: Optional[ScopeCheck] = None
    warnings: list[str] = Field(default_factory=list)


class ToolRequest(PlannerBaseModel):
    tool_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    reason: str = ""


class IdeaEditRequest(PlannerBaseModel):
    current_idea: IdeaInput
    requested_changes: list[str] = Field(default_factory=list)
    user_context: str = ""


class IdeaEditResult(PlannerBaseModel):
    updated_idea: IdeaInput
    summary: str = ""
    warnings: list[str] = Field(default_factory=list)
