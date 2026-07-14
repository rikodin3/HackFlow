"""Pydantic schemas for validating raw Devpost API responses."""

from typing import List, Optional
from pydantic import BaseModel, Field


class Theme(BaseModel):
    name: str


class DevpostAPIHackathon(BaseModel):
    title: str
    url: str
    tagline: Optional[str] = None
    description: Optional[str] = None
    submission_period_dates: Optional[str] = None
    prize_amount: Optional[str] = None
    registrations_count: int = 0
    themes: List[Theme] = Field(default_factory=list)
    featured: bool = False
    organization_name: Optional[str] = None
    time_left_to_submission: Optional[str] = None
    managed_by_devpost_badge: bool = False
    thumbnail_url: Optional[str] = None
    photo: Optional[str] = None
    location: Optional[str] = None
    eligibility_requirements: List[str] = Field(default_factory=list)

    class Config:
        extra = "ignore"
