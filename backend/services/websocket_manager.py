"""WebSocket connection manager for real-time updates."""
import json
import asyncio
import logging
from typing import Dict, List
from fastapi import WebSocket

logger = logging.getLogger(__name__)


class WebSocketManager:
    """Manages active WebSocket connections and broadcasts."""

    def __init__(self):
        self.active_connections: Dict[str, List[WebSocket]] = {}
        # session_id (user-specific or global) -> list of websockets

    async def connect(self, websocket: WebSocket, session_id: str):
        await websocket.accept()
        if session_id not in self.active_connections:
            self.active_connections[session_id] = []
        self.active_connections[session_id].append(websocket)
        logger.info(f"WS connected: session={session_id}, total={len(self.active_connections[session_id])}")

    def disconnect(self, websocket: WebSocket, session_id: str):
        if session_id in self.active_connections:
            if websocket in self.active_connections[session_id]:
                self.active_connections[session_id].remove(websocket)
            if not self.active_connections[session_id]:
                del self.active_connections[session_id]
        logger.info(f"WS disconnected: session={session_id}")

    async def send_personal(self, message: dict, session_id: str):
        """Send message to a specific session."""
        if session_id not in self.active_connections:
            return
        dead = []
        for ws in self.active_connections[session_id]:
            try:
                await ws.send_text(json.dumps(message))
            except Exception as e:
                logger.error(f"WS send failed: {e}")
                dead.append(ws)
        for ws in dead:
            self.active_connections[session_id].remove(ws)

    async def broadcast(self, message: dict):
        """Broadcast to all connected sessions."""
        for session_id in list(self.active_connections.keys()):
            await self.send_personal(message, session_id)


# Global instance
ws_manager = WebSocketManager()
