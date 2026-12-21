"""Always-live demo match simulator independent of AI latency."""

from __future__ import annotations

import asyncio
import logging
import random
from dataclasses import dataclass
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_session_factory
from app.models.delivery import Delivery, ExtraType
from app.models.match import Innings, Match, MatchStatus, Player
from app.seeds.demo_match import seed_demo_match
from app.services.ai_service import UnifiedAIService, ai_service
from app.services.commentary_fallback import generate_fallback_commentary
from app.services.predictions_service import score_completed_over
from app.services.scoring_engine import DeliveryInput, derive_innings_state
from app.services.scoring_service import (
    _batting_order,
    _select_bowler_pool,
    record_delivery,
    start_second_innings,
)
from app.services.ws_manager import MatchWebSocketManager, append_lifecycle_event, ws_manager

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class SimulationStepResult:
    action: str  # "ball" | "innings_started" | "match_reset"
    events: list[dict[str, Any]]
    match_status: str
    seq: int
    delivery_id: str | None = None


def choose_realistic_delivery(
    *,
    over_number: int,
    overs_limit: int,
    rng: random.Random | None = None,
) -> DeliveryInput:
    """Pick a realistic phase-aware T20 delivery outcome."""
    picker = rng or random
    progress = over_number / max(1, overs_limit)

    if progress < 0.30:
        # Powerplay: attacking, more fours, occasional wicket
        outcomes = [
            ("dot", 26),
            ("1", 28),
            ("2", 10),
            ("3", 1),
            ("4", 16),
            ("6", 7),
            ("wide", 4),
            ("noball", 1),
            ("bye", 1),
            ("legbye", 2),
            ("wicket", 4),
        ]
    elif progress < 0.75:
        # Middle overs: strike rotation, steady pressure
        outcomes = [
            ("dot", 28),
            ("1", 36),
            ("2", 11),
            ("3", 1),
            ("4", 9),
            ("6", 4),
            ("wide", 3),
            ("noball", 1),
            ("bye", 1),
            ("legbye", 2),
            ("wicket", 4),
        ]
    else:
        # Death overs: big hits and wickets
        outcomes = [
            ("dot", 20),
            ("1", 24),
            ("2", 10),
            ("3", 1),
            ("4", 15),
            ("6", 14),
            ("wide", 5),
            ("noball", 2),
            ("bye", 1),
            ("legbye", 1),
            ("wicket", 7),
        ]

    labels = [item[0] for item in outcomes]
    weights = [item[1] for item in outcomes]
    choice = picker.choices(labels, weights=weights, k=1)[0]

    if choice == "dot":
        return DeliveryInput(runs_off_bat=0)
    if choice == "1":
        return DeliveryInput(runs_off_bat=1)
    if choice == "2":
        return DeliveryInput(runs_off_bat=2)
    if choice == "3":
        return DeliveryInput(runs_off_bat=3)
    if choice == "4":
        return DeliveryInput(runs_off_bat=4)
    if choice == "6":
        return DeliveryInput(runs_off_bat=6)
    if choice == "wide":
        return DeliveryInput(extra_type=ExtraType.WIDE, extra_runs=1)
    if choice == "noball":
        nb_runs = picker.choices([0, 1, 4], weights=[55, 25, 20], k=1)[0]
        return DeliveryInput(extra_type=ExtraType.NOBALL, extra_runs=1, runs_off_bat=nb_runs)
    if choice == "bye":
        return DeliveryInput(extra_type=ExtraType.BYE, extra_runs=1)
    if choice == "legbye":
        return DeliveryInput(extra_type=ExtraType.LEGBYE, extra_runs=1)

    dismissal = picker.choices(
        ["caught", "bowled", "lbw", "run_out", "stumped"],
        weights=[52, 22, 14, 7, 5],
        k=1,
    )[0]
    return DeliveryInput(is_wicket=True, dismissal_type=dismissal)


async def reset_match_for_new_cycle(
    session: AsyncSession,
    match_id: str,
    *,
    commit: bool = True,
) -> dict[str, Any]:
    """Reset match scoreboard for a fresh cycle WITHOUT resetting match.latest_seq."""
    match_res = await session.execute(
        select(Match).where(Match.id == match_id).with_for_update()
    )
    match = match_res.scalar_one_or_none()
    if match is None:
        raise LookupError(f"Match '{match_id}' not found.")

    await session.execute(delete(Delivery).where(Delivery.match_id == match_id))
    await session.execute(delete(Innings).where(Innings.match_id == match_id))

    match.current_innings = 1
    match.target = None
    match.result_text = None
    match.status = MatchStatus.LIVE
    session.add(
        Innings(
            match_id=match.id,
            innings_number=1,
            batting_team=match.team_a_name,
            bowling_team=match.team_b_name,
        )
    )
    await session.flush()

    event_payload = await append_lifecycle_event(
        session,
        match.id,
        "match_reset",
        {
            "status": match.status.value,
            "innings": 1,
            "batting_team": match.team_a_name,
            "bowling_team": match.team_b_name,
            "message": "New live demo match cycle started.",
        },
        commit=commit,
    )
    return event_payload


class DemoMatchSimulator:
    """Singleton-guarded always-live simulator backed by PostgreSQL & WebSockets."""

    def __init__(
        self,
        *,
        match_id: str | None = None,
        interval_seconds: float | None = None,
        manager: MatchWebSocketManager | None = None,
        commentary_ai: UnifiedAIService | None = None,
        max_commentary_tasks: int = 2,
    ) -> None:
        settings = get_settings()
        self.match_id = match_id or settings.demo_match_id
        self.interval_seconds = (
            interval_seconds
            if interval_seconds is not None
            else settings.simulator_interval_seconds
        )
        self.manager = manager or ws_manager
        self.commentary_ai = commentary_ai or ai_service
        self._max_commentary_tasks = max_commentary_tasks
        self._commentary_tasks: set[asyncio.Task[None]] = set()
        self._task: asyncio.Task[None] | None = None
        self._start_lock = asyncio.Lock()
        self._match_locks: dict[str, asyncio.Lock] = {}
        self._stop_event = asyncio.Event()
        self._rng = random.Random()

    def _get_match_lock(self, match_id: str) -> asyncio.Lock:
        lock = self._match_locks.get(match_id)
        if lock is None:
            lock = asyncio.Lock()
            self._match_locks[match_id] = lock
        return lock

    @property
    def is_running(self) -> bool:
        return self._task is not None and not self._task.done()

    async def start(self) -> None:
        async with self._start_lock:
            if self.is_running:
                logger.info("Simulator already running for match '%s'; skipping duplicate start.", self.match_id)
                return
            self._stop_event.clear()
            self._task = asyncio.create_task(
                self._run_loop(),
                name=f"krikbuzz-simulator-{self.match_id}",
            )
            logger.info(
                "Started live simulator for match '%s' (interval=%.2fs).",
                self.match_id,
                self.interval_seconds,
            )

    async def stop(self) -> None:
        async with self._start_lock:
            self._stop_event.set()
            task = self._task
            self._task = None
            if task is not None and not task.done():
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
            pending_ai = list(self._commentary_tasks)
            self._commentary_tasks.clear()
            for ai_task in pending_ai:
                if not ai_task.done():
                    ai_task.cancel()
            if pending_ai:
                await asyncio.gather(*pending_ai, return_exceptions=True)
            logger.info("Stopped live simulator for match '%s'.", self.match_id)

    def _schedule_commentary_enrichment(
        self, match_id: str, delivery_id: str, ball_event: dict[str, Any]
    ) -> None:
        """Schedule bounded, non-blocking AI commentary enrichment (never blocks scoring)."""
        if not self.commentary_ai.is_configured():
            return
        # Clean finished tasks first and enforce hard cap so slow AI never piles up tasks.
        self._commentary_tasks = {t for t in self._commentary_tasks if not t.done()}
        if len(self._commentary_tasks) >= self._max_commentary_tasks:
            return

        context = {
            "over_label": ball_event.get("over_label"),
            "batter_name": ball_event.get("batter_name"),
            "bowler_name": ball_event.get("bowler_name"),
            "runs_off_bat": ball_event.get("runs_off_bat"),
            "extra_type": ball_event.get("extra_type"),
            "extra_runs": ball_event.get("extra_runs"),
            "total_runs": ball_event.get("total_runs"),
            "is_wicket": ball_event.get("is_wicket"),
            "dismissal_type": ball_event.get("dismissal_type"),
            "momentum_delta": ball_event.get("momentum_delta"),
            "score": ball_event.get("score", {}),
        }

        task = asyncio.create_task(
            self._enrich_delivery_commentary(match_id, delivery_id, ball_event.get("seq"), context),
            name=f"krikbuzz-commentary-{match_id}-{ball_event.get('seq')}",
        )
        self._commentary_tasks.add(task)
        task.add_done_callback(self._commentary_tasks.discard)

    async def _enrich_delivery_commentary(
        self,
        match_id: str,
        delivery_id: str,
        ball_seq: int | None,
        context: dict[str, Any],
    ) -> None:
        try:
            text, source = await self.commentary_ai.generate_ball_commentary(context)
            if source != "ai" or not text:
                return
            session_factory = get_session_factory()
            async with session_factory() as own_session:
                delivery = await own_session.get(Delivery, delivery_id)
                if delivery is None:
                    return
                delivery.commentary = text
                delivery.commentary_source = "ai"
                payload = await append_lifecycle_event(
                    own_session,
                    match_id,
                    "commentary_update",
                    {
                        "delivery_id": delivery_id,
                        "ball_seq": ball_seq,
                        "commentary": text,
                        "commentary_source": "ai",
                    },
                    commit=True,
                )
            await self.manager.broadcast(match_id, payload)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.debug("AI commentary enrichment skipped for %s: %s", delivery_id, exc)

    async def simulate_one_step(
        self,
        match_id: str,
        *,
        delivery_input: DeliveryInput | None = None,
        bowler_id: str | None = None,
        session: AsyncSession | None = None,
        broadcast: bool = True,
    ) -> SimulationStepResult:
        """Advance a match by one authoritative persisted step and broadcast after commit."""
        lock = self._get_match_lock(match_id)
        async with lock:
            if session is not None:
                result = await self._execute_step(
                    session,
                    match_id,
                    delivery_input=delivery_input,
                    bowler_id=bowler_id,
                )
            else:
                session_factory = get_session_factory()
                async with session_factory() as own_session:
                    result = await self._execute_step(
                        own_session,
                        match_id,
                        delivery_input=delivery_input,
                        bowler_id=bowler_id,
                    )

            if broadcast:
                for event in result.events:
                    await self.manager.broadcast(match_id, event)
        if broadcast and result.action == "ball":
            ball_event = next((e for e in result.events if e.get("type") == "ball"), None)
            if ball_event is not None and result.delivery_id is not None:
                self._schedule_commentary_enrichment(match_id, result.delivery_id, ball_event)
        return result

    async def _execute_step(
        self,
        session: AsyncSession,
        match_id: str,
        *,
        delivery_input: DeliveryInput | None,
        bowler_id: str | None,
    ) -> SimulationStepResult:
        match = await session.get(Match, match_id)
        if match is None:
            raise LookupError(f"Match '{match_id}' not found.")

        events: list[dict[str, Any]] = []

        if match.status == MatchStatus.INNINGS_BREAK:
            updated = await start_second_innings(session, match_id, commit=False)
            payload = await append_lifecycle_event(
                session,
                match_id,
                "match_status",
                {
                    "status": updated.status.value,
                    "innings": updated.current_innings,
                    "target": updated.target,
                    "message": f"Second innings underway. Target: {updated.target}.",
                },
                commit=True,
            )
            events.append(payload)
            return SimulationStepResult(
                action="innings_started",
                events=events,
                match_status=updated.status.value,
                seq=payload["seq"],
            )

        if match.status == MatchStatus.COMPLETED:
            # Explicit delivery requests should not silently restart a completed match.
            if delivery_input is not None:
                raise ValueError("Match is already completed.")
            reset_event = await reset_match_for_new_cycle(session, match_id, commit=True)
            events.append(reset_event)
            return SimulationStepResult(
                action="match_reset",
                events=events,
                match_status=MatchStatus.LIVE.value,
                seq=reset_event["seq"],
            )

        # Derive active players so fast fallback commentary uses real names.
        innings_res = await session.execute(
            select(Innings).where(
                Innings.match_id == match_id,
                Innings.innings_number == match.current_innings,
            )
        )
        innings = innings_res.scalar_one()
        players = list(
            (await session.execute(select(Player).where(Player.match_id == match_id)))
            .scalars()
            .all()
        )
        player_names = {p.id: p.name for p in players}
        deliveries = list(
            (
                await session.execute(
                    select(Delivery)
                    .where(Delivery.innings_id == innings.id)
                    .order_by(Delivery.seq.asc())
                )
            )
            .scalars()
            .all()
        )
        state_before = derive_innings_state(
            deliveries=deliveries,
            batting_order_ids=_batting_order(players, innings.batting_team),
            bowler_pool_ids=_select_bowler_pool(players, innings.bowling_team),
            overs_limit=match.overs_limit,
            target=match.target if innings.innings_number == 2 else None,
        )

        chosen = delivery_input or choose_realistic_delivery(
            over_number=state_before.next_over_number,
            overs_limit=match.overs_limit,
            rng=self._rng,
        )
        if not chosen.commentary:
            batter_name = player_names.get(state_before.striker_id or "", "Batter")
            bowler_name = player_names.get(
                bowler_id or state_before.current_bowler_id or "", "Bowler"
            )
            commentary_text, source = generate_fallback_commentary(
                batter_name=batter_name,
                bowler_name=bowler_name,
                runs_off_bat=chosen.runs_off_bat,
                extra_type=chosen.extra_type,
                extra_runs=chosen.extra_runs,
                is_wicket=chosen.is_wicket,
                dismissal_type=chosen.dismissal_type,
            )
            chosen = DeliveryInput(
                runs_off_bat=chosen.runs_off_bat,
                extra_type=chosen.extra_type,
                extra_runs=chosen.extra_runs,
                is_wicket=chosen.is_wicket,
                dismissal_type=chosen.dismissal_type,
                dismissed_is_non_striker=chosen.dismissed_is_non_striker,
                commentary=commentary_text,
                commentary_source=source,
            )

        recorded = await record_delivery(
            session,
            match_id,
            chosen,
            bowler_id=bowler_id,
            commit=False,
        )
        events.append(recorded.event_payload)

        if (
            recorded.over_completed
            and recorded.completed_over is not None
            and recorded.completed_over_runs is not None
        ):
            scored = await score_completed_over(
                session,
                match_id=match_id,
                innings=recorded.delivery.innings_number,
                over=recorded.completed_over,
                actual_runs=recorded.completed_over_runs,
                commit=False,
            )
            if scored:
                scored_event = await append_lifecycle_event(
                    session,
                    match_id,
                    "prediction_scored",
                    {
                        "innings": recorded.delivery.innings_number,
                        "over": recorded.completed_over,
                        "actual_runs": recorded.completed_over_runs,
                        "results": scored,
                    },
                    commit=False,
                )
                events.append(scored_event)

        if recorded.match_status == MatchStatus.INNINGS_BREAK:
            status_payload = await append_lifecycle_event(
                session,
                match_id,
                "match_status",
                {
                    "status": MatchStatus.INNINGS_BREAK.value,
                    "innings": 1,
                    "target": recorded.state.runs + 1,
                    "message": f"Innings break! Target set to {recorded.state.runs + 1}.",
                },
                commit=False,
            )
            events.append(status_payload)
        elif recorded.match_status == MatchStatus.COMPLETED:
            status_payload = await append_lifecycle_event(
                session,
                match_id,
                "match_status",
                {
                    "status": MatchStatus.COMPLETED.value,
                    "result_text": recorded.result_text,
                    "message": recorded.result_text or "Match completed.",
                },
                commit=False,
            )
            events.append(status_payload)

        await session.commit()
        return SimulationStepResult(
            action="ball",
            events=events,
            match_status=recorded.match_status.value,
            seq=events[-1]["seq"],
            delivery_id=recorded.delivery.id,
        )

    async def _run_loop(self) -> None:
        # Ensure the demo match exists before starting ticks.
        try:
            session_factory = get_session_factory()
            async with session_factory() as session:
                await seed_demo_match(session, match_id=self.match_id)
        except Exception as exc:
            logger.exception("Failed to seed demo match '%s': %s", self.match_id, exc)

        while not self._stop_event.is_set():
            tick_started = asyncio.get_running_loop().time()
            try:
                await self.simulate_one_step(self.match_id, broadcast=True)
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.exception("Simulator tick error for '%s': %s", self.match_id, exc)

            elapsed = asyncio.get_running_loop().time() - tick_started
            sleep_for = max(0.2, self.interval_seconds - elapsed)
            try:
                await asyncio.wait_for(self._stop_event.wait(), timeout=sleep_for)
            except asyncio.TimeoutError:
                continue


demo_simulator = DemoMatchSimulator()
