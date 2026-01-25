from typing import List, Optional, Literal
from pydantic import BaseModel, Field

class UserProfile(BaseModel):
    skill_level: Literal["beginner", "intermediate", "advanced"]
    domains: List[str] = Field(default_factory=list)
    tech_stack: List[str] = Field(default_factory=list)
    availability_mode: Literal["online", "offline", "hybrid", "any"] = "any"
    location: str = ""
    goals: List[str] = Field(default_factory=list)