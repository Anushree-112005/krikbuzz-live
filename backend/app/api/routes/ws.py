"""Native WebSocket route: WS /ws?matchId=:id&since=:seq."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

from app.core.database import get_session_factory
from app.models.match import Match
from app.services.ws_manager import ws_manager

logger = logging.getLogger(__name__)
router = APIRouter(tags=["websocket"])


@router.websocket("/ws")
async def match_websocket(
    websocket: WebSocket,
    matchId: str = Query(default="demo"),
    since: int = Query(default=0, ge=0),
) -> None:
    session_factory = get_session_factory()
    async with session_factory() as session:
        match = await session.get(Match, matchId)
        if match is None:
            await websocket.accept()
            await websocket.send_json({"type": "error", "detail": f"Match '{matchId}' not found."})
            await websocket.close(code=4404)
            return

        sub = await ws_manager.connect_and_replay(
            websocket=websocket,
            match_id=matchId,
            since=since,
            session=session,
        )

    try:
        while True:
            message = await websocket.receive_json()
            if isinstance(message, dict) and message.get("type") == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        logger.debug("WebSocket error on match '%s': %s", matchId, exc)
    finally:
        await ws_manager.disconnect(matchId, sub)
