"""LangGraph state definition for the recommendation pipeline."""

import operator
from typing import Annotated, List, Optional
from typing_extensions import TypedDict

from src.schemas import Hackathon
from src.schemas import UserProfile


class AgentState(TypedDict):
    """The shared state of the Hackathon Discovery / Recommendation agent."""

    hackathons: List[Hackathon]
    messages: Annotated[List[str], operator.add]
    from_cache: bool
    recommendations: List[Hackathon]
    final_recommendations: List
    user_profile: Optional[UserProfile]
