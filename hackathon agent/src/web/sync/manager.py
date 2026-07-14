import asyncio
import logging
from collections import defaultdict
from fastapi import WebSocket

logger = logging.getLogger(__name__)


class ConnectionManager:
    """Manages WebSocket connections grouped by project rooms."""

    def __init__(self):
        # project_id -> { user_id -> WebSocket }
        self._rooms: dict[int, dict[int, WebSocket]] = defaultdict(dict)
        self._lock = asyncio.Lock()

    async def connect(self, project_id: int, user_id: int, ws: WebSocket):
        await ws.accept()
        async with self._lock:
            self._rooms[project_id][user_id] = ws
        logger.info(f"User {user_id} joined project room {project_id}")

    async def disconnect(self, project_id: int, user_id: int):
        async with self._lock:
            self._rooms[project_id].pop(user_id, None)
            if not self._rooms[project_id]:
                del self._rooms[project_id]
        logger.info(f"User {user_id} left project room {project_id}")

    async def broadcast(self, project_id: int, event: dict, exclude_user_id: int | None = None):
        """Send event to all connections in a project room."""
        async with self._lock:
            connections = dict(self._rooms.get(project_id, {}))
        
        disconnected = []
        for user_id, ws in connections.items():
            if user_id == exclude_user_id:
                continue
            try:
                await ws.send_json(event)
            except Exception as e:
                logger.warning(f"Error fanning out to user {user_id} in project {project_id}: {e}")
                disconnected.append(user_id)
        
        # Clean up dead connections
        if disconnected:
            async with self._lock:
                for uid in disconnected:
                    self._rooms[project_id].pop(uid, None)
                if not self._rooms[project_id]:
                    del self._rooms[project_id]

    def get_present_users(self, project_id: int) -> list[int]:
        return list(self._rooms.get(project_id, {}).keys())


# Singleton instance
ws_manager = ConnectionManager()
