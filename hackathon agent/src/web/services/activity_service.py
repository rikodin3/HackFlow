import uuid
from datetime import datetime, timezone
from sqlalchemy.orm import Session
from src.web.models import ProjectActivity
from src.web.sync.manager import ws_manager

def utc_now():
    return datetime.now(timezone.utc)

async def log_activity(
    db: Session,
    project_id: int,
    activity_type: str,
    actor_user_id: int | None,
    actor_display_name: str | None,
    summary: str,
    metadata: dict | None = None,
    broadcast: bool = True
) -> ProjectActivity:
    """Logs a workspace activity to the database and optionally broadcasts it via WebSocket."""
    activity = ProjectActivity(
        project_id=project_id,
        activity_type=activity_type,
        actor_user_id=actor_user_id,
        actor_display_name=actor_display_name,
        summary=summary,
        extra_metadata=metadata,
        created_at=utc_now()
    )
    db.add(activity)
    db.commit()
    db.refresh(activity)

    if broadcast:
        event = {
            "type": activity_type,
            "event_id": str(uuid.uuid4()),
            "project_id": project_id,
            "actor_user_id": actor_user_id,
            "timestamp": activity.created_at.isoformat(),
            "payload": {
                "activity_id": activity.id,
                "summary": summary,
                "actor_display_name": actor_display_name,
                **(metadata or {})
            }
        }
        await ws_manager.broadcast(project_id, event)
    
    return activity
