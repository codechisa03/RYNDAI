"""WebSocket channels (/ws/events, /ws/agent, /ws/voice, /ws/annotations)."""

from __future__ import annotations

import hmac
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status

ws_router = APIRouter()


async def _authenticate_ws(websocket: WebSocket) -> bool:
    expected = websocket.app.state.ryndai.settings.session_token
    token = websocket.query_params.get("token", "")
    if not token or not hmac.compare_digest(token, expected):
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return False
    return True


async def _handle_channel(websocket: WebSocket, channel: str) -> None:
    if not await _authenticate_ws(websocket):
        return
    await websocket.accept()
    state = websocket.app.state.ryndai
    state.ws_clients[channel].add(websocket)
    try:
        while True:
            msg = await websocket.receive_json()
            if msg.get("type") == "ping":
                await websocket.send_json({"type": "pong", "channel": channel})
            elif msg.get("type") == "emergency_stop":
                state.emergency_stop.trigger("WebSocket emergency stop")
                await websocket.send_json({"type": "emergency_stopped"})
    except WebSocketDisconnect:
        state.ws_clients[channel].discard(websocket)


@ws_router.websocket("/ws/events")
async def ws_events(websocket: WebSocket) -> None:
    await _handle_channel(websocket, "events")


@ws_router.websocket("/ws/agent")
async def ws_agent(websocket: WebSocket) -> None:
    await _handle_channel(websocket, "agent")


@ws_router.websocket("/ws/voice")
async def ws_voice(websocket: WebSocket) -> None:
    await _handle_channel(websocket, "voice")


@ws_router.websocket("/ws/annotations")
async def ws_annotations(websocket: WebSocket) -> None:
    await _handle_channel(websocket, "annotations")
