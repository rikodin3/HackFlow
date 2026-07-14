"""Stateful Chat Handler for the HackFlow Project Copilot (Module D).

Manages chat session lifecycle, retrieves historical message logs (limit 20),
injects stateful context, handles Groq API communication, flags rule violations,
and persists conversations.
"""

from __future__ import annotations

import logging
import re
import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from src.modules.shared.schemas import CopilotResponse
from src.modules.shared.prompts import COPILOT_SYSTEM_PROMPT
from src.modules.copilot.context_builder import build_copilot_context
from src.settings import Settings

logger = logging.getLogger(__name__)
settings = Settings()


def run_copilot_chat(
    project_id: int,
    user_id: int,
    message: str,
    session_id: Optional[str] = None,
    db: Session = None,
    idea_id: Optional[int] = None,
) -> CopilotResponse:
    """Send a user message to the project copilot.

    Loads (or creates) a stateful project chat session, injects rules/blueprint context,
    gathers conversation history, invokes the Groq model, and logs outputs.
    """
    from src.web.models import ChatSessionModel, ChatMessageModel, Project, HackathonContextRecord, ProjectBlueprintRecord
    
    if not db:
        raise ValueError("Database session (db) is required for stateful copilot chat.")

    # 1. Resolve or create chat session
    session = None
    if session_id:
        session = db.query(ChatSessionModel).filter_by(id=session_id, project_id=project_id, idea_id=idea_id).first()
        
    if not session:
        # Create a new session
        session_id = str(uuid.uuid4())
        logger.info("Creating new copilot chat session %s for project %d", session_id, project_id)
        
        # Resolve cached context/blueprint FKs
        project = db.query(Project).filter(Project.id == project_id).first()
        context_id = None
        blueprint_id = None
        
        if project:
            if project.hackathon_url:
                ctx_rec = db.query(HackathonContextRecord).filter_by(hackathon_url=project.hackathon_url.strip().rstrip("/")).first()
                if ctx_rec:
                    context_id = ctx_rec.id
            bp_rec = db.query(ProjectBlueprintRecord).filter_by(project_id=project_id, idea_id=idea_id).order_by(ProjectBlueprintRecord.version.desc()).first()
            if bp_rec:
                blueprint_id = bp_rec.id
                
        session = ChatSessionModel(
            id=session_id,
            project_id=project_id,
            idea_id=idea_id,
            user_id=user_id,
            hackathon_context_id=context_id,
            blueprint_id=blueprint_id,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        db.add(session)
        db.commit()
    else:
        # Update session timestamp
        session.updated_at = datetime.now(timezone.utc)
        db.commit()

    # 2. Build system prompt context block
    context_data = build_copilot_context(project_id, db, idea_id=idea_id)
    try:
        from src.assistant.web_tools import WebSearchClient
        results = WebSearchClient().search(message, max_results=3)
        if results:
            evidence = "\n".join(f"- {result.title}: {result.snippet} ({result.url})" for result in results)
            context_data += f"\n\n## LIVE WEB SEARCH EVIDENCE\n{evidence}"
    except Exception as exc:
        logger.info("Live web search unavailable: %s", exc)
    system_prompt = f"{COPILOT_SYSTEM_PROMPT}\n\n{context_data}"

    # 3. Retrieve chat history (limit to last 20 messages for context window management)
    history_records = (
        db.query(ChatMessageModel)
        .filter_by(session_id=session.id)
        .order_by(ChatMessageModel.created_at.desc())
        .limit(20)
        .all()
    )
    # Reverse to restore chronological order
    history_records.reverse()

    # 4. Construct messages for LangChain
    from langchain_core.messages import SystemMessage, HumanMessage, AIMessage
    
    messages = [SystemMessage(content=system_prompt)]
    for r in history_records:
        if r.role == "user":
            messages.append(HumanMessage(content=r.content))
        elif r.role == "assistant":
            messages.append(AIMessage(content=r.content))
        elif r.role == "system":
            messages.append(SystemMessage(content=r.content))
            
    # Append the new user message
    messages.append(HumanMessage(content=message))

    # 5. Call LLM
    assistant_reply = ""
    try:
        from src.modules.shared.llm_client import get_groq_client
        # Use heavyweight model with a higher temperature (0.3) for more conversational tone
        client = get_groq_client(model=settings.MODEL_HEAVYWEIGHT, temperature=0.3)
        response = client.invoke(messages)
        assistant_reply = getattr(response, "content", str(response)).strip()
    except Exception as exc:
        logger.warning("Heavyweight LLM call failed for copilot. Attempting fallback model: %s", exc)
        try:
            # Fallback to lightweight model
            from src.modules.shared.llm_client import get_groq_client
            client = get_groq_client(model=settings.MODEL_LIGHTWEIGHT, temperature=0.3)
            response = client.invoke(messages)
            assistant_reply = getattr(response, "content", str(response)).strip()
        except Exception as fallback_exc:
            logger.error("All copilot model requests failed: %s", fallback_exc)
            assistant_reply = (
                "I'm temporarily experiencing service connectivity issues. "
                "Please check back in a few moments."
            )

    # Reasoning traces are not user-facing assistant content. Remove them before
    # persistence too, so reopening a chat never exposes internal deliberation.
    assistant_reply = re.sub(r"<think>.*?</think>\s*", "", assistant_reply, flags=re.IGNORECASE | re.DOTALL).strip()

    # 6. Flag rule violations in response
    contains_violation = "⚠️ RULE VIOLATION" in assistant_reply

    # 7. Persist messages to DB
    user_msg_record = ChatMessageModel(
        session_id=session.id,
        role="user",
        content=message,
        contains_violation=False,
        created_at=datetime.now(timezone.utc),
    )
    db.add(user_msg_record)
    db.flush()

    assistant_msg_record = ChatMessageModel(
        session_id=session.id,
        role="assistant",
        content=assistant_reply,
        contains_violation=contains_violation,
        created_at=datetime.now(timezone.utc),
    )
    db.add(assistant_msg_record)
    db.commit()

    return CopilotResponse(
        message=assistant_reply,
        contains_rule_violation=contains_violation,
        session_id=session.id,
    )
