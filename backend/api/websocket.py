"""WebSocket routes for real-time updates."""
import logging
import json
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
from services.websocket_manager import ws_manager
from utils.auth import decode_token

logger = logging.getLogger(__name__)
router = APIRouter()


@router.websocket("/ws/{session_id}")
async def websocket_endpoint(websocket: WebSocket, session_id: str, token: str = Query(None)):
    """WebSocket endpoint for real-time updates per session."""
    # Optionally validate token (but allow without for demo simplicity)
    user = None
    if token:
        user = decode_token(token)

    await ws_manager.connect(websocket, session_id)
    try:
        # Send welcome
        await websocket.send_text(json.dumps({
            "type": "connected",
            "data": {"session_id": session_id, "authenticated": user is not None}
        }))
        # Keep alive - listen for ping or any messages
        while True:
            msg = await websocket.receive_text()
            try:
                data = json.loads(msg)
                if data.get("type") == "ping":
                    await websocket.send_text(json.dumps({"type": "pong"}))
            except json.JSONDecodeError:
                pass
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket, session_id)
    except Exception as e:
        logger.error(f"WS error: {e}")
        ws_manager.disconnect(websocket, session_id)
