"""Copilot service — the orchestrator for Module D.

This is the primary entry point for sending a chat message to the copilot.
"""

from __future__ import annotations

import logging
from typing import Optional

from sqlalchemy.orm import Session

from src.modules.shared.schemas import CopilotResponse
from src.modules.copilot.chat import run_copilot_chat

logger = logging.getLogger(__name__)


def copilot_chat(
    project_id: int,
    user_id: int,
    message: str,
    session_id: Optional[str] = None,
    db: Optional[Session] = None,
    idea_id: Optional[int] = None,
) -> CopilotResponse:
    """Send a user message to the project copilot.

    Handles LLM-based stateful conversation, scans for rule violations,
    and returns a CopilotResponse.
    """
    if not db:
        raise ValueError("Database session (db) is required to run copilot chat.")
        
    return run_copilot_chat(
        project_id=project_id,
        user_id=user_id,
        message=message,
        session_id=session_id,
        db=db,
        idea_id=idea_id,
    )


__all__ = ["copilot_chat"]
