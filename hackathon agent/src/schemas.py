"""Data models compatible with LangGraph serialization."""

from datetime import datetime
from typing import List, Optional, Literal
from pydantic import BaseModel, Field


class Hackathon(BaseModel):
    """Normalized representation of a hackathon event."""

    name: str
    platform: str
    url: str
    
    start_date: Optional[str] = None
    submission_deadline: Optional[str] = None
    location: Optional[str] = None
    tags: List[str] = Field(default_factory=list)
    prize: Optional[str] = None
    description: Optional[str] = None
    
    relevance_score: float = 0.0
    discovered_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())

    def model_dump_ser(self) -> dict:
        """Helper for JSON serialization in some graph contexts."""
        return self.model_dump()

class HackathonIdea(BaseModel):
    idea_name: str
    description: str
    target_user: str
    problem_solved: str
    mvp_scope: List[str] = Field(description="Bulleted list of MVP features")
    excluded_features: List[str]
    key_risks: str
    theme_fit: str
    judge_appeal: str

class IdeaList(BaseModel):
    project_ideas: List[HackathonIdea]

class Recommendation(BaseModel):
    """Schema for the final selection output."""
    hackathon_name: str = Field(description="Name of the recommended hackathon")
    url: Optional[str] = Field(default=None, description="URL of the hackathon")
    confidence: float = Field(description="0.0 to 1.0 confidence score")
    reason: str = Field(description="Human-readable explanation")
    suggested_action: Literal["apply_now", "watch", "ignore"] = Field(
        description="Suggested action based on score and urgency"
    )
