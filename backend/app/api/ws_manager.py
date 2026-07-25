"""
Minimal in-process pub/sub for the live incident feed. Every connected
dashboard client gets every broadcast — fine for a single-instance dev
deployment. A multi-instance production deployment would back this
with Redis pub/sub (already in the stack) instead of an in-memory set,
so a broadcast from one worker reaches clients connected to another.
"""
import asyncio
import json

from fastapi import WebSocket

from app.core.logging import get_logger

log = get_logger(__name__)


class ConnectionManager:
    def __init__(self) -> None:
        self._connections: set[WebSocket] = set()
        # Set once at startup (see main.py) so broadcast_threadsafe can
        # schedule onto the event loop from a non-loop thread.
        self.loop: asyncio.AbstractEventLoop | None = None

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self._connections.add(websocket)
        log.info("ws_client_connected", total_connections=len(self._connections))

    def disconnect(self, websocket: WebSocket) -> None:
        self._connections.discard(websocket)
        log.info("ws_client_disconnected", total_connections=len(self._connections))

    async def broadcast(self, message: dict) -> None:
        if not self._connections:
            return
        payload = json.dumps(message, default=str)
        dead = set()
        for connection in self._connections:
            try:
                await connection.send_text(payload)
            except Exception:
                dead.add(connection)
        for connection in dead:
            self._connections.discard(connection)

    def broadcast_threadsafe(self, message: dict) -> None:
        """
        For callers running off the main event loop — specifically the
        agent's investigation, which runs via asyncio.to_thread /
        BackgroundTasks since it blocks on LLM calls. Schedules the
        broadcast coroutine onto the main loop from whatever thread
        this is called on.
        """
        if self.loop is None:
            log.warning("broadcast_threadsafe_no_loop_registered")
            return
        asyncio.run_coroutine_threadsafe(self.broadcast(message), self.loop)


manager = ConnectionManager()
