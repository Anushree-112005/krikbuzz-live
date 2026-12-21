"""Pure cricket scoring rules engine (no database or I/O dependencies)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.models.delivery import ExtraType

NON_BOWLER_DISMISSALS = frozenset({"run_out", "obstructing_field", "retired_out", "timed_out"})
ALLOWED_DISMISSALS = frozenset(
    {
        "bowled",
        "caught",
        "lbw",
        "stumped",
        "run_out",
        "hit_wicket",
        "obstructing_field",
        "hit_ball_twice",
        "retired_out",
    }
)
WIDE_ALLOWED_DISMISSALS = frozenset({"stumped", "run_out", "hit_wicket", "obstructing_field"})
NOBALL_ALLOWED_DISMISSALS = frozenset({"run_out", "obstructing_field", "hit_ball_twice"})
BYE_ALLOWED_DISMISSALS = frozenset({"run_out", "obstructing_field"})


def format_overs(legal_balls: int) -> str:
    return f"{legal_balls // 6}.{legal_balls % 6}"


def compute_run_rate(runs: int, legal_balls: int) -> float:
    if legal_balls <= 0:
        return 0.0
    return round(runs / (legal_balls / 6.0), 2)


def compute_required_run_rate(
    target: int | None, runs: int, legal_balls: int, overs_limit: int
) -> float | None:
    if target is None:
        return None
    runs_remaining = target - runs
    if runs_remaining <= 0:
        return 0.0
    balls_remaining = overs_limit * 6 - legal_balls
    if balls_remaining <= 0:
        return None
    return round(runs_remaining / (balls_remaining / 6.0), 2)


def is_legal_delivery(extra_type: ExtraType) -> bool:
    return extra_type not in (ExtraType.WIDE, ExtraType.NOBALL)


@dataclass(frozen=True)
class DeliveryInput:
    runs_off_bat: int = 0
    extra_type: ExtraType = ExtraType.NONE
    extra_runs: int = 0
    is_wicket: bool = False
    dismissal_type: str | None = None
    dismissed_is_non_striker: bool = False
    commentary: str = ""
    commentary_source: str = "fallback"


@dataclass(frozen=True)
class NormalizedDelivery:
    runs_off_bat: int
    extra_type: ExtraType
    extra_runs: int
    total_runs: int
    is_legal: bool
    is_wicket: bool
    dismissal_type: str | None
    dismissed_is_non_striker: bool
    commentary: str
    commentary_source: str


def normalize_and_validate_delivery(data: DeliveryInput) -> NormalizedDelivery:
    if not isinstance(data.extra_type, ExtraType):
        raise ValueError(f"Unsupported extra_type: {data.extra_type!r}")
    if data.runs_off_bat < 0 or data.runs_off_bat > 6:
        raise ValueError("runs_off_bat must be between 0 and 6.")
    if data.extra_runs < 0 or data.extra_runs > 7:
        raise ValueError("extra_runs must be between 0 and 7.")

    extra_type = data.extra_type
    extra_runs = data.extra_runs
    runs_off_bat = data.runs_off_bat

    if extra_type == ExtraType.NONE:
        if extra_runs != 0:
            raise ValueError("extra_runs must be 0 when extra_type is 'none'.")
    elif extra_type == ExtraType.WIDE:
        if runs_off_bat != 0:
            raise ValueError("runs_off_bat must be 0 on a wide delivery.")
        if extra_runs < 1:
            raise ValueError("wide delivery requires extra_runs >= 1.")
    elif extra_type == ExtraType.NOBALL:
        if extra_runs < 1:
            raise ValueError("noball delivery requires extra_runs >= 1.")
    elif extra_type in (ExtraType.BYE, ExtraType.LEGBYE):
        if runs_off_bat != 0:
            raise ValueError(f"runs_off_bat must be 0 on a {extra_type.value} delivery.")
        if extra_runs < 1:
            raise ValueError(f"{extra_type.value} delivery requires extra_runs >= 1.")

    dismissal_type: str | None = None
    if data.is_wicket:
        dismissal_type = (data.dismissal_type or "caught").strip().lower()
        if dismissal_type not in ALLOWED_DISMISSALS:
            raise ValueError(f"Unsupported dismissal_type: {dismissal_type!r}")
        if extra_type == ExtraType.WIDE and dismissal_type not in WIDE_ALLOWED_DISMISSALS:
            raise ValueError(f"Dismissal '{dismissal_type}' is not allowed on a wide.")
        if extra_type == ExtraType.NOBALL and dismissal_type not in NOBALL_ALLOWED_DISMISSALS:
            raise ValueError(f"Dismissal '{dismissal_type}' is not allowed on a no-ball.")
        if extra_type in (ExtraType.BYE, ExtraType.LEGBYE) and dismissal_type not in BYE_ALLOWED_DISMISSALS:
            raise ValueError(f"Dismissal '{dismissal_type}' is not allowed on a {extra_type.value}.")
        if data.dismissed_is_non_striker and dismissal_type != "run_out":
            raise ValueError("Non-striker can only be dismissed via run_out.")
    elif data.dismissal_type is not None:
        raise ValueError("dismissal_type must be None when is_wicket is False.")

    return NormalizedDelivery(
        runs_off_bat=runs_off_bat,
        extra_type=extra_type,
        extra_runs=extra_runs,
        total_runs=runs_off_bat + extra_runs,
        is_legal=is_legal_delivery(extra_type),
        is_wicket=data.is_wicket,
        dismissal_type=dismissal_type,
        dismissed_is_non_striker=data.dismissed_is_non_striker if data.is_wicket else False,
        commentary=data.commentary.strip(),
        commentary_source=data.commentary_source or "fallback",
    )


def _should_swap_strike_for_runs(norm: NormalizedDelivery) -> bool:
    if norm.extra_type in (ExtraType.NONE, ExtraType.NOBALL):
        return norm.runs_off_bat % 2 == 1
    if norm.extra_type in (ExtraType.BYE, ExtraType.LEGBYE):
        return norm.extra_runs % 2 == 1
    if norm.extra_type == ExtraType.WIDE:
        # 1st wide run is penalty; additional runs (extra_runs - 1) are run between wickets.
        completed_runs = max(0, norm.extra_runs - 1)
        return completed_runs % 2 == 1
    return False


@dataclass
class BatterStats:
    player_id: str
    runs: int = 0
    balls: int = 0
    fours: int = 0
    sixes: int = 0
    is_out: bool = False
    dismissal_type: str | None = None
    on_strike: bool = False
    is_batting: bool = False

    @property
    def strike_rate(self) -> float:
        if self.balls == 0:
            return 0.0
        return round((self.runs / self.balls) * 100.0, 2)

    def to_dict(self) -> dict[str, Any]:
        return {
            "player_id": self.player_id,
            "runs": self.runs,
            "balls": self.balls,
            "fours": self.fours,
            "sixes": self.sixes,
            "strike_rate": self.strike_rate,
            "is_out": self.is_out,
            "dismissal_type": self.dismissal_type,
            "on_strike": self.on_strike,
            "is_batting": self.is_batting,
        }


@dataclass
class BowlerStats:
    player_id: str
    legal_balls: int = 0
    maidens: int = 0
    runs_conceded: int = 0
    wickets: int = 0
    wides: int = 0
    noballs: int = 0

    @property
    def overs(self) -> str:
        return format_overs(self.legal_balls)

    @property
    def economy(self) -> float:
        if self.legal_balls == 0:
            return 0.0
        return round(self.runs_conceded / (self.legal_balls / 6.0), 2)

    def to_dict(self) -> dict[str, Any]:
        return {
            "player_id": self.player_id,
            "legal_balls": self.legal_balls,
            "overs": self.overs,
            "maidens": self.maidens,
            "runs_conceded": self.runs_conceded,
            "wickets": self.wickets,
            "economy": self.economy,
            "wides": self.wides,
            "noballs": self.noballs,
        }


@dataclass
class InningsState:
    overs_limit: int
    target: int | None
    max_wickets: int
    runs: int
    wickets: int
    legal_balls: int
    extras_wides: int
    extras_noballs: int
    extras_byes: int
    extras_legbyes: int
    striker_id: str | None
    non_striker_id: str | None
    next_batter_idx: int
    current_bowler_id: str | None
    next_over_number: int
    next_ball_in_over: int
    is_completed: bool
    completion_reason: str | None
    batting_card: list[BatterStats] = field(default_factory=list)
    bowling_card: list[BowlerStats] = field(default_factory=list)
    fall_of_wickets: list[dict[str, Any]] = field(default_factory=list)
    recent_balls: list[str] = field(default_factory=list)

    @property
    def overs(self) -> str:
        return format_overs(self.legal_balls)

    @property
    def extras_total(self) -> int:
        return (
            self.extras_wides
            + self.extras_noballs
            + self.extras_byes
            + self.extras_legbyes
        )

    @property
    def crr(self) -> float:
        return compute_run_rate(self.runs, self.legal_balls)

    @property
    def rrr(self) -> float | None:
        return compute_required_run_rate(self.target, self.runs, self.legal_balls, self.overs_limit)


def _ball_badge(extra_type: ExtraType, runs_off_bat: int, extra_runs: int, is_wicket: bool) -> str:
    if is_wicket:
        return "W"
    if extra_type == ExtraType.WIDE:
        return f"{extra_runs}Wd" if extra_runs > 1 else "Wd"
    if extra_type == ExtraType.NOBALL:
        return f"{runs_off_bat + extra_runs}Nb"
    if extra_type == ExtraType.BYE:
        return f"{extra_runs}B"
    if extra_type == ExtraType.LEGBYE:
        return f"{extra_runs}Lb"
    return str(runs_off_bat)


def derive_innings_state(
    *,
    deliveries: list[Any],
    batting_order_ids: list[str],
    bowler_pool_ids: list[str],
    overs_limit: int,
    target: int | None = None,
) -> InningsState:
    """Recompute complete authoritative innings state from ordered deliveries."""
    if len(batting_order_ids) < 2:
        raise ValueError("batting_order_ids must contain at least 2 players.")
    if not bowler_pool_ids:
        raise ValueError("bowler_pool_ids must contain at least 1 bowler.")

    max_wickets = len(batting_order_ids) - 1
    max_legal_balls = overs_limit * 6

    striker_id: str | None = batting_order_ids[0]
    non_striker_id: str | None = batting_order_ids[1]
    next_batter_idx = 2
    bowler_idx = 0
    current_bowler_id: str | None = bowler_pool_ids[0]

    batting_map: dict[str, BatterStats] = {
        striker_id: BatterStats(player_id=striker_id, is_batting=True),
        non_striker_id: BatterStats(player_id=non_striker_id, is_batting=True),
    }
    batting_seen: list[str] = [striker_id, non_striker_id]

    bowling_map: dict[str, BowlerStats] = {}
    bowling_seen: list[str] = []

    runs = 0
    wickets = 0
    legal_balls = 0
    extras_wides = 0
    extras_noballs = 0
    extras_byes = 0
    extras_legbyes = 0
    is_completed = False
    completion_reason: str | None = None
    fall_of_wickets: list[dict[str, Any]] = []
    recent_balls: list[str] = []

    # Track per-over bowler-charged runs and legal balls for maiden calculation.
    over_tracker_bowler: str | None = None
    over_tracker_runs_conceded = 0
    over_tracker_legal_balls = 0

    for d in deliveries:
        extra_type = d.extra_type if isinstance(d.extra_type, ExtraType) else ExtraType(d.extra_type)
        norm = NormalizedDelivery(
            runs_off_bat=d.runs_off_bat,
            extra_type=extra_type,
            extra_runs=d.extra_runs,
            total_runs=d.total_runs,
            is_legal=d.is_legal,
            is_wicket=d.is_wicket,
            dismissal_type=d.dismissal_type,
            dismissed_is_non_striker=(d.dismissed_player_id == d.non_striker_id) if d.is_wicket else False,
            commentary=d.commentary or "",
            commentary_source=d.commentary_source or "fallback",
        )

        batter_id = d.batter_id
        non_striker_rec_id = d.non_striker_id
        bowler_id = d.bowler_id

        # Ensure records exist even if an admin manually picked a specific batter/bowler.
        if batter_id not in batting_map:
            batting_map[batter_id] = BatterStats(player_id=batter_id, is_batting=True)
            batting_seen.append(batter_id)
        if non_striker_rec_id not in batting_map:
            batting_map[non_striker_rec_id] = BatterStats(player_id=non_striker_rec_id, is_batting=True)
            batting_seen.append(non_striker_rec_id)
        if bowler_id not in bowling_map:
            bowling_map[bowler_id] = BowlerStats(player_id=bowler_id)
            bowling_seen.append(bowler_id)

        striker_id = batter_id
        non_striker_id = non_striker_rec_id
        current_bowler_id = bowler_id

        b_stat = batting_map[batter_id]
        bw_stat = bowling_map[bowler_id]

        # Batter stats
        b_stat.runs += norm.runs_off_bat
        if norm.runs_off_bat == 4:
            b_stat.fours += 1
        elif norm.runs_off_bat == 6:
            b_stat.sixes += 1
        if extra_type != ExtraType.WIDE:
            b_stat.balls += 1

        # Team totals & extras
        runs += norm.total_runs
        bowler_runs_this_ball = 0
        if extra_type == ExtraType.WIDE:
            extras_wides += norm.extra_runs
            bw_stat.wides += norm.extra_runs
            bowler_runs_this_ball = norm.extra_runs
        elif extra_type == ExtraType.NOBALL:
            extras_noballs += norm.extra_runs
            bw_stat.noballs += norm.extra_runs
            bowler_runs_this_ball = norm.runs_off_bat + norm.extra_runs
        elif extra_type == ExtraType.BYE:
            extras_byes += norm.extra_runs
        elif extra_type == ExtraType.LEGBYE:
            extras_legbyes += norm.extra_runs
        else:
            bowler_runs_this_ball = norm.runs_off_bat

        bw_stat.runs_conceded += bowler_runs_this_ball

        # Legal balls & over maiden tracking
        if over_tracker_bowler != bowler_id:
            over_tracker_bowler = bowler_id
            over_tracker_runs_conceded = 0
            over_tracker_legal_balls = 0
        over_tracker_runs_conceded += bowler_runs_this_ball

        over_completed = False
        if norm.is_legal:
            legal_balls += 1
            bw_stat.legal_balls += 1
            over_tracker_legal_balls += 1
            if legal_balls % 6 == 0:
                over_completed = True
                if over_tracker_legal_balls == 6 and over_tracker_runs_conceded == 0:
                    bw_stat.maidens += 1
                over_tracker_runs_conceded = 0
                over_tracker_legal_balls = 0

        # Strike rotation from runs BEFORE wicket replacement/over swap
        if _should_swap_strike_for_runs(norm):
            striker_id, non_striker_id = non_striker_id, striker_id

        # Wicket handling
        if norm.is_wicket:
            wickets += 1
            dismissed_id = d.dismissed_player_id or batter_id
            if dismissed_id not in batting_map:
                batting_map[dismissed_id] = BatterStats(player_id=dismissed_id)
                batting_seen.append(dismissed_id)
            out_stat = batting_map[dismissed_id]
            out_stat.is_out = True
            out_stat.is_batting = False
            out_stat.dismissal_type = norm.dismissal_type or "out"

            if (norm.dismissal_type or "") not in NON_BOWLER_DISMISSALS:
                bw_stat.wickets += 1

            fall_of_wickets.append(
                {
                    "wicket": wickets,
                    "runs": runs,
                    "overs": format_overs(legal_balls),
                    "player_id": dismissed_id,
                    "dismissal_type": out_stat.dismissal_type,
                }
            )

            # Bring in next batter if innings isn't already all out
            replacement_id: str | None = None
            if wickets < max_wickets and next_batter_idx < len(batting_order_ids):
                replacement_id = batting_order_ids[next_batter_idx]
                next_batter_idx += 1
                batting_map[replacement_id] = BatterStats(player_id=replacement_id, is_batting=True)
                batting_seen.append(replacement_id)

            if dismissed_id == striker_id:
                striker_id = replacement_id
            elif dismissed_id == non_striker_id:
                non_striker_id = replacement_id

        recent_balls.append(
            _ball_badge(extra_type, norm.runs_off_bat, norm.extra_runs, norm.is_wicket)
        )

        # Completion checks
        if target is not None and runs >= target:
            is_completed = True
            completion_reason = "won_by_wickets"
        elif wickets >= max_wickets:
            is_completed = True
            if target is not None:
                completion_reason = "tied" if runs == target - 1 else "won_by_runs"
            else:
                completion_reason = "all_out"
        elif legal_balls >= max_legal_balls:
            is_completed = True
            if target is not None:
                completion_reason = "tied" if runs == target - 1 else "won_by_runs"
            else:
                completion_reason = "overs_completed"

        # End-of-over strike swap & bowler rotation (only if innings continues)
        if over_completed and not is_completed:
            striker_id, non_striker_id = non_striker_id, striker_id
            if len(bowler_pool_ids) > 1:
                try:
                    cur_idx = bowler_pool_ids.index(bowler_id)
                except ValueError:
                    cur_idx = bowler_idx
                bowler_idx = (cur_idx + 1) % len(bowler_pool_ids)
                current_bowler_id = bowler_pool_ids[bowler_idx]

    # Mark active striker/non-striker flags
    for pid, stat in batting_map.items():
        stat.on_strike = (not is_completed) and (pid == striker_id)
        if stat.is_out:
            stat.is_batting = False

    batting_card = [batting_map[pid] for pid in batting_seen]
    bowling_card = [bowling_map[pid] for pid in bowling_seen]

    return InningsState(
        overs_limit=overs_limit,
        target=target,
        max_wickets=max_wickets,
        runs=runs,
        wickets=wickets,
        legal_balls=legal_balls,
        extras_wides=extras_wides,
        extras_noballs=extras_noballs,
        extras_byes=extras_byes,
        extras_legbyes=extras_legbyes,
        striker_id=striker_id,
        non_striker_id=non_striker_id,
        next_batter_idx=next_batter_idx,
        current_bowler_id=current_bowler_id,
        next_over_number=legal_balls // 6,
        next_ball_in_over=(legal_balls % 6) + 1,
        is_completed=is_completed,
        completion_reason=completion_reason,
        batting_card=batting_card,
        bowling_card=bowling_card,
        fall_of_wickets=fall_of_wickets,
        recent_balls=recent_balls[-12:],
    )
