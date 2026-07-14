import asyncio
import logging
from typing import Optional
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
from src.web.database import get_db
from src.web.sync.manager import ws_manager
from src.web.auth.router import decode_token
from src.web.models import Project, TeamMembership

logger = logging.getLogger(__name__)
router = APIRouter()


@router.websocket("/ws/projects/{project_id}")
async def project_websocket(
    websocket: WebSocket,
    project_id: int,
    token: Optional[str] = Query(None),
):
    # 1. Authenticate (check query param or cookies)
    ws_token = token or websocket.cookies.get("access_token")
    if not ws_token:
        await websocket.close(code=4001, reason="Authentication credentials missing")
        return

    try:
        payload = decode_token(ws_token)
        if not payload or payload.get("type") != "access":
            await websocket.close(code=4001, reason="Invalid or expired token")
            return
        user_id = int(payload["sub"])
    except Exception as e:
        logger.error(f"WebSocket auth failed: {e}")
        await websocket.close(code=4001, reason="Invalid or expired token")
        return

    # 2. Authorize
    db = next(get_db())
    try:
        project = db.query(Project).filter(Project.id == project_id).first()
        if not project:
            await websocket.close(code=4004, reason="Project not found")
            return
        
        # Check team membership
        membership = db.query(TeamMembership).filter(
            TeamMembership.team_id == project.team_id,
            TeamMembership.user_id == user_id,
            TeamMembership.status == "active"
        ).first()
        
        if not membership:
            await websocket.close(code=4003, reason="Access denied: Not a team member")
            return
    except Exception as e:
        logger.error(f"WebSocket auth/authz query error: {e}")
        await websocket.close(code=5000, reason="Internal server error")
        return
    finally:
        db.close()

    # 3. Connect
    await ws_manager.connect(project_id, user_id, websocket)

    # 4. Broadcast presence join
    await ws_manager.broadcast(project_id, {
        "type": "presence_join",
        "user_id": user_id,
        "present_users": ws_manager.get_present_users(project_id),
    })

    try:
        while True:
            data = await websocket.receive_json()
            if data.get("type") == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        await ws_manager.disconnect(project_id, user_id)
        await ws_manager.broadcast(project_id, {
            "type": "presence_leave",
            "user_id": user_id,
            "present_users": ws_manager.get_present_users(project_id),
        })
    except Exception as e:
        logger.error(f"WebSocket error for user {user_id} in project {project_id}: {e}")
        await ws_manager.disconnect(project_id, user_id)
        await ws_manager.broadcast(project_id, {
            "type": "presence_leave",
            "user_id": user_id,
            "present_users": ws_manager.get_present_users(project_id),
        })
