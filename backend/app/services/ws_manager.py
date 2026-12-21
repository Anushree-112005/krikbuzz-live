"""Native WebSocket connection manager with gap-free sequence replay."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Any

from fastapi import WebSocket
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.delivery import MatchEvent
from app.models.match import Match

logger = logging.getLogger(__name__)


@dataclass(eq=False)
class ClientSubscription:
    websocket: WebSocket
    last_sent_seq: int
    is_replaying: bool = True
    pending_queue: list[dict[str, Any]] = field(default_factory=list)


class MatchWebSocketManager:
    """Manages per-match WebSocket rooms with strict monotonic seq replay & dedupe."""

    def __init__(self) -> None:
        self._rooms: dict[str, set[ClientSubscription]] = {}
        self._lock = asyncio.Lock()

    async def client_count(self, match_id: str | None = None) -> int:
        async with self._lock:
            if match_id is not None:
                return len(self._rooms.get(match_id, ()))
            return sum(len(clients) for clients in self._rooms.values())

    async def connect_and_replay(
        self,
        websocket: WebSocket,
        match_id: str,
        since: int,
        session: AsyncSession,
    ) -> ClientSubscription:
        """Accept, register, replay missed DB events, and switch seamlessly to live.

        Registering the client with ``is_replaying=True`` BEFORE querying the database
        ensures that any concurrent broadcast is buffered in ``pending_queue`` and then
        drained with strict ``seq > last_sent_seq`` deduplication, preventing both
        missing and duplicate events across the replay -> live boundary.
        """
        await websocket.accept()
        safe_since = max(0, since)
        sub = ClientSubscription(websocket=websocket, last_sent_seq=safe_since, is_replaying=True)

        async with self._lock:
            self._rooms.setdefault(match_id, set()).add(sub)

        try:
            res = await session.execute(
                select(MatchEvent)
                .where(MatchEvent.match_id == match_id, MatchEvent.seq > safe_since)
                .order_by(MatchEvent.seq.asc())
            )
            missed_events = list(res.scalars().all())

            for event in missed_events:
                payload = event.payload
                seq = int(payload.get("seq", event.seq))
                if seq <= sub.last_sent_seq:
                    continue
                await websocket.send_json(payload)
                sub.last_sent_seq = seq

            # Drain any live events buffered during DB read / replay sends.
            while True:
                async with self._lock:
                    if not sub.pending_queue:
                        sub.is_replaying = False
                        break
                    batch = sorted(
                        sub.pending_queue,
                        key=lambda item: int(item.get("seq", 0)),
                    )
                    sub.pending_queue.clear()

                for payload in batch:
                    seq = int(payload.get("seq", 0))
                    if seq <= sub.last_sent_seq:
                        continue
                    await websocket.send_json(payload)
                    sub.last_sent_seq = seq

            return sub
        except Exception:
            await self.disconnect(match_id, sub)
            raise

    async def disconnect(self, match_id: str, sub: ClientSubscription) -> None:
        async with self._lock:
            room = self._rooms.get(match_id)
            if room is not None:
                room.discard(sub)
                if not room:
                    del self._rooms[match_id]

    async def broadcast(self, match_id: str, event_payload: dict[str, Any]) -> None:
        """Broadcast a committed event payload to all live clients of a match."""
        seq = int(event_payload.get("seq", 0))
        to_send: list[ClientSubscription] = []

        async with self._lock:
            room = self._rooms.get(match_id)
            if not room:
                return
            for sub in list(room):
                if sub.is_replaying:
                    sub.pending_queue.append(event_payload)
                else:
                    to_send.append(sub)

        dead: list[ClientSubscription] = []
        for sub in to_send:
            if seq and seq <= sub.last_sent_seq:
                continue
            try:
                await sub.websocket.send_json(event_payload)
                if seq:
                    sub.last_sent_seq = seq
            except Exception as exc:
                logger.debug("Removing disconnected WS client for %s: %s", match_id, exc)
                dead.append(sub)

        if dead:
            async with self._lock:
                room = self._rooms.get(match_id)
                if room is not None:
                    for sub in dead:
                        room.discard(sub)
                    if not room:
                        del self._rooms[match_id]

    async def clear(self) -> None:
        async with self._lock:
            self._rooms.clear()


async def append_lifecycle_event(
    session: AsyncSession,
    match_id: str,
    event_type: str,
    extra_payload: dict[str, Any],
    *,
    commit: bool = True,
) -> dict[str, Any]:
    """Persist a non-ball lifecycle event with atomic monotonic match seq."""
    match_res = await session.execute(
        select(Match).where(Match.id == match_id).with_for_update()
    )
    match = match_res.scalar_one_or_none()
    if match is None:
        raise LookupError(f"Match '{match_id}' not found.")

    match.latest_seq += 1
    seq = match.latest_seq
    payload: dict[str, Any] = {
        "type": event_type,
        "seq": seq,
        "matchId": match.id,
        **extra_payload,
    }
    session.add(
        MatchEvent(
            match_id=match.id,
            seq=seq,
            event_type=event_type,
            payload=payload,
        )
    )
    if commit:
        await session.commit()
    return payload


ws_manager = MatchWebSocketManager()
