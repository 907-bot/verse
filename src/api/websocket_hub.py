import asyncio
import json
import logging
from typing import Dict, Set
from fastapi import WebSocket, WebSocketDisconnect
from src.database.redis_client import RedisSimulationCache

logger = logging.getLogger("WebSocketHub")


class ConnectionManager:
    """
    Manages active WebSocket connections.
    Supports broadcast (world channel) and unicast (per-agent channel).
    """

    def __init__(self):
        # World channel: all connected clients receive every world tick event
        self._world_clients: Set[WebSocket] = set()
        # Agent channel: map of agent_id -> set of connected WebSockets
        self._agent_clients: Dict[str, Set[WebSocket]] = {}

    # ── Connection lifecycle ──────────────────────────────────────────────────

    async def connect_world(self, ws: WebSocket) -> None:
        await ws.accept()
        self._world_clients.add(ws)
        logger.info(f"[WS] World client connected. Total: {len(self._world_clients)}")
        # Immediately send current world snapshot
        await self._send_world_snapshot(ws)

    async def connect_agent(self, ws: WebSocket, agent_id: str) -> None:
        await ws.accept()
        self._agent_clients.setdefault(agent_id, set()).add(ws)
        logger.info(f"[WS] Agent client connected: {agent_id}")

    def disconnect_world(self, ws: WebSocket) -> None:
        self._world_clients.discard(ws)
        logger.info(f"[WS] World client disconnected. Total: {len(self._world_clients)}")

    def disconnect_agent(self, ws: WebSocket, agent_id: str) -> None:
        if agent_id in self._agent_clients:
            self._agent_clients[agent_id].discard(ws)
            if not self._agent_clients[agent_id]:
                del self._agent_clients[agent_id]
        logger.info(f"[WS] Agent client disconnected: {agent_id}")

    # ── Broadcast helpers ─────────────────────────────────────────────────────

    async def broadcast_world(self, message: dict) -> None:
        """Send a tick event to all connected world channel clients."""
        if not self._world_clients:
            return
        payload = json.dumps(message)
        dead = set()
        for ws in list(self._world_clients):
            try:
                await ws.send_text(payload)
            except Exception:
                dead.add(ws)
        self._world_clients -= dead

    async def broadcast_agent(self, agent_id: str, message: dict) -> None:
        """Send an agent event to all clients subscribed to that agent."""
        clients = self._agent_clients.get(agent_id, set())
        if not clients:
            return
        payload = json.dumps(message)
        dead = set()
        for ws in list(clients):
            try:
                await ws.send_text(payload)
            except Exception:
                dead.add(ws)
        self._agent_clients[agent_id] -= dead

    # ── Snapshot helper ───────────────────────────────────────────────────────

    async def _send_world_snapshot(self, ws: WebSocket) -> None:
        """Push the current cached world state to a newly connected client."""
        try:
            cache = RedisSimulationCache()
            state = cache.get_world_state()
            resources = cache.get_value("sim:world:resources", {})
            prices    = cache.get_value("sim:world:prices", {})
            state["resources"] = resources
            state["prices"]    = prices
            await ws.send_text(json.dumps({"type": "snapshot", "world": state}))
        except Exception as e:
            logger.error(f"[WS] Failed to send world snapshot: {e}")


# Singleton hub instance shared across the app
manager = ConnectionManager()


# ── WebSocket endpoint handlers (called from app.py) ─────────────────────────

async def world_ws_endpoint(websocket: WebSocket):
    """
    /ws/world — streams live world tick events to the client.
    The server keeps the connection open; tick events are pushed via broadcast_world().
    """
    await manager.connect_world(websocket)
    try:
        while True:
            # Keep-alive: wait for any client ping/pong
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect_world(websocket)


async def agent_ws_endpoint(websocket: WebSocket, agent_id: str):
    """
    /ws/agent/{agent_id} — streams per-agent cognitive events to the client.
    """
    await manager.connect_agent(websocket, agent_id)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect_agent(websocket, agent_id)
