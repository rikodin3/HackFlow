"""Workforce task allocation service — the orchestrator for Module C.

Allocates tasks of a project's blueprint to its team members based on skills
and available capacity. Saves allocations to the database and syncs tasks to
the project Kanban board.
"""

from __future__ import annotations

import logging
from typing import Optional, Dict

from sqlalchemy.orm import Session

from src.modules.shared.schemas import (
    TeamProfileInput,
    TeamMemberInput,
    AllocationResult,
    ProjectBlueprint,
)
from src.modules.allocator.optimizer import allocate_heuristic, allocate_via_llm

logger = logging.getLogger(__name__)


def build_team_profile_from_db(db: Session, project_id: int) -> TeamProfileInput:
    """Load team memberships for the project's team and build a TeamProfileInput."""
    from src.web.models import Project, TeamMembership, SkillVectorRecord
    
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise ValueError(f"Project with ID {project_id} not found.")
        
    memberships = (
        db.query(TeamMembership)
        .filter(TeamMembership.team_id == project.team_id, TeamMembership.status == "active")
        .all()
    )
    
    # Check if the hackathon has a time limit (default to 24h allocation if not)
    default_hours = 24.0
    if project.hackathon_url:
        from src.web.models import HackathonContextRecord
        context_record = (
            db.query(HackathonContextRecord)
            .filter_by(hackathon_url=project.hackathon_url.strip().rstrip("/"))
            .first()
        )
        if context_record and context_record.time_limit_hours:
            # A developer usually commits about half the total hackathon hours
            default_hours = round(context_record.time_limit_hours / 2.0, 1)

    member_inputs = []
    for m in memberships:
        user = m.user
        profile = user.profile
        
        name = user.email
        skills = []
        role = m.membership_role or "contributor"
        
        if profile:
            name = profile.display_name or profile.full_name or user.email
            skills = profile.skills or []

        semantic_skills = (
            db.query(SkillVectorRecord)
            .filter_by(user_id=user.id, vector_type="SUB_VECTOR")
            .order_by(SkillVectorRecord.weighted_score.desc())
            .limit(12)
            .all()
        )
        for skill_vector in semantic_skills:
            skills.append(skill_vector.skill_cluster_label)
            if skill_vector.concept:
                skills.append(skill_vector.concept)
            for tool in (skill_vector.extra_metadata or {}).get("tools") or []:
                skills.append(tool)
        skills = sorted(set(s for s in skills if s))
            
        member_inputs.append(TeamMemberInput(
            name=name,
            role=role,
            skills=skills,
            available_hours=default_hours,
        ))
        
    team_name = project.team.name if project.team else f"Team Project {project_id}"
    return TeamProfileInput(
        team_name=team_name,
        members=member_inputs,
    )


def _sync_allocations_to_project_tasks(
    db: Session,
    project_id: int,
    blueprint: ProjectBlueprint,
    allocation: AllocationResult,
) -> None:
    """Sync the allocated tasks to the ProjectTask table for the Kanban board.

    1. Clears existing tasks.
    2. Maps assignee name to user ID (using displays name or email).
    3. Populates ProjectTask table, resolving DependsOn planner IDs to DB primary keys.
    """
    from src.web.models import Project, TeamMembership, ProjectTask
    from src.web.services.activity_service import log_activity
    
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        return
        
    memberships = (
        db.query(TeamMembership)
        .filter(TeamMembership.team_id == project.team_id, TeamMembership.status == "active")
        .all()
    )
    
    # Build maps of name -> user_id and email -> user_id
    name_to_id: Dict[str, int] = {}
    for m in memberships:
        user = m.user
        name_to_id[user.email.lower()] = user.id
        if user.profile:
            profile = user.profile
            if profile.display_name:
                name_to_id[profile.display_name.lower()] = user.id
            if profile.full_name:
                name_to_id[profile.full_name.lower()] = user.id
                
    # 1. Clear old tasks
    db.query(ProjectTask).filter(ProjectTask.project_id == project_id).delete()
    db.flush()
    
    # 2. Build assignments map: task_id -> user_id
    task_assignee: Dict[str, Optional[int]] = {}
    assignment_rationale: Dict[str, str] = {}
    for assign in allocation.assignments:
        assigned_name = assign.assigned_to.lower()
        user_id = name_to_id.get(assigned_name)
        task_assignee[assign.task_id] = user_id
        assignment_rationale[assign.task_id] = assign.rationale
        
    # 3. Insert new tasks
    planner_id_to_db_id: Dict[str, int] = {}
    for order, task in enumerate(blueprint.tasks):
        user_id = task_assignee.get(task.id)
        
        db_task = ProjectTask(
            project_id=project_id,
            planner_task_id=task.id,
            title=task.title,
            description=task.description or "",
            status="TODO",
            assigned_to_user_id=user_id,
            estimated_hours=task.estimated_hours,
            is_mvp=task.is_mvp,
            phase=task.phase,
            sort_order=order,
            depends_on=[], # resolved in the next step
        )
        db.add(db_task)
        db.flush() # Flush to populate db_task.id
        planner_id_to_db_id[task.id] = db_task.id
        
    # 4. Resolve depends_on to database task IDs
    db_tasks = db.query(ProjectTask).filter(ProjectTask.project_id == project_id).all()
    for t in db_tasks:
        # Get original blueprint task to read depends_on planner IDs
        orig_task = next((x for x in blueprint.tasks if x.id == t.planner_task_id), None)
        if orig_task:
            resolved_deps = [
                planner_id_to_db_id[dep_id]
                for dep_id in orig_task.depends_on
                if dep_id in planner_id_to_db_id
            ]
            t.depends_on = resolved_deps
            
    db.commit()
    logger.info("Successfully synced %d blueprint tasks to Kanban board for project %d", len(blueprint.tasks), project_id)


def allocate_tasks(
    project_id: int,
    db: Session,
    team_profile_override: Optional[dict] = None,
    idea_id: Optional[int] = None,
) -> AllocationResult:
    """Allocate tasks for the latest project blueprint.

    This is the primary entry point for Module C. Flow is:
    1. Load latest version of project blueprint.
    2. Load or construct TeamProfileInput.
    3. Run optimizer (try LLM first, fallback to heuristic).
    4. Save allocations, workloads, bottlenecks to blueprint record.
    5. Sync tasks to Kanban board (ProjectTask table).
    6. Return the finalized AllocationResult.
    """
    from src.web.models import ProjectBlueprintRecord, Project
    from src.web.services.activity_service import log_activity
    
    logger.info("Starting task allocation process for project %d", project_id)
    
    # 1. Fetch latest blueprint version
    blueprint_record = (
        db.query(ProjectBlueprintRecord)
        .filter_by(project_id=project_id, idea_id=idea_id)
        .order_by(ProjectBlueprintRecord.version.desc())
        .first()
    )
    if not blueprint_record:
        raise ValueError(f"No project blueprint found for project {project_id}. Generate a blueprint first.")
    print("DEBUG TASK GRAPH:", blueprint_record.task_graph, flush=True)
        
    blueprint = ProjectBlueprint(
        feasibility_score=blueprint_record.feasibility_score,
        feasibility_verdict=blueprint_record.feasibility_verdict,
        verdict_explanation=blueprint_record.verdict_explanation or "",
        time_analysis=blueprint_record.time_analysis or {},
        rule_violations=blueprint_record.rule_violations or [],
        judging_alignment=blueprint_record.judging_alignment or [],
        scope_recommendations=blueprint_record.scope_recommendations or {},
        tasks=blueprint_record.task_graph or [],
        risks=blueprint_record.risks or [],
        warnings=blueprint_record.warnings or [],
    )
    
    # 2. Build or load team profile
    if team_profile_override:
        team_profile = TeamProfileInput.model_validate(team_profile_override)
    else:
        team_profile = build_team_profile_from_db(db, project_id)
        
    # 3. Optimize allocations
    allocation = allocate_via_llm(blueprint.tasks, team_profile)
    if allocation is not None:
        logger.info("Task allocation optimized via LLM for project %d", project_id)
    else:
        # Fallback
        logger.warning("LLM task allocation failed or timed out. Falling back to heuristic allocator.")
        allocation = allocate_heuristic(blueprint.tasks, team_profile)
        
    # 4. Save allocation results into the database blueprint record
    blueprint_record.assignments = [a.model_dump() for a in allocation.assignments]
    blueprint_record.member_workload = [w.model_dump() for w in allocation.member_workload]
    blueprint_record.bottlenecks = [b.model_dump() for b in allocation.bottlenecks]
    blueprint_record.unassignable_tasks = [u.model_dump() for u in allocation.unassignable_tasks]
    from datetime import datetime, timezone
    blueprint_record.updated_at = datetime.now(timezone.utc)
    db.commit()
    
    # 5. Sync to Kanban board
    _sync_allocations_to_project_tasks(db, project_id, blueprint, allocation)
    
    # 6. Log activity
    project = db.query(Project).filter(Project.id == project_id).first()
    team_name = team_profile.team_name or "Team"
    import asyncio
    asyncio.run(log_activity(
        db=db,
        project_id=project_id,
        activity_type="tasks_created",
        actor_user_id=None,
        actor_display_name="System",
        summary=f"Optimized task allocations for '{team_name}' and populated the Kanban board.",
    ))
    
    return allocation


__all__ = ["allocate_tasks"]
