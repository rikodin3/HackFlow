"""Project Blueprint service — the orchestrator for Module B.

Takes a HackathonContext, ProjectIdeaInput, and TeamProfileInput, and returns
a validated ProjectBlueprint (including the task dependency graph).
Handles LLM calls, validation, heuristic fallback, and database persistence.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from src.modules.shared.schemas import (
    HackathonContext,
    ProjectIdeaInput,
    TeamProfileInput,
    ProjectBlueprint,
)
from src.modules.blueprint_engine.generator import generate_via_llm
from src.modules.blueprint_engine.heuristic import generate_heuristic_blueprint
from src.modules.blueprint_engine.validator import validate_and_sanitize_blueprint

logger = logging.getLogger(__name__)


def _load_cached_blueprint(
    db: Session,
    project_id: int,
) -> Optional[ProjectBlueprint]:
    """Load the latest project blueprint from the database."""
    try:
        from src.web.models import ProjectBlueprintRecord

        record = (
            db.query(ProjectBlueprintRecord)
            .filter_by(project_id=project_id)
            .order_by(ProjectBlueprintRecord.version.desc())
            .first()
        )
        if not record:
            return None

        # Reconstruct ProjectBlueprint Pydantic model
        return ProjectBlueprint(
            feasibility_score=record.feasibility_score,
            feasibility_verdict=record.feasibility_verdict,
            verdict_explanation=record.verdict_explanation or "",
            time_analysis=record.time_analysis or {},
            rule_violations=record.rule_violations or [],
            judging_alignment=record.judging_alignment or [],
            scope_recommendations=record.scope_recommendations or {},
            tasks=record.task_graph or [],
            risks=record.risks or [],
            warnings=record.warnings or [],
        )
    except Exception as exc:
        logger.warning("Failed to load cached blueprint: %s", exc)
        return None


def _persist_blueprint(
    db: Session,
    project_id: int,
    blueprint: ProjectBlueprint,
    idea_id: Optional[int] = None,
) -> None:
    """Save the ProjectBlueprint to the database as a new record version."""
    try:
        from src.web.models import ProjectBlueprintRecord

        now = datetime.now(timezone.utc)

        # Get latest version number
        latest_record = (
            db.query(ProjectBlueprintRecord)
            .filter_by(project_id=project_id, idea_id=idea_id)
            .order_by(ProjectBlueprintRecord.version.desc())
            .first()
        )
        new_version = (latest_record.version + 1) if latest_record else 1

        record = ProjectBlueprintRecord(
            project_id=project_id,
            idea_id=idea_id,
            feasibility_score=blueprint.feasibility_score,
            feasibility_verdict=blueprint.feasibility_verdict,
            verdict_explanation=blueprint.verdict_explanation,
            time_analysis=blueprint.time_analysis.model_dump(),
            rule_violations=[v.model_dump() for v in blueprint.rule_violations],
            judging_alignment=[a.model_dump() for a in blueprint.judging_alignment],
            scope_recommendations=blueprint.scope_recommendations.model_dump(),
            task_graph=[t.model_dump() for t in blueprint.tasks],
            risks=[r.model_dump() for r in blueprint.risks],
            warnings=blueprint.warnings,
            assignments=blueprint.model_dump().get("assignments", []),
            member_workload=blueprint.model_dump().get("member_workload", []),
            bottlenecks=blueprint.model_dump().get("bottlenecks", []),
            unassignable_tasks=blueprint.model_dump().get("unassignable_tasks", []),
            version=new_version,
            created_at=now,
            updated_at=now,
        )
        db.add(record)
        db.commit()
        logger.info("Persisted new blueprint version %d for project %d", new_version, project_id)

    except Exception as exc:
        db.rollback()
        logger.error("Failed to persist blueprint for project %d: %s", project_id, exc)


def generate_blueprint(
    project_id: int,
    hackathon_context: HackathonContext,
    project_idea: ProjectIdeaInput,
    team_profile: TeamProfileInput,
    db: Optional[Session] = None,
    idea_id: Optional[int] = None,
) -> ProjectBlueprint:
    """Generate and validate a ProjectBlueprint for a project.

    This is the primary entry point for Module B. The flow is:
    1. Try to generate blueprint via LLM.
    2. If LLM fails/returns invalid JSON, generate fallback blueprint using heuristic.
    3. Run post-processing validation (topological sort, split large tasks, inject setup/submission).
    4. If database session `db` is provided, persist as a new version.
    5. Return the finalized ProjectBlueprint.
    """
    logger.info("Starting blueprint generation process for project %d", project_id)

    # 1. Attempt LLM generation
    blueprint = generate_via_llm(
        hackathon_context=hackathon_context,
        project_idea=project_idea,
        team_profile=team_profile,
    )

    if blueprint is not None:
        logger.info("LLM generation succeeded for project %d", project_id)
    else:
        # 2. Heuristic fallback
        logger.warning("LLM blueprint generation failed for project %d. Using fallback heuristics.", project_id)
        blueprint = generate_heuristic_blueprint(
            hackathon_context=hackathon_context,
            project_idea=project_idea,
            team_profile=team_profile,
        )

    # 3. Post-processing validation & sanitization
    blueprint = validate_and_sanitize_blueprint(blueprint, team_profile)

    # 4. Database persistence
    if db:
        _persist_blueprint(db, project_id, blueprint, idea_id=idea_id)

    return blueprint


__all__ = ["generate_blueprint"]
