"""
Live incident feed. Browsers can't set custom headers on a native
WebSocket handshake, so the JWT travels as a query param instead of an
Authorization header — a standard workaround for browser WS auth.
"""
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from jose import JWTError

from app.api.ws_manager import manager
from app.core.logging import get_logger
from app.core.security import decode_access_token
from app.db.session import SessionLocal
from app.models.user import User

router = APIRouter(tags=["websocket"])
log = get_logger(__name__)


def _authenticate(token: str) -> bool:
    try:
        payload = decode_access_token(token)
    except JWTError:
        return False

    user_id = payload.get("sub")
    if not user_id:
        return False

    db = SessionLocal()
    try:
        return db.query(User).filter(User.id == user_id).first() is not None
    finally:
        db.close()


@router.websocket("/ws/incidents")
async def incidents_feed(websocket: WebSocket, token: str = ""):
    if not _authenticate(token):
        await websocket.close(code=4401)
        return

    await manager.connect(websocket)
    try:
        while True:
            # This feed is broadcast-only from the server's side — the
            # dashboard doesn't send anything back — but we still need
            # to await receive() to detect a client disconnect promptly.
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)
