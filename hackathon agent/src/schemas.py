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
    duration_days: Optional[int] = None
    location: Optional[str] = None
    location_mode: Optional[str] = None  # 'online', 'in-person', 'hybrid'
    tags: List[str] = Field(default_factory=list)
    status: str = "open"  # 'upcoming', 'open', 'ended'
    
    prize: Optional[str] = None
    prize_value: float = 0.0
    prize_currency: str = "USD"
    prize_breakdown: List[dict] = Field(default_factory=list)
    
    registrations_count: int = 0
    participant_velocity: float = 0.0  # registrations growth per day
    
    organizer_name: Optional[str] = None
    organizer_url: Optional[str] = None
    managed_by_platform: bool = False
    
    featured: bool = False
    description: Optional[str] = None
    thumbnail_url: Optional[str] = None
    eligibility_rules: List[str] = Field(default_factory=list)
    time_left_text: Optional[str] = None
    embedding: Optional[List[float]] = None
    
    # Detailed scoring breakdown
    tfidf_score: float = 0.0
    embedding_score: float = 0.0
    prize_score: float = 0.0
    popularity_score: float = 0.0
    urgency_score: float = 0.0
    competition_score: float = 0.0
    
    relevance_score: float = 0.0
    discovered_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())
    last_seen_at: Optional[str] = None
    last_updated_at: Optional[str] = None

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


class UserProfile(BaseModel):
    skill_level: Literal["beginner", "intermediate", "advanced"]
    domains: List[str] = Field(default_factory=list)
    tech_stack: List[str] = Field(default_factory=list)
    availability_mode: Literal["online", "offline", "hybrid", "any"] = "any"
    location: str = ""
    goals: List[str] = Field(default_factory=list)

