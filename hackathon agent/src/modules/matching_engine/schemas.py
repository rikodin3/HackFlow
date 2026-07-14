"""Contracts for the HackFlow semantic matching engine.

The LLM-facing objects in this module are intentionally explicit and small.
They let the system use LLMs for extraction/normalization while keeping final
ranking and assignment deterministic.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class EvidenceSourceType(str, Enum):
    SOLE_OWNER_MANIFEST = "SOLE_OWNER_MANIFEST"
    SOLE_OWNER_README = "SOLE_OWNER_README"
    AUTHORED_PR = "AUTHORED_PR"
    REPOSITORY_TOPIC = "REPOSITORY_TOPIC"
    NON_CODE_EVIDENCE = "NON_CODE_EVIDENCE"
    SELF_DECLARED = "SELF_DECLARED"


class RepositoryIngestionPath(str, Enum):
    SOLE_OWNER = "PATH_A"
    SHARED_OR_FORKED = "PATH_B"


class VectorType(str, Enum):
    GLOBAL = "GLOBAL"
    SUB_VECTOR = "SUB_VECTOR"
    ROLE = "ROLE"
    TASK = "TASK"


class RoleSlotStatus(str, Enum):
    FILLED = "FILLED"
    UNFILLED = "UNFILLED"


class SkillEvidenceInput(BaseModel):
    raw_skill: str
    category: str = "General"
    concept: str = "General"
    tools: List[str] = Field(default_factory=list)
    evidence_type: EvidenceSourceType
    evidence_ref: str = ""
    observed_at: Optional[datetime] = None
    confidence: float = Field(default=0.7, ge=0.0, le=1.0)
    recency_weight: float = 1.0
    source_weight: float = 1.0
    contribution_weight: float = 1.0
    metadata: Dict[str, Any] = Field(default_factory=dict)

    @property
    def weighted_score(self) -> float:
        score = (
            self.confidence
            * self.recency_weight
            * self.source_weight
            * self.contribution_weight
        )
        return round(max(0.0, min(score, 1.5)), 4)


class NormalizedSkill(BaseModel):
    category: str
    concept: str
    tools: List[str] = Field(default_factory=list)
    weighted_score: float = Field(default=0.0, ge=0.0)
    evidence_count: int = 0
    last_observed_at: Optional[datetime] = None


class SkillCluster(BaseModel):
    label: str
    category: str
    concept: str
    tools: List[str] = Field(default_factory=list)
    weighted_score: float = 0.0
    last_observed_at: Optional[datetime] = None
    embedding_text: str = ""


class UserSemanticProfile(BaseModel):
    user_id: int
    normalized_skills: List[NormalizedSkill] = Field(default_factory=list)
    global_embedding_text: str = ""
    skill_clusters: List[SkillCluster] = Field(default_factory=list)


class HackathonRequirement(BaseModel):
    category: str
    concept: str
    tools: List[str] = Field(default_factory=list)
    required_level: str = "INTERMEDIATE"
    importance: float = Field(default=0.7, ge=0.0, le=1.0)


class RoleArchetype(BaseModel):
    key: str
    name: str
    required_concepts: List[str] = Field(default_factory=list)
    optional_concepts: List[str] = Field(default_factory=list)
    tools: List[str] = Field(default_factory=list)
    minimum_fit_score: float = 0.72

    @property
    def embedding_text(self) -> str:
        parts = [self.name, " ".join(self.required_concepts), " ".join(self.optional_concepts), " ".join(self.tools)]
        return " ".join(p for p in parts if p).strip()


class MatchExplanation(BaseModel):
    score: float
    reasons: List[str] = Field(default_factory=list)
    evidence_refs: List[str] = Field(default_factory=list)


class FreeAgentMatch(BaseModel):
    user_id: int
    display_name: str
    suggested_role: str
    fit_score: float
    reasons: List[str] = Field(default_factory=list)
    evidence: List[str] = Field(default_factory=list)


class TeamNeedMatch(BaseModel):
    team_id: int
    team_name: str
    missing_role: str
    fit_score: float
    reason: str


class LookingForTeamInput(BaseModel):
    hackathon_key: str
    looking_for_team: bool = True
    preferred_roles: List[str] = Field(default_factory=list)
    availability_hours: int = Field(default=12, ge=0, le=168)


class LookingForTeamOutput(BaseModel):
    user_id: int
    hackathon_key: str
    looking_for_team: bool
    preferred_roles: List[str] = Field(default_factory=list)
    availability_hours: int


class TaskDelegationInput(BaseModel):
    task_id: str
    title: str
    description: str = ""
    required_role: Optional[str] = None
    required_concepts: List[str] = Field(default_factory=list)
    estimated_points: float = Field(default=1.0, ge=0.0)
    priority: str = "MEDIUM"
    depends_on: List[str] = Field(default_factory=list)

    @property
    def embedding_text(self) -> str:
        return " ".join(
            [
                self.title,
                self.description,
                self.required_role or "",
                " ".join(self.required_concepts),
                self.priority,
            ]
        ).strip()
