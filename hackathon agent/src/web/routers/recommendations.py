"""FastAPI router for triggering hackathon recommendation runs and viewing history."""

from datetime import datetime, timezone
import logging
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from src.web.database import get_db
from src.web.models import User, Recommendation, UserVector
from src.web.schemas import RecommendationOut
from src.web.auth.router import get_current_user

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/recommendations", tags=["Recommendations"])


def utc_now():
    return datetime.now(timezone.utc)


def run_user_recommendations(db: Session, user: User) -> List[dict]:
    """Execute recommendations generation for a user profile and save it to history."""
    from src.recommendation.embeddings import embed_texts
    from src.recommendation.graph import build_graph
    from src.schemas import UserProfile as SchemaUserProfile

    profile = user.profile
    if not profile:
        return []

    # 1. Map SQLAlchemy DB UserProfile to SchemaUserProfile (for LangGraph)
    db_skills = profile.skills or []
    skill_level = "intermediate"
    tech_stack = []
    for s in db_skills:
        s_clean = s.strip()
        if s_clean.lower() in ["beginner", "intermediate", "advanced"]:
            skill_level = s_clean.lower()
        else:
            tech_stack.append(s_clean)

    langgraph_profile = SchemaUserProfile(
        skill_level=skill_level,
        domains=profile.domains or [],
        tech_stack=tech_stack,
        availability_mode="any",
        location=profile.location or "",
        goals=[]
    )

    # 2. Update Vector Embedding for the user profile if missing
    user_vector = db.query(UserVector).filter_by(user_id=user.id).first()
    if not user_vector or user_vector.vector is None:
        profile_text = (
            f"Skills: {' '.join(profile.skills or [])}. "
            f"Domains: {' '.join(profile.domains or [])}. "
            f"Location: {profile.location or ''}."
        )
        try:
            vectors, ok = embed_texts([profile_text])
            if ok and vectors:
                if not user_vector:
                    user_vector = UserVector(user_id=user.id, vector=vectors[0])
                    db.add(user_vector)
                else:
                    user_vector.vector = vectors[0]
                db.flush()
        except Exception as e:
            logger.error(f"Failed to generate user vector for User ID {user.id}: {e}")

    # 3. Invoke LangGraph recommendation graph. If no hackathons have been
    # cached yet, run the full discovery pipeline first; otherwise use memory.
    try:
        graph_mode = "recommend"
        try:
            from src.memory import Memory

            if not Memory().has_items():
                graph_mode = "full"
        except Exception as exc:
            logger.warning("Could not inspect hackathon memory before recommendation run: %s", exc)

        recommend_agent = build_graph(mode=graph_mode)
        initial_state = {
            "hackathons": [],
            "messages": [],
            "recommendations": [],
            "final_recommendations": [],
            "user_profile": langgraph_profile,
            "from_cache": True
        }
        final_state = recommend_agent.invoke(initial_state)
        final_recs = final_state.get("final_recommendations", [])
    except Exception as e:
        logger.error(f"LangGraph recommendation run failed for User ID {user.id}: {e}")
        return []

    # 4. Serialize and save recommendation query run to DB history
    results_list = []
    for rec in final_recs:
        results_list.append({
            "hackathon_name": rec.hackathon_name,
            "url": rec.url,
            "confidence": rec.confidence,
            "reason": rec.reason,
            "suggested_action": rec.suggested_action
        })

    db_recommendation = Recommendation(
        user_id=user.id,
        input_json={
            "skills": profile.skills,
            "domains": profile.domains,
            "location": profile.location
        },
        result_json={"recommendations": results_list},
        model_version="LangGraph_v1.0"
    )
    db.add(db_recommendation)
    db.commit()

    return results_list


@router.post("/run", response_model=List[dict])
def run_recommendations(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Trigger the recommendation engine for the current signed-in user."""
    results = run_user_recommendations(db, current_user)
    if not results:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to compute recommendations. Make sure profile details are set."
        )
    return results


@router.get("/latest", response_model=RecommendationOut)
def get_latest_recommendation(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Retrieve the most recent pre-computed recommendations for the user."""
    latest = db.query(Recommendation).filter_by(user_id=current_user.id).order_by(
        Recommendation.created_at.desc()
    ).first()
    if not latest:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No recommendations computed yet."
        )
    return latest


@router.get("/history", response_model=List[RecommendationOut])
def get_recommendation_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Retrieve history of user's past recommendation runs."""
    history = db.query(Recommendation).filter_by(user_id=current_user.id).order_by(
        Recommendation.created_at.desc()
    ).all()
    return history
