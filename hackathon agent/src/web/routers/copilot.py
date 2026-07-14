"""FastAPI router for the HackFlow Project Copilot (Module D).

Provides endpoints for stateful conversational assistance, historical logging,
and session management.
"""

from __future__ import annotations

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from src.web.database import get_db
from src.web.auth.router import get_current_user
from src.web.models import User, TeamMembership, ChatSessionModel, ChatMessageModel
from src.web.routers.projects import get_project_membership
from src.web.schemas import (
    CopilotChatRequest,
    CopilotChatResponse,
    ChatHistoryResponse,
)
from src.modules.copilot.service import copilot_chat

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Project Copilot"])


@router.post("/api/v2/projects/{project_id}/chat", response_model=CopilotChatResponse)
def copilot_chat_endpoint(
    project_id: int,
    body: CopilotChatRequest,
    membership: TeamMembership = Depends(get_project_membership),
    db: Session = Depends(get_db),
):
    """Interact with the stateful HackFlow Project Copilot.

    Injects rules, blueprint constraints, and team allocations automatically.
    Warns in real-time about rule violations or capacity constraints.
    """
    try:
        response = copilot_chat(
            project_id=project_id,
            user_id=membership.user_id,
            message=body.message,
            session_id=body.session_id,
            db=db,
        )
        return CopilotChatResponse(
            message=response.message,
            contains_rule_violation=response.contains_rule_violation,
            session_id=response.session_id,
        )
    except Exception as exc:
        logger.error("Copilot chat endpoint error: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred in the copilot service: {exc}"
        )


@router.post("/api/v2/projects/{project_id}/ideas/{idea_id}/chat", response_model=CopilotChatResponse)
def idea_copilot_chat_endpoint(
    project_id: int,
    idea_id: int,
    body: CopilotChatRequest,
    membership: TeamMembership = Depends(get_project_membership),
    db: Session = Depends(get_db),
):
    """Chat with a single idea assistant, grounded in its idea and workspace rules."""
    from src.web.models import ProjectIdea
    if not db.query(ProjectIdea).filter_by(id=idea_id, project_id=project_id).first():
        raise HTTPException(status_code=404, detail="Idea not found")
    response = copilot_chat(project_id, membership.user_id, body.message, body.session_id, db, idea_id=idea_id)
    return CopilotChatResponse(
        message=response.message,
        contains_rule_violation=response.contains_rule_violation,
        session_id=response.session_id,
    )


@router.get("/api/v2/projects/{project_id}/chat/history", response_model=ChatHistoryResponse)
def get_chat_history_endpoint(
    project_id: int,
    session_id: str,
    membership: TeamMembership = Depends(get_project_membership),
    db: Session = Depends(get_db),
):
    """Retrieve all historical messages for a specific copilot chat session."""
    session = (
        db.query(ChatSessionModel)
        .filter_by(id=session_id, project_id=project_id)
        .first()
    )
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Chat session {session_id} not found for project {project_id}."
        )

    messages = (
        db.query(ChatMessageModel)
        .filter_by(session_id=session_id)
        .order_by(ChatMessageModel.created_at.asc())
        .all()
    )

    history_list = []
    for msg in messages:
        history_list.append({
            "role": msg.role,
            "content": msg.content,
            "contains_violation": msg.contains_violation,
            "timestamp": msg.created_at.isoformat() if msg.created_at else "",
        })

    return ChatHistoryResponse(
        session_id=session_id,
        messages=history_list,
        total_messages=len(history_list),
    )


@router.get("/api/v2/projects/{project_id}/ideas/{idea_id}/chat/history", response_model=ChatHistoryResponse)
def get_idea_chat_history_endpoint(
    project_id: int, idea_id: int,
    membership: TeamMembership = Depends(get_project_membership), db: Session = Depends(get_db),
):
    """Return the current user's latest persistent assistant session for one idea."""
    session = (db.query(ChatSessionModel).filter_by(project_id=project_id, idea_id=idea_id, user_id=membership.user_id)
               .order_by(ChatSessionModel.updated_at.desc()).first())
    if not session:
        return ChatHistoryResponse(session_id="", messages=[], total_messages=0)
    messages = db.query(ChatMessageModel).filter_by(session_id=session.id).order_by(ChatMessageModel.created_at.asc()).all()
    return ChatHistoryResponse(session_id=session.id, messages=[{
        "role": msg.role, "content": msg.content, "contains_violation": msg.contains_violation,
        "timestamp": msg.created_at.isoformat() if msg.created_at else "",
    } for msg in messages], total_messages=len(messages))


@router.delete("/api/v2/projects/{project_id}/chat/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_chat_session_endpoint(
    project_id: int,
    session_id: str,
    membership: TeamMembership = Depends(get_project_membership),
    db: Session = Depends(get_db),
):
    """Delete a stateful copilot chat session and all its associated messages."""
    session = (
        db.query(ChatSessionModel)
        .filter_by(id=session_id, project_id=project_id)
        .first()
    )
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Chat session {session_id} not found."
        )

    try:
        db.delete(session)
        db.commit()
    except Exception as exc:
        db.rollback()
        logger.error("Failed to delete chat session %s: %s", session_id, exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete chat session."
        )
