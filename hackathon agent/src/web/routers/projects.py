import logging
import uuid
import json
import re
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import select, func, and_, desc

from src.web.database import get_db
from src.web.auth.router import get_current_user
from src.web.models import User, Team, TeamMembership, Project, ProjectIdea, ProjectTask, ProjectNote, ProjectActivity, GitHubRepoLink, LookingForTeamStatus
from src.web.sync.manager import ws_manager
from src.web.services.activity_service import log_activity
from src.web.schemas import (
    ProjectCreate, ProjectUpdate, ProjectOut, ProjectStatusUpdate,
    IdeaCreate, IdeaVote, IdeaStatusUpdate, IdeaOut,
    TaskCreate, TaskUpdate, TaskMove, TaskReorder, TaskImportFromPlan, TaskOut,
    NotesUpdate, NotesOut, NotesVersionSummary, ActivityOut, ActivityPage,
    MembershipRole, ProjectStatus, TaskStatus, IdeaSource, IdeaStatus, VoteValue,
    ContextExtractRequest, ContextExtractResponse,
    BlueprintGenerateRequest, BlueprintResponse, AllocateRequest, AllocateResponse,
    GuidedIdeaMessage,
    IdeaChangeRequest, IdeaChangeApplyRequest,
)

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Projects Workspace"])
router_v2 = APIRouter(tags=["Projects Workspace V2"])


def utc_now():
    return datetime.now(timezone.utc)


def _idea_out(idea: ProjectIdea) -> IdeaOut:
    """Single serializer so board, lock, and feasibility fields never drift."""
    return IdeaOut(
        id=idea.id, project_id=idea.project_id, title=idea.title,
        description=idea.description, target_users=idea.target_users or [],
        mvp_features=idea.mvp_features or [], source=IdeaSource(idea.source),
        status=IdeaStatus(idea.status), votes=idea.votes or {},
        vote_score=sum(1 if value else -1 for value in (idea.votes or {}).values()),
        metadata=idea.metadata_json or {}, feasibility=idea.feasibility or {},
        is_locked=idea.is_locked, created_by_user_id=idea.created_by_user_id,
        created_at=idea.created_at,
    )


def _run_idea_feasibility(db: Session, project: Project, idea: ProjectIdea) -> dict:
    """Run all feasibility tiers and attach results to the specific idea."""
    from src.web.models import HackathonContextRecord
    from src.modules.shared.schemas import HackathonContext, ProjectIdeaInput
    from src.modules.allocator.service import build_team_profile_from_db
    from src.modules.blueprint_engine.service import generate_blueprint

    context_record = db.query(HackathonContextRecord).filter_by(
        hackathon_url=project.hackathon_url.strip().rstrip("/")
    ).first()
    if not context_record:
        return {"status": "pending", "warnings": ["Hackathon rules are still being extracted."]}
    context = HackathonContext(
        hackathon_name=context_record.hackathon_name or "Unknown", organizer=context_record.organizer or "Unknown",
        url=context_record.hackathon_url, eligibility=context_record.eligibility or {}, deadlines=context_record.deadlines or {},
        submission_deliverables=context_record.submission_deliverables or {}, technology_constraints=context_record.technology_constraints or {},
        judging_criteria=context_record.judging_criteria or [], prizes=context_record.prizes or [],
        time_limit_hours=context_record.time_limit_hours, rules_summary=context_record.rules_summary or "",
        extraction_confidence=context_record.extraction_confidence or 0.0, warnings=context_record.warnings or [],
        raw_scraped_text=context_record.raw_scraped_text or "", scraped_at=context_record.scraped_at.isoformat() if context_record.scraped_at else "",
        source_urls=context_record.source_urls or [],
    )
    payload = ProjectIdeaInput.model_validate({
        "name": idea.title, "one_liner": idea.description or idea.title,
        "problem_statement": idea.description or "", "target_users": idea.target_users or [],
        "core_features": idea.mvp_features or [], **(idea.metadata_json or {}),
    })
    blueprint = generate_blueprint(project.id, context, payload, build_team_profile_from_db(db, project.id), db=db, idea_id=idea.id)
    team_skill_set = {skill.lower() for member in build_team_profile_from_db(db, project.id).members for skill in member.skills}
    required_skills = sorted({skill for task in blueprint.tasks for skill in task.required_skills})
    missing_skills = [skill for skill in required_skills if skill.lower() not in team_skill_set]
    candidates = []
    if missing_skills:
        for status in db.query(LookingForTeamStatus).filter_by(looking_for_team=True).all():
            profile = status.user.profile
            skills = profile.skills if profile else []
            matches = sorted(set(missing_skills) & set(skills or []))
            if matches:
                candidates.append({"user_id": status.user_id, "name": (profile.display_name if profile else None) or status.user.email, "matching_skills": matches})
    return {
        "status": "complete", "rule_scope": [v.model_dump() for v in blueprint.rule_violations],
        "time": blueprint.time_analysis.model_dump(), "team_skill_gaps": missing_skills,
        "external_talent": candidates, "score": blueprint.feasibility_score,
        "verdict": blueprint.feasibility_verdict, "warnings": blueprint.warnings,
    }


def _parse_model_json(content: object) -> dict:
    """Recover a JSON object from models that prepend reasoning or markdown."""
    text = re.sub(r"<think>.*?</think>\s*", "", str(content), flags=re.IGNORECASE | re.DOTALL)
    text = text.replace("```json", "").replace("```", "").strip()
    match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if not match:
        raise ValueError("No JSON object returned")
    return json.loads(match.group(0))


# ─── Access Control Dependencies ───

def get_project_membership(
    project_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
) -> TeamMembership:
    """Verifies that the user has active membership in the project's team."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project workspace not found."
        )
        
    membership = db.query(TeamMembership).filter(
        TeamMembership.team_id == project.team_id,
        TeamMembership.user_id == current_user.id,
        TeamMembership.status == "active"
    ).first()
    
    if not membership:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: You are not an active member of this team."
        )
    return membership


def require_project_role(allowed_roles: List[str]):
    """Helper to restrict routes based on membership role in project team."""
    def dependency(membership: TeamMembership = Depends(get_project_membership)) -> TeamMembership:
        if membership.membership_role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Action requires one of the roles: {', '.join(allowed_roles)}"
            )
        return membership
    return dependency


# ─── Workspace Lifecycle Endpoints ───

@router.post("/teams/{team_id}/projects", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def create_project(
    team_id: int,
    payload: ProjectCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Creates a new Project Workspace for a team. restricted to Team Owner or Contributors."""
    membership = db.query(TeamMembership).filter(
        TeamMembership.team_id == team_id,
        TeamMembership.user_id == current_user.id,
        TeamMembership.status == "active"
    ).first()
    
    if not membership or membership.membership_role not in [MembershipRole.OWNER.value, MembershipRole.CONTRIBUTOR.value]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only team Owner or Contributors can create project workspaces."
        )
        
    if "devpost.com" not in payload.hackathon_url.lower():
        raise HTTPException(status_code=422, detail="A valid official Devpost URL is required for every workspace.")
    try:
        new_project = Project(
            team_id=team_id,
            title=payload.title,
            description=payload.description,
            hackathon_url=payload.hackathon_url,
            hackathon_name=payload.hackathon_name,
            status=ProjectStatus.IDEATING.value,
            submission_deadline=payload.submission_deadline,
            created_by_user_id=current_user.id,
            created_at=utc_now(),
            updated_at=utc_now()
        )
        db.add(new_project)
        db.flush()
        
        # Seed initial ProjectNote (empty version 1)
        initial_note = ProjectNote(
            project_id=new_project.id,
            version=1,
            content="",
            edited_by_user_id=current_user.id,
            created_at=utc_now()
        )
        db.add(initial_note)
        
        db.commit()
        db.refresh(new_project)
        # Workspace context is initialized automatically. A scrape failure creates
        # a degraded cached context instead of blocking the workspace itself.
        from src.modules.context_engine.service import extract_hackathon_context
        context = extract_hackathon_context(new_project.hackathon_url, db=db)
        if context.hackathon_name and context.hackathon_name != "Unknown":
            new_project.hackathon_name = context.hackathon_name
        if not new_project.submission_deadline:
            deadline = getattr(context.deadlines, "submission_deadline", None)
            if deadline:
                try:
                    new_project.submission_deadline = datetime.fromisoformat(deadline.replace("Z", "+00:00"))
                except (TypeError, ValueError):
                    pass
        db.commit()
        
        # Log workspace creation activity
        db_session = db
        # Schedule activity insert in async wrapper log_activity (must run in standard block)
        import asyncio
        asyncio.run(log_activity(
            db=db_session,
            project_id=new_project.id,
            activity_type="project_status_changed",
            actor_user_id=current_user.id,
            actor_display_name=current_user.profile.display_name if current_user.profile else current_user.email,
            summary=f"Project workspace '{new_project.title}' initialized.",
            metadata={"new_status": "IDEATING"},
            broadcast=False
        ))
        
        return ProjectOut(
            id=new_project.id,
            team_id=new_project.team_id,
            title=new_project.title,
            description=new_project.description,
            status=ProjectStatus(new_project.status),
            hackathon_url=new_project.hackathon_url,
            hackathon_name=new_project.hackathon_name,
            submission_deadline=new_project.submission_deadline,
            github_linked=False,
            created_at=new_project.created_at,
            updated_at=new_project.updated_at
        )
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to create project workspace: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create project workspace."
        )


@router.get("/teams/{team_id}/projects", response_model=List[ProjectOut])
def list_team_projects(
    team_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Lists all Project Workspaces for a team. restricted to active team members."""
    membership = db.query(TeamMembership).filter(
        TeamMembership.team_id == team_id,
        TeamMembership.user_id == current_user.id,
        TeamMembership.status == "active"
    ).first()
    
    if not membership:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: You are not an active member of this team."
        )
        
    projects = db.query(Project).filter(Project.team_id == team_id).all()
    
    out = []
    for project in projects:
        github_linked = project.github_link is not None and project.github_link.sync_status == "ACTIVE_SYNC"
        out.append(ProjectOut(
            id=project.id,
            team_id=project.team_id,
            title=project.title,
            description=project.description,
            status=ProjectStatus(project.status),
            hackathon_url=project.hackathon_url,
            hackathon_name=project.hackathon_name,
            submission_deadline=project.submission_deadline,
            github_linked=github_linked,
            created_at=project.created_at,
            updated_at=project.updated_at
        ))
    return out


@router.get("/projects/{project_id}", response_model=ProjectOut)
def get_project(
    project_id: int,
    membership: TeamMembership = Depends(get_project_membership),
    db: Session = Depends(get_db)
):
    """Retrieves full Project Workspace metadata. restricted to active team members."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
        
    github_linked = project.github_link is not None and project.github_link.sync_status == "ACTIVE_SYNC"
    return ProjectOut(
        id=project.id,
        team_id=project.team_id,
        title=project.title,
        description=project.description,
        status=ProjectStatus(project.status),
        hackathon_url=project.hackathon_url,
        hackathon_name=project.hackathon_name,
        submission_deadline=project.submission_deadline,
        github_linked=github_linked,
        created_at=project.created_at,
        updated_at=project.updated_at
    )


@router.patch("/projects/{project_id}", response_model=ProjectOut)
def update_project(
    project_id: int,
    payload: ProjectUpdate,
    membership: TeamMembership = Depends(require_project_role([MembershipRole.OWNER, MembershipRole.CONTRIBUTOR])),
    db: Session = Depends(get_db)
):
    """Updates project title and description. Owner and Contributors only."""
    project = db.query(Project).filter(Project.id == project_id).first()
    
    try:
        if payload.title is not None:
            project.title = payload.title
        if payload.description is not None:
            project.description = payload.description
            
        project.updated_at = utc_now()
        db.commit()
        db.refresh(project)
        
        # Broadcast WS
        import asyncio
        actor_name = membership.user.profile.display_name if membership.user.profile else membership.user.email
        asyncio.run(ws_manager.broadcast(project_id, {
            "type": "project_metadata_updated",
            "event_id": str(uuid.uuid4()),
            "project_id": project_id,
            "actor_user_id": membership.user_id,
            "timestamp": utc_now().isoformat(),
            "payload": {
                "title": project.title,
                "description": project.description,
                "actor_display_name": actor_name
            }
        }))
        
        github_linked = project.github_link is not None and project.github_link.sync_status == "ACTIVE_SYNC"
        return ProjectOut(
            id=project.id,
            team_id=project.team_id,
            title=project.title,
            description=project.description,
            status=ProjectStatus(project.status),
            hackathon_url=project.hackathon_url,
            hackathon_name=project.hackathon_name,
            submission_deadline=project.submission_deadline,
            github_linked=github_linked,
            created_at=project.created_at,
            updated_at=project.updated_at
        )
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to update project workspace: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update project workspace settings."
        )


VALID_TRANSITIONS = {
    "IDEATING": ["PLANNING"],
    "PLANNING": ["BUILDING", "IDEATING"],
    "BUILDING": ["SUBMITTED", "PLANNING"],
    "SUBMITTED": ["BUILDING", "ARCHIVED"],
    "ARCHIVED": []
}

@router.patch("/projects/{project_id}/status", response_model=ProjectOut)
def transition_project_status(
    project_id: int,
    payload: ProjectStatusUpdate,
    membership: TeamMembership = Depends(require_project_role([MembershipRole.OWNER])),
    db: Session = Depends(get_db)
):
    """Transitions project status following state machine constraints. restricted to Owner."""
    project = db.query(Project).filter(Project.id == project_id).first()
    old_status = project.status
    new_status = payload.new_status.value
    
    # State Machine check
    if new_status not in VALID_TRANSITIONS.get(old_status, []):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Transition from {old_status} to {new_status} is not allowed."
        )
        
    # Preconditions check
    if old_status == "IDEATING" and new_status == "PLANNING":
        accepted_ideas = db.query(ProjectIdea).filter(
            ProjectIdea.project_id == project_id,
            ProjectIdea.status == "accepted"
        ).count()
        if accepted_ideas == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="At least one idea must have status 'accepted' before moving to PLANNING."
            )
            
    if old_status == "PLANNING" and new_status == "BUILDING":
        tasks_count = db.query(ProjectTask).filter(ProjectTask.project_id == project_id).count()
        if tasks_count == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="At least one task must exist on the task board before moving to BUILDING."
            )
            
    try:
        project.status = new_status
        project.updated_at = utc_now()
        db.commit()
        
        # Log and broadcast status change activity
        import asyncio
        actor_name = membership.user.profile.display_name if membership.user.profile else membership.user.email
        asyncio.run(log_activity(
            db=db,
            project_id=project_id,
            activity_type="project_status_changed",
            actor_user_id=membership.user_id,
            actor_display_name=actor_name,
            summary=f"Project status changed from {old_status} to {new_status}.",
            metadata={"old_status": old_status, "new_status": new_status}
        ))
        
        github_linked = project.github_link is not None and project.github_link.sync_status == "ACTIVE_SYNC"
        return ProjectOut(
            id=project.id,
            team_id=project.team_id,
            title=project.title,
            description=project.description,
            status=ProjectStatus(project.status),
            hackathon_url=project.hackathon_url,
            hackathon_name=project.hackathon_name,
            submission_deadline=project.submission_deadline,
            github_linked=github_linked,
            created_at=project.created_at,
            updated_at=project.updated_at
        )
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to transition project status: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update project status."
        )


@router.delete("/projects/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    project_id: int,
    membership: TeamMembership = Depends(require_project_role([MembershipRole.OWNER])),
    db: Session = Depends(get_db)
):
    """Deletes Project Workspace. restricted to Owner."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
        
    try:
        db.delete(project)
        db.commit()
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to delete project workspace {project_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete project workspace."
        )


# ─── Ideas Board Endpoints ───

@router.get("/projects/{project_id}/ideas", response_model=List[IdeaOut])
def list_ideas(
    project_id: int,
    membership: TeamMembership = Depends(get_project_membership),
    db: Session = Depends(get_db)
):
    """Lists brainstorming ideas for the project workspace."""
    ideas = db.query(ProjectIdea).filter(ProjectIdea.project_id == project_id).all()
    
    out = []
    for idea in ideas:
        vote_score = sum(1 if v else -1 for v in idea.votes.values())
        out.append(_idea_out(idea))
    return out


@router.post("/projects/{project_id}/ideas", response_model=IdeaOut)
def create_idea(
    project_id: int,
    payload: IdeaCreate,
    membership: TeamMembership = Depends(require_project_role([MembershipRole.OWNER, MembershipRole.CONTRIBUTOR])),
    db: Session = Depends(get_db)
):
    """Creates a new project idea. Owner or Contributors only."""
    try:
        project = db.query(Project).filter(Project.id == project_id).first()
        if not project or not project.hackathon_url:
            raise HTTPException(status_code=400, detail="This workspace has no hackathon rules context.")
        new_idea = ProjectIdea(
            project_id=project_id,
            title=payload.title,
            description=payload.description,
            target_users=payload.target_users,
            mvp_features=payload.mvp_features,
            source=payload.source.value,
            status=IdeaStatus.PROPOSED.value,
            votes={},
            metadata_json=payload.metadata,
            created_by_user_id=membership.user_id,
            created_at=utc_now()
        )
        db.add(new_idea)
        db.commit()
        db.refresh(new_idea)
        new_idea.feasibility = _run_idea_feasibility(db, project, new_idea)
        db.commit()
        
        # Log and broadcast activity
        import asyncio
        actor_name = membership.user.profile.display_name if membership.user.profile else membership.user.email
        asyncio.run(log_activity(
            db=db,
            project_id=project_id,
            activity_type="idea_created",
            actor_user_id=membership.user_id,
            actor_display_name=actor_name,
            summary=f"Idea '{new_idea.title}' was added to the ideas board.",
            metadata={"idea_id": new_idea.id, "title": new_idea.title}
        ))
        
        return _idea_out(new_idea)
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to create idea: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to record project idea."
        )


@router.post("/projects/{project_id}/ideas/{idea_id}/vote", response_model=IdeaOut)
def vote_on_idea(
    project_id: int,
    idea_id: int,
    payload: IdeaVote,
    membership: TeamMembership = Depends(require_project_role([MembershipRole.OWNER, MembershipRole.CONTRIBUTOR])),
    db: Session = Depends(get_db)
):
    """Casts or updates a user vote on a project idea. Owner/Contributors only."""
    # SELECT FOR UPDATE to prevent vote overwrite conflicts
    idea = db.query(ProjectIdea).filter(
        ProjectIdea.id == idea_id,
        ProjectIdea.project_id == project_id
    ).with_for_update().first()
    
    if not idea:
        raise HTTPException(status_code=404, detail="Idea not found")
        
    if idea.is_locked:
        raise HTTPException(status_code=409, detail="This idea has been finalized and is locked.")
    try:
        user_key = str(membership.user_id)
        current_votes = dict(idea.votes)
        
        if payload.vote == VoteValue.NONE:
            current_votes.pop(user_key, None)
        elif payload.vote == VoteValue.UP:
            current_votes[user_key] = True
        elif payload.vote == VoteValue.DOWN:
            current_votes[user_key] = False
            
        # Assign new dictionary to JSONB column to trigger SQLAlchemy update detection
        idea.votes = current_votes
        db.commit()
        db.refresh(idea)
        
        vote_score = sum(1 if v else -1 for v in idea.votes.values())
        
        # Broadcast vote via WebSocket
        import asyncio
        actor_name = membership.user.profile.display_name if membership.user.profile else membership.user.email
        asyncio.run(ws_manager.broadcast(project_id, {
            "type": "idea_voted",
            "event_id": str(uuid.uuid4()),
            "project_id": project_id,
            "actor_user_id": membership.user_id,
            "timestamp": utc_now().isoformat(),
            "payload": {
                "idea_id": idea.id,
                "user_id": membership.user_id,
                "vote": payload.vote.value,
                "vote_score": vote_score,
                "actor_display_name": actor_name
            }
        }))
        
        return IdeaOut(
            id=idea.id,
            project_id=idea.project_id,
            title=idea.title,
            description=idea.description,
            target_users=idea.target_users,
            mvp_features=idea.mvp_features,
            source=IdeaSource(idea.source),
            status=IdeaStatus(idea.status),
            votes=idea.votes,
            vote_score=vote_score,
            created_by_user_id=idea.created_by_user_id,
            created_at=idea.created_at
        )
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to submit vote on idea {idea_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to register vote."
        )


@router.patch("/projects/{project_id}/ideas/{idea_id}/status", response_model=IdeaOut)
def update_idea_status(
    project_id: int,
    idea_id: int,
    payload: IdeaStatusUpdate,
    membership: TeamMembership = Depends(require_project_role([MembershipRole.OWNER, MembershipRole.CONTRIBUTOR])),
    db: Session = Depends(get_db)
):
    """Accepts or Rejects an idea. Accepting an idea copies description metadata to project dashboard."""
    idea = db.query(ProjectIdea).filter(
        ProjectIdea.id == idea_id,
        ProjectIdea.project_id == project_id
    ).first()
    
    if not idea:
        raise HTTPException(status_code=404, detail="Idea not found")
        
    if idea.is_locked:
        raise HTTPException(status_code=409, detail="This idea has been finalized and is locked.")
    try:
        old_status = idea.status
        idea.status = payload.status.value
        
        if payload.status == IdeaStatus.ACCEPTED:
            # Propagate content to project
            project = db.query(Project).filter(Project.id == project_id).first()
            project.description = idea.description
            idea.is_locked = True
            
            # If other accepted ideas exist, we demote them to proposed
            db.query(ProjectIdea).filter(
                ProjectIdea.project_id == project_id,
                ProjectIdea.id != idea_id,
                ProjectIdea.status == "accepted"
            ).update({"status": "rejected", "is_locked": True})
            
        db.commit()
        db.refresh(idea)
        
        # Log and broadcast activity
        import asyncio
        actor_name = membership.user.profile.display_name if membership.user.profile else membership.user.email
        asyncio.run(log_activity(
            db=db,
            project_id=project_id,
            activity_type="idea_status_changed",
            actor_user_id=membership.user_id,
            actor_display_name=actor_name,
            summary=f"Idea '{idea.title}' status changed to {payload.status.value}.",
            metadata={"idea_id": idea.id, "new_status": payload.status.value}
        ))
        
        return _idea_out(idea)
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to update idea status: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update idea status."
        )


@router.delete("/projects/{project_id}/ideas/{idea_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_idea(
    project_id: int,
    idea_id: int,
    membership: TeamMembership = Depends(require_project_role([MembershipRole.OWNER])),
    db: Session = Depends(get_db)
):
    """Deletes an idea. restricted to Owner."""
    idea = db.query(ProjectIdea).filter(
        ProjectIdea.id == idea_id,
        ProjectIdea.project_id == project_id
    ).first()
    
    if not idea:
        raise HTTPException(status_code=404, detail="Idea not found")
        
    try:
        db.delete(idea)
        db.commit()
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to delete idea {idea_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete idea."
        )


# ─── Task Board Endpoints ───

@router.get("/projects/{project_id}/tasks", response_model=List[TaskOut])
def list_tasks(
    project_id: int,
    membership: TeamMembership = Depends(get_project_membership),
    db: Session = Depends(get_db)
):
    """Retrieves all tasks on the project board."""
    tasks = db.query(ProjectTask).filter(ProjectTask.project_id == project_id).order_by(ProjectTask.sort_order).all()
    
    out = []
    for t in tasks:
        assignee_name = None
        if t.assignee and t.assignee.profile:
            assignee_name = t.assignee.profile.display_name
            
        out.append(TaskOut(
            id=t.id,
            project_id=t.project_id,
            planner_task_id=t.planner_task_id,
            title=t.title,
            description=t.description,
            status=TaskStatus(t.status),
            assigned_to_user_id=t.assigned_to_user_id,
            assignee_display_name=assignee_name,
            estimated_hours=t.estimated_hours,
            is_mvp=t.is_mvp,
            phase=t.phase,
            sort_order=t.sort_order,
            depends_on=t.depends_on,
            created_at=t.created_at,
            updated_at=t.updated_at
        ))
    return out


@router.post("/projects/{project_id}/tasks", response_model=TaskOut)
def create_task(
    project_id: int,
    payload: TaskCreate,
    membership: TeamMembership = Depends(require_project_role([MembershipRole.OWNER, MembershipRole.CONTRIBUTOR])),
    db: Session = Depends(get_db)
):
    """Creates a new Kanban task on the project board."""
    # Find next sort_order
    max_order = db.query(func.max(ProjectTask.sort_order)).filter(
        ProjectTask.project_id == project_id,
        ProjectTask.status == TaskStatus.TODO.value
    ).scalar() or 0
    
    # Verify assignee is active team member if specified
    if payload.assigned_to_user_id:
        team = db.query(Project).filter(Project.id == project_id).first()
        valid_member = db.query(TeamMembership).filter(
            TeamMembership.team_id == team.team_id,
            TeamMembership.user_id == payload.assigned_to_user_id,
            TeamMembership.status == "active"
        ).first()
        if not valid_member:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Assignee is not an active member of this team."
            )
            
    try:
        new_task = ProjectTask(
            project_id=project_id,
            title=payload.title,
            description=payload.description,
            status=TaskStatus.TODO.value,
            assigned_to_user_id=payload.assigned_to_user_id,
            estimated_hours=payload.estimated_hours,
            is_mvp=payload.is_mvp,
            phase=payload.phase,
            sort_order=max_order + 1,
            depends_on=payload.depends_on,
            created_at=utc_now(),
            updated_at=utc_now()
        )
        db.add(new_task)
        db.commit()
        db.refresh(new_task)
        
        # Log and broadcast activity
        import asyncio
        actor_name = membership.user.profile.display_name if membership.user.profile else membership.user.email
        asyncio.run(log_activity(
            db=db,
            project_id=project_id,
            activity_type="task_created",
            actor_user_id=membership.user_id,
            actor_display_name=actor_name,
            summary=f"Task '{new_task.title}' was created on the Kanban board.",
            metadata={"task_id": new_task.id, "title": new_task.title}
        ))
        
        assignee_name = None
        if new_task.assignee and new_task.assignee.profile:
            assignee_name = new_task.assignee.profile.display_name
            
        return TaskOut(
            id=new_task.id,
            project_id=new_task.project_id,
            planner_task_id=new_task.planner_task_id,
            title=new_task.title,
            description=new_task.description,
            status=TaskStatus(new_task.status),
            assigned_to_user_id=new_task.assigned_to_user_id,
            assignee_display_name=assignee_name,
            estimated_hours=new_task.estimated_hours,
            is_mvp=new_task.is_mvp,
            phase=new_task.phase,
            sort_order=new_task.sort_order,
            depends_on=new_task.depends_on,
            created_at=new_task.created_at,
            updated_at=new_task.updated_at
        )
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to create project task: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to record task."
        )


@router.patch("/projects/{project_id}/tasks/{task_id}", response_model=TaskOut)
def update_task(
    project_id: int,
    task_id: int,
    payload: TaskUpdate,
    membership: TeamMembership = Depends(require_project_role([MembershipRole.OWNER, MembershipRole.CONTRIBUTOR])),
    db: Session = Depends(get_db)
):
    """Updates general task fields (description, title, assignment)."""
    task = db.query(ProjectTask).filter(
        ProjectTask.id == task_id,
        ProjectTask.project_id == project_id
    ).first()
    
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
        
    # Verify assignee is active team member if specified
    if payload.assigned_to_user_id:
        team = db.query(Project).filter(Project.id == project_id).first()
        valid_member = db.query(TeamMembership).filter(
            TeamMembership.team_id == team.team_id,
            TeamMembership.user_id == payload.assigned_to_user_id,
            TeamMembership.status == "active"
        ).first()
        if not valid_member:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Assignee is not an active member of this team."
            )
            
    try:
        old_assignee_id = task.assigned_to_user_id
        if payload.title is not None:
            task.title = payload.title
        if payload.description is not None:
            task.description = payload.description
        if payload.assigned_to_user_id is not None:
            task.assigned_to_user_id = payload.assigned_to_user_id
        if payload.estimated_hours is not None:
            task.estimated_hours = payload.estimated_hours
        if payload.is_mvp is not None:
            task.is_mvp = payload.is_mvp
            
        task.updated_at = utc_now()
        db.commit()
        db.refresh(task)
        
        # Broadcast assignment change
        import asyncio
        actor_name = membership.user.profile.display_name if membership.user.profile else membership.user.email
        if payload.assigned_to_user_id is not None and payload.assigned_to_user_id != old_assignee_id:
            asyncio.run(ws_manager.broadcast(project_id, {
                "type": "task_assigned",
                "event_id": str(uuid.uuid4()),
                "project_id": project_id,
                "actor_user_id": membership.user_id,
                "timestamp": utc_now().isoformat(),
                "payload": {
                    "task_id": task.id,
                    "old_assignee_id": old_assignee_id,
                    "new_assignee_id": task.assigned_to_user_id,
                    "actor_display_name": actor_name
                }
            }))
            
        assignee_name = None
        if task.assignee and task.assignee.profile:
            assignee_name = task.assignee.profile.display_name
            
        return TaskOut(
            id=task.id,
            project_id=task.project_id,
            planner_task_id=task.planner_task_id,
            title=task.title,
            description=task.description,
            status=TaskStatus(task.status),
            assigned_to_user_id=task.assigned_to_user_id,
            assignee_display_name=assignee_name,
            estimated_hours=task.estimated_hours,
            is_mvp=task.is_mvp,
            phase=task.phase,
            sort_order=task.sort_order,
            depends_on=task.depends_on,
            created_at=task.created_at,
            updated_at=task.updated_at
        )
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to update project task: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update task settings"
        )


@router.patch("/projects/{project_id}/tasks/{task_id}/move", response_model=TaskOut)
def move_task(
    project_id: int,
    task_id: int,
    payload: TaskMove,
    membership: TeamMembership = Depends(require_project_role([MembershipRole.OWNER, MembershipRole.CONTRIBUTOR])),
    db: Session = Depends(get_db)
):
    """Updates a task status (column move). Fires WebSocket sync alerts."""
    task = db.query(ProjectTask).filter(
        ProjectTask.id == task_id,
        ProjectTask.project_id == project_id
    ).first()
    
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
        
    old_status = task.status
    new_status = payload.new_status.value
    if old_status == new_status:
        # No move needed
        assignee_name = task.assignee.profile.display_name if task.assignee and task.assignee.profile else None
        return TaskOut(
            id=task.id,
            project_id=task.project_id,
            planner_task_id=task.planner_task_id,
            title=task.title,
            description=task.description,
            status=TaskStatus(task.status),
            assigned_to_user_id=task.assigned_to_user_id,
            assignee_display_name=assignee_name,
            estimated_hours=task.estimated_hours,
            is_mvp=task.is_mvp,
            phase=task.phase,
            sort_order=task.sort_order,
            depends_on=task.depends_on,
            created_at=task.created_at,
            updated_at=task.updated_at
        )
        
    try:
        # Move task to bottom of the column
        max_order = db.query(func.max(ProjectTask.sort_order)).filter(
            ProjectTask.project_id == project_id,
            ProjectTask.status == new_status
        ).scalar() or 0
        
        task.status = new_status
        task.sort_order = max_order + 1
        task.updated_at = utc_now()
        db.commit()
        db.refresh(task)
        
        # Log and broadcast move
        import asyncio
        actor_name = membership.user.profile.display_name if membership.user.profile else membership.user.email
        asyncio.run(log_activity(
            db=db,
            project_id=project_id,
            activity_type="task_moved",
            actor_user_id=membership.user_id,
            actor_display_name=actor_name,
            summary=f"Task '{task.title}' moved to {new_status}.",
            metadata={"task_id": task.id, "old_status": old_status, "new_status": new_status}
        ))
        
        # Smart correlation trigger: check project building submission suggestions
        if new_status == "DONE":
            # Count mvp tasks remaining
            remaining_mvp = db.query(ProjectTask).filter(
                ProjectTask.project_id == project_id,
                ProjectTask.is_mvp == True,
                ProjectTask.status != "DONE"
            ).count()
            if remaining_mvp == 0:
                project = db.query(Project).filter(Project.id == project_id).first()
                if project.status == "BUILDING":
                    # Suggest transition
                    asyncio.run(ws_manager.broadcast(project_id, {
                        "type": "project_build_complete_suggestion",
                        "event_id": str(uuid.uuid4()),
                        "project_id": project_id,
                        "actor_user_id": None,
                        "timestamp": utc_now().isoformat(),
                        "payload": {"message": "All MVP tasks are completed. You can mark this submission as SUBMITTED."}
                    }))
                    
        assignee_name = None
        if task.assignee and task.assignee.profile:
            assignee_name = task.assignee.profile.display_name
            
        return TaskOut(
            id=task.id,
            project_id=task.project_id,
            planner_task_id=task.planner_task_id,
            title=task.title,
            description=task.description,
            status=TaskStatus(task.status),
            assigned_to_user_id=task.assigned_to_user_id,
            assignee_display_name=assignee_name,
            estimated_hours=task.estimated_hours,
            is_mvp=task.is_mvp,
            phase=task.phase,
            sort_order=task.sort_order,
            depends_on=task.depends_on,
            created_at=task.created_at,
            updated_at=task.updated_at
        )
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to move task {task_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to move task."
        )


@router.delete("/projects/{project_id}/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(
    project_id: int,
    task_id: int,
    membership: TeamMembership = Depends(require_project_role([MembershipRole.OWNER])),
    db: Session = Depends(get_db)
):
    """Deletes a task from the board. Owner restricted."""
    task = db.query(ProjectTask).filter(
        ProjectTask.id == task_id,
        ProjectTask.project_id == project_id
    ).first()
    
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
        
    try:
        db.delete(task)
        db.commit()
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to delete task {task_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete task."
        )


@router.patch("/projects/{project_id}/tasks/reorder", status_code=status.HTTP_204_NO_CONTENT)
def reorder_tasks(
    project_id: int,
    payload: TaskReorder,
    membership: TeamMembership = Depends(require_project_role([MembershipRole.OWNER, MembershipRole.CONTRIBUTOR])),
    db: Session = Depends(get_db)
):
    """Batch updates task sort orders and columns. Optimizes drag and drop loops."""
    try:
        for item in payload.task_orders:
            task_id = item["task_id"]
            sort_order = item["sort_order"]
            status_val = item["status"]
            
            db.query(ProjectTask).filter(
                ProjectTask.id == task_id,
                ProjectTask.project_id == project_id
            ).update({
                "sort_order": sort_order,
                "status": status_val,
                "updated_at": utc_now()
            })
        db.commit()
        
        # Broadcast batch reorder
        import asyncio
        actor_name = membership.user.profile.display_name if membership.user.profile else membership.user.email
        asyncio.run(ws_manager.broadcast(project_id, {
            "type": "tasks_reordered",
            "event_id": str(uuid.uuid4()),
            "project_id": project_id,
            "actor_user_id": membership.user_id,
            "timestamp": utc_now().isoformat(),
            "payload": {
                "actor_display_name": actor_name
            }
        }))
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to reorder tasks in project {project_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update reordered tasks."
        )


@router.post("/projects/{project_id}/tasks/import-plan", status_code=status.HTTP_204_NO_CONTENT)
def import_plan_tasks(
    project_id: int,
    payload: TaskImportFromPlan,
    membership: TeamMembership = Depends(require_project_role([MembershipRole.OWNER, MembershipRole.CONTRIBUTOR])),
    db: Session = Depends(get_db)
):
    """Imports PlannerOutput tasks and maps assignments based on emails/roles."""
    project = db.query(Project).filter(Project.id == project_id).first()
    team_members = db.query(TeamMembership).filter(
        TeamMembership.team_id == project.team_id,
        TeamMembership.status == "active"
    ).all()
    
    # Map from role/email in PlannerOutput to user ID in team
    member_email_map = {m.user.email.lower(): m.user.id for m in team_members}
    member_role_map = {}
    for m in team_members:
        # Build skills / domain descriptions to map
        profile = m.user.profile
        if profile:
            for skill in profile.skills:
                member_role_map[skill.lower()] = m.user.id
                
    try:
        # 1. Clear old tasks if any exist
        db.query(ProjectTask).filter(ProjectTask.project_id == project_id).delete()
        
        # 2. Iterate and build task list
        planner_id_to_db_task = {}
        for order, task_data in enumerate(payload.tasks):
            t_id = task_data.get("id")
            title = task_data.get("title", "Untitled Task")
            desc_val = task_data.get("description", "")
            est_hrs = task_data.get("estimated_hours", 2.0)
            is_mvp = task_data.get("is_mvp", True)
            phase = task_data.get("phase", "General")
            
            # Find assignment
            assignee_id = None
            # Find in payload assignments list
            for a in payload.assignments:
                if a.get("task_id") == t_id:
                    assignee_key = a.get("user_id") or a.get("assignee") or ""
                    # Check email match
                    if assignee_key.lower() in member_email_map:
                        assignee_id = member_email_map[assignee_key.lower()]
                    else:
                        # Check skills match
                        for skill in member_role_map:
                            if skill in assignee_key.lower():
                                assignee_id = member_role_map[skill]
                                break
                    break
                    
            db_task = ProjectTask(
                project_id=project_id,
                planner_task_id=t_id,
                title=title,
                description=desc_val,
                status=TaskStatus.TODO.value,
                assigned_to_user_id=assignee_id,
                estimated_hours=float(est_hrs) if est_hrs else None,
                is_mvp=is_mvp,
                phase=phase,
                sort_order=order,
                depends_on=[],
                created_at=utc_now(),
                updated_at=utc_now()
            )
            db.add(db_task)
            db.flush()
            planner_id_to_db_task[t_id] = db_task.id
            
        # 3. Resolve dependencies if specified
        db_tasks = db.query(ProjectTask).filter(ProjectTask.project_id == project_id).all()
        for t in db_tasks:
            # Match dependencies
            planner_deps = []
            for raw_t in payload.tasks:
                if raw_t.get("id") == t.planner_task_id:
                    planner_deps = raw_t.get("depends_on", [])
                    break
            resolved_deps = [planner_id_to_db_task[p_dep_id] for p_dep_id in planner_deps if p_dep_id in planner_id_to_db_task]
            t.depends_on = resolved_deps
            
        db.commit()
        
        # Log and broadcast bulk import
        import asyncio
        actor_name = membership.user.profile.display_name if membership.user.profile else membership.user.email
        asyncio.run(log_activity(
            db=db,
            project_id=project_id,
            activity_type="tasks_created",
            actor_user_id=membership.user_id,
            actor_display_name=actor_name,
            summary=f"Imported plan containing {len(payload.tasks)} tasks to the Kanban board.",
            metadata={"count": len(payload.tasks)}
        ))
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to import planner tasks to project {project_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to import tasks from planner output."
        )


# ─── Collaborative Notes Board Endpoints ───

@router.get("/projects/{project_id}/notes", response_model=NotesOut)
def get_notes(
    project_id: int,
    membership: TeamMembership = Depends(get_project_membership),
    db: Session = Depends(get_db)
):
    """Retrieves the latest version of project workspace notes."""
    latest_note = db.query(ProjectNote).filter(
        ProjectNote.project_id == project_id
    ).order_by(desc(ProjectNote.version)).first()
    
    if not latest_note:
        # Create default version 1 notes record
        latest_note = ProjectNote(
            project_id=project_id,
            version=1,
            content="",
            edited_by_user_id=membership.user_id,
            created_at=utc_now()
        )
        db.add(latest_note)
        db.commit()
        db.refresh(latest_note)
        
    editor_name = None
    if latest_note.edited_by_user_id:
        editor = db.query(User).filter(User.id == latest_note.edited_by_user_id).first()
        if editor and editor.profile:
            editor_name = editor.profile.display_name
            
    return NotesOut(
        project_id=latest_note.project_id,
        version=latest_note.version,
        content=latest_note.content,
        edited_by_user_id=latest_note.edited_by_user_id,
        edited_by_display_name=editor_name,
        created_at=latest_note.created_at
    )


@router.get("/projects/{project_id}/notes/history", response_model=List[NotesVersionSummary])
def get_notes_history(
    project_id: int,
    membership: TeamMembership = Depends(get_project_membership),
    db: Session = Depends(get_db)
):
    """Lists history of note versions (last 20)."""
    notes = db.query(ProjectNote).filter(
        ProjectNote.project_id == project_id
    ).order_by(desc(ProjectNote.version)).limit(20).all()
    
    out = []
    for note in notes:
        editor_name = None
        if note.edited_by_user_id:
            editor = db.query(User).filter(User.id == note.edited_by_user_id).first()
            if editor and editor.profile:
                editor_name = editor.profile.display_name
                
        preview = note.content[:200]
        out.append(NotesVersionSummary(
            version=note.version,
            edited_by_display_name=editor_name,
            created_at=note.created_at,
            preview=preview
        ))
    return out


@router.patch("/projects/{project_id}/notes", response_model=NotesOut)
def update_notes(
    project_id: int,
    payload: NotesUpdate,
    membership: TeamMembership = Depends(require_project_role([MembershipRole.OWNER, MembershipRole.CONTRIBUTOR])),
    db: Session = Depends(get_db)
):
    """Updates team notes using optimistic concurrency lock controls."""
    # lock notes to fetch latest version safely
    latest_note = db.query(ProjectNote).filter(
        ProjectNote.project_id == project_id
    ).order_by(desc(ProjectNote.version)).with_for_update().first()
    
    if not latest_note:
        raise HTTPException(status_code=404, detail="Notes document not found.")
        
    if latest_note.version != payload.expected_version:
        # Conflict detected! Return newer version data
        editor_name = None
        if latest_note.edited_by_user_id:
            editor = db.query(User).filter(User.id == latest_note.edited_by_user_id).first()
            if editor and editor.profile:
                editor_name = editor.profile.display_name
                
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": "Out of sync notes version conflict detected.",
                "latest_version": latest_note.version,
                "current_content": latest_note.content,
                "edited_by": editor_name,
            }
        )
        
    try:
        # Create a new version
        new_note = ProjectNote(
            project_id=project_id,
            version=latest_note.version + 1,
            content=payload.content,
            edited_by_user_id=membership.user_id,
            created_at=utc_now()
        )
        db.add(new_note)
        db.commit()
        db.refresh(new_note)
        
        # Broadcast notes saved
        import asyncio
        actor_name = membership.user.profile.display_name if membership.user.profile else membership.user.email
        asyncio.run(ws_manager.broadcast(project_id, {
            "type": "notes_updated",
            "event_id": str(uuid.uuid4()),
            "project_id": project_id,
            "actor_user_id": membership.user_id,
            "timestamp": utc_now().isoformat(),
            "payload": {
                "new_version_id": new_note.version,
                "preview_text": new_note.content[:200],
                "actor_display_name": actor_name
            }
        }))
        
        return NotesOut(
            project_id=new_note.project_id,
            version=new_note.version,
            content=new_note.content,
            edited_by_user_id=new_note.edited_by_user_id,
            edited_by_display_name=actor_name,
            created_at=new_note.created_at
        )
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to save project notes: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update notes."
        )


# ─── Paginated Activity feed Endpoint ───

@router.get("/projects/{project_id}/activities", response_model=ActivityPage)
def get_activity_feed(
    project_id: int,
    limit: int = Query(50, ge=1, le=100),
    before: Optional[int] = None,
    membership: TeamMembership = Depends(get_project_membership),
    db: Session = Depends(get_db)
):
    """Retrieves activities for the workspace using cursor-based pagination."""
    query = db.query(ProjectActivity).filter(ProjectActivity.project_id == project_id)
    if before:
        query = query.filter(ProjectActivity.id < before)
        
    activities = query.order_by(desc(ProjectActivity.id)).limit(limit + 1).all()
    
    has_more = len(activities) > limit
    items = activities[:limit]
    
    next_cursor = None
    if items:
        next_cursor = items[-1].id
        
    items_out = []
    for a in items:
        actor_name = a.actor_display_name
        if not actor_name and a.actor_user_id:
            user = db.query(User).filter(User.id == a.actor_user_id).first()
            if user and user.profile:
                actor_name = user.profile.display_name
                
        items_out.append(ActivityOut(
            id=a.id,
            project_id=a.project_id,
            activity_type=a.activity_type,
            actor_user_id=a.actor_user_id,
            actor_display_name=actor_name or a.actor_display_name,
            summary=a.summary,
            metadata=a.extra_metadata,
            created_at=a.created_at
        ))
        
    return ActivityPage(
        items=items_out,
        has_more=has_more,
        next_cursor=next_cursor if has_more else None
    )


# =============================================================================
# HackFlow v2 — Context Extraction Endpoints (Module A)
# =============================================================================


@router_v2.post("/api/v2/projects/{project_id}/context")
def extract_project_context(
    project_id: int,
    body: ContextExtractRequest,
    membership: TeamMembership = Depends(get_project_membership),
    db: Session = Depends(get_db)
):
    """Extract structured hackathon context from a URL and attach it to the project.

    This endpoint invokes Module A: the Smart Scraper & Context Engine.
    It crawls the hackathon's rules page, extracts structured constraints
    via LLM, and persists the result.

    The endpoint never returns a 500. On scrape/LLM failure, it returns
    a degraded context with warnings and extraction_confidence=0.0.
    """
    from src.modules.context_engine.service import extract_hackathon_context
    from src.web.models import HackathonContextRecord

    url = body.hackathon_url.strip().rstrip("/")
    if not url:
        raise HTTPException(status_code=400, detail="hackathon_url is required")

    # Run the context extraction pipeline
    context = extract_hackathon_context(
        hackathon_url=url,
        db=db,
        force_rescrape=body.force_rescrape,
    )

    # Link the hackathon context to the project
    project = db.query(Project).filter(Project.id == project_id).first()
    if project:
        # Update the project's hackathon URL if not set
        if not project.hackathon_url:
            project.hackathon_url = url
        if context.hackathon_name and context.hackathon_name != "Unknown":
            project.hackathon_name = context.hackathon_name
        db.commit()

    # Log activity
    import asyncio
    actor_name = membership.user.profile.display_name if (membership.user and membership.user.profile) else (membership.user.email if membership.user else "System")
    asyncio.run(log_activity(
        db=db,
        project_id=project_id,
        activity_type="context_extracted",
        actor_user_id=membership.user_id,
        actor_display_name=actor_name,
        summary=f"Extracted hackathon context from {url} (confidence: {context.extraction_confidence:.0%})",
    ))

    return ContextExtractResponse(
        hackathon_name=context.hackathon_name,
        organizer=context.organizer,
        url=context.url,
        eligibility=context.eligibility.model_dump(),
        deadlines=context.deadlines.model_dump(),
        submission_deliverables=context.submission_deliverables.model_dump(),
        technology_constraints=context.technology_constraints.model_dump(),
        judging_criteria=[c.model_dump() for c in context.judging_criteria],
        prizes=[p.model_dump() for p in context.prizes],
        time_limit_hours=context.time_limit_hours,
        rules_summary=context.rules_summary,
        extraction_confidence=context.extraction_confidence,
        warnings=context.warnings,
        source_urls=context.source_urls,
        scraped_at=context.scraped_at,
    )


@router_v2.get("/api/v2/projects/{project_id}/context")
def get_project_context(
    project_id: int,
    membership: TeamMembership = Depends(get_project_membership),
    db: Session = Depends(get_db)
):
    """Get the cached hackathon context for a project.

    Returns 404 if no context has been extracted yet.
    """
    from src.web.models import HackathonContextRecord

    project = db.query(Project).filter(Project.id == project_id).first()
    if not project or not project.hackathon_url:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No hackathon context found. Use POST to extract context first."
        )

    record = (
        db.query(HackathonContextRecord)
        .filter_by(hackathon_url=project.hackathon_url.strip().rstrip("/"))
        .first()
    )
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No hackathon context found for this project's URL."
        )

    return ContextExtractResponse(
        hackathon_name=record.hackathon_name or "Unknown",
        organizer=record.organizer or "Unknown",
        url=record.hackathon_url,
        eligibility=record.eligibility or {},
        deadlines=record.deadlines or {},
        submission_deliverables=record.submission_deliverables or {},
        technology_constraints=record.technology_constraints or {},
        judging_criteria=record.judging_criteria or [],
        prizes=record.prizes or [],
        time_limit_hours=record.time_limit_hours,
        rules_summary=record.rules_summary or "",
        extraction_confidence=record.extraction_confidence or 0.0,
        warnings=record.warnings or [],
        source_urls=record.source_urls or [],
        scraped_at=record.scraped_at.isoformat() if record.scraped_at else "",
    )


@router_v2.post("/api/v2/projects/{project_id}/ideas/guided")
def guided_idea_proposal(
    project_id: int,
    body: GuidedIdeaMessage,
    membership: TeamMembership = Depends(get_project_membership),
    db: Session = Depends(get_db),
):
    """Turn an ideation interview response into a structured board proposal."""
    if not db.query(Project).filter_by(id=project_id).first():
        raise HTTPException(status_code=404, detail="Workspace not found")
    prompt = ("You are a senior hackathon product strategist. Turn the interview response into a detailed, "
              "implementation-ready idea proposal. Expand the user's intent; do not copy it verbatim. The description "
              "must explain the problem, proposed solution, user journey, technical approach, and differentiator in 2-4 paragraphs. "
              "Include 3-6 concrete MVP features and useful metadata such as technical_requirements, risks, and success_metrics. "
              "Return ONLY one valid JSON object with exactly: title, description, target_users (array), mvp_features (array), metadata (object). "
              f"Interview response: {body.message}")
    try:
        from src.modules.shared.llm_client import get_groq_client
        from langchain_core.messages import HumanMessage
        raw = get_groq_client().invoke([HumanMessage(content=prompt)]).content
        proposal = _parse_model_json(raw)
    except Exception as exc:
        logger.warning("Guided ideation proposal generation failed: %s", exc)
        raise HTTPException(status_code=502, detail="The ideation agent could not produce a structured proposal. Please try again.")
    return proposal


@router_v2.post("/api/v2/projects/{project_id}/ideas/{idea_id}/changes")
def propose_idea_change(
    project_id: int, idea_id: int, body: IdeaChangeRequest,
    membership: TeamMembership = Depends(require_project_role([MembershipRole.OWNER, MembershipRole.CONTRIBUTOR])),
    db: Session = Depends(get_db),
):
    """Create a reviewable edit proposal; this endpoint never mutates the idea."""
    idea = db.query(ProjectIdea).filter_by(id=idea_id, project_id=project_id).first()
    if not idea:
        raise HTTPException(status_code=404, detail="Idea not found")
    if idea.is_locked:
        raise HTTPException(status_code=409, detail="Finalized ideas cannot be changed")
    current = {"title": idea.title, "description": idea.description or "", "target_users": idea.target_users or [], "mvp_features": idea.mvp_features or [], "metadata": idea.metadata_json or {}}
    try:
        from langchain_core.messages import HumanMessage
        from src.modules.shared.llm_client import get_groq_client
        prompt = ("You are editing a hackathon idea. Interpret the user's requested change precisely and return the COMPLETE revised idea, "
                  "not an explanation and not a patch note. Preserve fields the user did not ask to change. "
                  "If asked to remove an MVP feature, it must no longer appear in mvp_features. If asked to change scope, update the relevant fields coherently. "
                  "Return ONLY one valid JSON object with exactly title, description, target_users (array), mvp_features (array), metadata (object). "
                  f"Current idea: {json.dumps(current)}. Requested change: {body.message}")
        proposal = _parse_model_json(get_groq_client().invoke([HumanMessage(content=prompt)]).content)
    except Exception as exc:
        logger.warning("Idea change proposal generation failed: %s", exc)
        raise HTTPException(status_code=502, detail="The assistant could not produce a valid change proposal. Please try again.")
    proposal = {key: proposal.get(key, value) for key, value in current.items()}
    changes = [{"field": key, "before": current[key], "after": proposal[key]} for key in current if proposal[key] != current[key]]
    return {"proposal": proposal, "changes": changes}


@router_v2.post("/api/v2/projects/{project_id}/ideas/{idea_id}/changes/apply", response_model=IdeaOut)
def apply_idea_change(
    project_id: int, idea_id: int, body: IdeaChangeApplyRequest,
    membership: TeamMembership = Depends(require_project_role([MembershipRole.OWNER, MembershipRole.CONTRIBUTOR])),
    db: Session = Depends(get_db),
):
    """Apply an explicitly accepted assistant proposal and refresh feasibility."""
    idea = db.query(ProjectIdea).filter_by(id=idea_id, project_id=project_id).first()
    project = db.query(Project).filter_by(id=project_id).first()
    if not idea or not project:
        raise HTTPException(status_code=404, detail="Idea not found")
    if idea.is_locked:
        raise HTTPException(status_code=409, detail="Finalized ideas cannot be changed")
    proposal = body.proposal
    idea.title = proposal.get("title", idea.title)
    idea.description = proposal.get("description", idea.description)
    idea.target_users = proposal.get("target_users", idea.target_users)
    idea.mvp_features = proposal.get("mvp_features", idea.mvp_features)
    idea.metadata_json = proposal.get("metadata", idea.metadata_json)
    db.flush()
    idea.feasibility = _run_idea_feasibility(db, project, idea)
    db.commit(); db.refresh(idea)
    return _idea_out(idea)


# =============================================================================
# HackFlow v2 — Project Blueprint & Allocation Endpoints (Modules B & C)
# =============================================================================


@router_v2.post("/api/v2/projects/{project_id}/blueprint")
def generate_project_blueprint_endpoint(
    project_id: int,
    body: BlueprintGenerateRequest,
    membership: TeamMembership = Depends(get_project_membership),
    db: Session = Depends(get_db)
):
    """Generate a feasibility analysis and dependency-ordered task blueprint.

    Invokes Module B: Feasibility & Deterministic Blueprint Engine.
    Requires that the hackathon context has been extracted first.
    """
    from src.web.models import HackathonContextRecord, Project
    from src.modules.shared.schemas import HackathonContext, ProjectIdeaInput, TeamProfileInput
    from src.modules.blueprint_engine.service import generate_blueprint
    from src.modules.allocator.service import build_team_profile_from_db

    project = db.query(Project).filter(Project.id == project_id).first()
    if not project or not project.hackathon_url:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No hackathon URL associated with this project. Extract hackathon context first."
        )

    # 1. Fetch cached context
    context_record = (
        db.query(HackathonContextRecord)
        .filter_by(hackathon_url=project.hackathon_url.strip().rstrip("/"))
        .first()
    )
    if not context_record:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No hackathon context has been extracted for this project. Run POST context first."
        )

    hackathon_context = HackathonContext(
        hackathon_name=context_record.hackathon_name or "Unknown",
        organizer=context_record.organizer or "Unknown",
        url=context_record.hackathon_url,
        eligibility=context_record.eligibility or {},
        deadlines=context_record.deadlines or {},
        submission_deliverables=context_record.submission_deliverables or {},
        technology_constraints=context_record.technology_constraints or {},
        judging_criteria=context_record.judging_criteria or [],
        prizes=context_record.prizes or [],
        time_limit_hours=context_record.time_limit_hours,
        rules_summary=context_record.rules_summary or "",
        extraction_confidence=context_record.extraction_confidence or 0.0,
        warnings=context_record.warnings or [],
        raw_scraped_text=context_record.raw_scraped_text or "",
        scraped_at=context_record.scraped_at.isoformat() if context_record.scraped_at else "",
        source_urls=context_record.source_urls or [],
    )

    # 2. Parse ProjectIdeaInput
    try:
        project_idea = ProjectIdeaInput.model_validate(body.project_idea)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid project_idea schema: {exc}"
        )

    # 3. Resolve TeamProfileInput
    if body.team_profile:
        try:
            team_profile = TeamProfileInput.model_validate(body.team_profile)
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Invalid team_profile schema: {exc}"
            )
    else:
        team_profile = build_team_profile_from_db(db, project_id)

    # 4. Generate the blueprint
    blueprint = generate_blueprint(
        project_id=project_id,
        hackathon_context=hackathon_context,
        project_idea=project_idea,
        team_profile=team_profile,
        db=db,
    )

    # Log activity
    import asyncio
    actor_name = membership.user.profile.display_name if (membership.user and membership.user.profile) else (membership.user.email if membership.user else "System")
    asyncio.run(log_activity(
        db=db,
        project_id=project_id,
        activity_type="project_status_changed", # nearest appropriate pre-existing activity type
        actor_user_id=membership.user_id,
        actor_display_name=actor_name,
        summary=f"Generated Project Blueprint (feasibility verdict: {blueprint.feasibility_verdict})",
    ))

    return BlueprintResponse(
        feasibility_score=blueprint.feasibility_score,
        feasibility_verdict=blueprint.feasibility_verdict,
        verdict_explanation=blueprint.verdict_explanation,
        time_analysis=blueprint.time_analysis.model_dump(),
        rule_violations=[v.model_dump() for v in blueprint.rule_violations],
        judging_alignment=[a.model_dump() for a in blueprint.judging_alignment],
        scope_recommendations=blueprint.scope_recommendations.model_dump(),
        tasks=[t.model_dump() for t in blueprint.tasks],
        risks=[r.model_dump() for r in blueprint.risks],
        warnings=blueprint.warnings,
    )


@router_v2.get("/api/v2/projects/{project_id}/blueprint")
def get_project_blueprint_endpoint(
    project_id: int,
    membership: TeamMembership = Depends(get_project_membership),
    db: Session = Depends(get_db)
):
    """Retrieve the latest cached project blueprint feasibility analysis and task graph."""
    from src.web.models import ProjectBlueprintRecord

    record = (
        db.query(ProjectBlueprintRecord)
        .filter_by(project_id=project_id)
        .order_by(ProjectBlueprintRecord.version.desc())
        .first()
    )
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No blueprint has been generated for this project yet. Use POST blueprint first."
        )

    return BlueprintResponse(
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
        version=record.version,
    )


@router_v2.post("/api/v2/projects/{project_id}/allocate")
def allocate_project_tasks_endpoint(
    project_id: int,
    body: AllocateRequest,
    membership: TeamMembership = Depends(get_project_membership),
    db: Session = Depends(get_db)
):
    """Allocate the task graph to team members and sync tasks to the Kanban board.

    Invokes Module C: Intelligent Skill-Based Workforce Allocator.
    Populates team workload allocations and updates the Kanban task board automatically.
    """
    from src.modules.allocator.service import allocate_tasks
    from src.web.models import ProjectIdea

    winner = db.query(ProjectIdea).filter_by(project_id=project_id, status="accepted", is_locked=True).first()
    if not winner:
        raise HTTPException(status_code=400, detail="Finalize an idea before allocating tasks.")

    # Perform allocation and sync to ProjectTask database table
    try:
        allocation = allocate_tasks(
            project_id=project_id,
            db=db,
            team_profile_override=body.team_profile,
            idea_id=winner.id,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc)
        )

    return AllocateResponse(
        assignments=[a.model_dump() for a in allocation.assignments],
        member_workload=[w.model_dump() for w in allocation.member_workload],
        bottlenecks=[b.model_dump() for b in allocation.bottlenecks],
        unassignable_tasks=[u.model_dump() for u in allocation.unassignable_tasks],
    )
