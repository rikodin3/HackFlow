"""API endpoints for semantic skill ingestion, vectors, and team matchmaking."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from src.modules.matching_engine.schemas import LookingForTeamInput
from src.modules.matching_engine.service import MatchingEngineService
from src.web.auth.router import get_current_user
from src.web.database import get_db
from src.web.models import SkillEvidenceRecord, SkillVectorRecord, Team, TeamMembership, User
from src.web.schemas import (
    FreeAgentMatchOut,
    LookingForTeamRequest,
    LookingForTeamResponse,
    SemanticProfileOut,
    SemanticProfileRefreshRequest,
    SkillEvidenceOut,
    SkillVectorOut,
    TeamNeedMatchOut,
    TeamRoleGapOut,
)

router = APIRouter(prefix="/api/v2/matching", tags=["Semantic Matching"])


def _require_team_member(team_id: int, user: User, db: Session) -> TeamMembership:
    membership = (
        db.query(TeamMembership)
        .filter_by(team_id=team_id, user_id=user.id, status="active")
        .first()
    )
    if not membership:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You are not an active member of this team.")
    return membership


def _serialize_profile(db: Session, profile) -> SemanticProfileOut:
    evidence = db.query(SkillEvidenceRecord).filter_by(user_id=profile.user_id).order_by(SkillEvidenceRecord.weighted_score.desc()).all()
    vectors = db.query(SkillVectorRecord).filter_by(user_id=profile.user_id).order_by(SkillVectorRecord.vector_type.asc()).all()
    return SemanticProfileOut(
        user_id=profile.user_id,
        normalized_skills=[skill.model_dump() for skill in profile.normalized_skills],
        global_embedding_text=profile.global_embedding_text,
        skill_clusters=[cluster.model_dump() for cluster in profile.skill_clusters],
        evidence=[
            SkillEvidenceOut(
                id=item.id,
                source_type=item.source_type,
                source_ref=item.source_ref,
                raw_skill=item.raw_skill,
                category=item.category,
                concept=item.concept,
                tools=item.tools or [],
                confidence=item.confidence,
                recency_weight=item.recency_weight,
                weighted_score=item.weighted_score,
                observed_at=item.observed_at,
            )
            for item in evidence
        ],
        vectors=[
            SkillVectorOut(
                id=item.id,
                vector_type=item.vector_type,
                skill_cluster_label=item.skill_cluster_label,
                category=item.category,
                concept=item.concept,
                weighted_score=item.weighted_score,
                last_observed_at=item.last_observed_at,
            )
            for item in vectors
        ],
    )


@router.post("/profile/refresh", response_model=SemanticProfileOut)
def refresh_my_semantic_profile(
    body: SemanticProfileRefreshRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Refresh the current user's evidence-backed semantic profile and vectors."""
    service = MatchingEngineService(db)
    try:
        profile = service.refresh_user_semantic_profile(
            current_user,
            include_github=body.include_github,
            max_repositories=body.max_repositories,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_412_PRECONDITION_FAILED, detail=str(exc))
    return _serialize_profile(db, profile)


@router.get("/profile", response_model=SemanticProfileOut)
def get_my_semantic_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return the current user's normalized skills, evidence, and vector metadata."""
    service = MatchingEngineService(db)
    profile = service.get_user_semantic_profile(current_user.id)
    return _serialize_profile(db, profile)


@router.put("/looking-for-team", response_model=LookingForTeamResponse)
def set_looking_for_team(
    body: LookingForTeamRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    service = MatchingEngineService(db)
    output = service.set_looking_for_team(
        current_user,
        LookingForTeamInput(
            hackathon_key=body.hackathon_key,
            looking_for_team=body.looking_for_team,
            preferred_roles=body.preferred_roles,
            availability_hours=body.availability_hours,
        ),
    )
    return LookingForTeamResponse(**output.model_dump())


@router.get("/teams-that-need-me", response_model=List[TeamNeedMatchOut])
def teams_that_need_me(
    hackathon_key: str = Query(default=""),
    limit: int = Query(default=10, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    service = MatchingEngineService(db)
    return [TeamNeedMatchOut(**item.model_dump()) for item in service.teams_that_need_user(current_user.id, hackathon_key, limit)]


@router.post("/teams/{team_id}/role-gaps", response_model=List[TeamRoleGapOut])
def analyze_team_role_gaps(
    team_id: int,
    hackathon_key: str = Query(default=""),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_team_member(team_id, current_user, db)
    service = MatchingEngineService(db)
    try:
        return [TeamRoleGapOut(**gap) for gap in service.analyze_team_role_gaps(team_id, hackathon_key)]
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))


@router.get("/teams/{team_id}/free-agents", response_model=List[FreeAgentMatchOut])
def suggest_free_agents(
    team_id: int,
    role_key: Optional[str] = Query(default=None),
    hackathon_key: str = Query(default=""),
    limit: int = Query(default=10, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_team_member(team_id, current_user, db)
    service = MatchingEngineService(db)
    return [
        FreeAgentMatchOut(**candidate.model_dump())
        for candidate in service.suggest_free_agents(team_id, role_key=role_key, hackathon_key=hackathon_key, limit=limit)
    ]
