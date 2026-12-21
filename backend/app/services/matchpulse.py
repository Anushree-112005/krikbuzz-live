"""MatchPulse analytics engine.

MatchPulse is an unofficial momentum and win-probability estimate computed
exclusively from recorded match deliveries and match state. It must never be
presented as an official cricket statistic.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from app.models.delivery import ExtraType

MATCHPULSE_DISCLAIMER = (
    "MatchPulse is an unofficial Krikbuzz Live analytics index derived solely "
    "from recorded deliveries and match state."
)

# Momentum scale is [-100, +100]: positive = batting advantage, negative = bowling advantage.
MOMENTUM_DECAY = 0.88
MOMENTUM_MIN = -100.0
MOMENTUM_MAX = 100.0
TURNING_POINT_THRESHOLD = 12.0


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def bucket_for_over_runs(runs: int) -> str:
    if runs <= 5:
        return "0-5"
    if runs <= 10:
        return "6-10"
    return "11+"


def phase_info(over_number: int, overs_limit: int) -> tuple[str, float, float]:
    """Return (phase_name, expected_runs_per_ball, phase_multiplier)."""
    if overs_limit <= 0:
        return ("middle", 1.25, 1.0)
    progress = over_number / overs_limit
    if progress < 0.30:
        return ("powerplay", 1.30, 1.05)
    if progress < 0.75:
        return ("middle", 1.20, 1.00)
    return ("death", 1.65, 1.20)


def momentum_label(score: float) -> str:
    if score >= 35.0:
        return "Strong Batting"
    if score >= 12.0:
        return "Batting Edge"
    if score <= -35.0:
        return "Strong Bowling"
    if score <= -12.0:
        return "Bowling Edge"
    return "Balanced"


@dataclass(frozen=True)
class PulseBreakdown:
    phase: str
    phase_multiplier: float
    expected_runs_per_ball: float
    runs_component: float
    boundary_bonus: float
    wicket_penalty: float
    extras_penalty: float
    dot_pressure: float
    raw_delta: float


@dataclass(frozen=True)
class MatchPulsePoint:
    momentum_delta: float
    momentum_score: float
    win_prob_batting: float
    is_turning_point: bool
    explanation: str
    breakdown: PulseBreakdown


def estimate_win_probability_batting(
    *,
    innings_number: int,
    runs: int,
    wickets: int,
    legal_balls: int,
    overs_limit: int,
    target: int | None,
    max_wickets: int = 10,
) -> float:
    """Estimate batting team win probability (0..100) from actual match state only."""
    max_balls = max(1, overs_limit * 6)
    balls_remaining = max(0, max_balls - legal_balls)
    wickets_in_hand = max(0, max_wickets - wickets)

    if innings_number == 2 and target is not None:
        runs_needed = target - runs
        if runs_needed <= 0:
            return 100.0
        if wickets_in_hand == 0 or balls_remaining == 0:
            return 50.0 if runs_needed == 1 else 0.0

        current_rpo = (runs / (legal_balls / 6.0)) if legal_balls > 0 else 0.0
        required_rpo = runs_needed / (balls_remaining / 6.0)

        # Combine run-rate edge, wickets in hand relative to balls left, and par resource factor.
        rate_diff = current_rpo - required_rpo
        if legal_balls < 12:
            # Early in chase, blend against neutral par RPO (8.0) to avoid huge swings after ball 1.
            rate_diff = (8.0 - required_rpo) * 0.75 + rate_diff * 0.25

        wicket_ratio = wickets_in_hand / max(1, max_wickets)
        progress = legal_balls / max_balls
        resource_bonus = (wicket_ratio - (1.0 - progress * 0.6)) * 2.2
        pressure_penalty = max(0.0, required_rpo - 10.5) * 0.35

        logit = 0.32 * rate_diff + resource_bonus - pressure_penalty
        prob = 100.0 / (1.0 + math.exp(-clamp(logit, -6.0, 6.0)))
        return round(clamp(prob, 2.0, 98.0), 1)

    # First innings: compare pace projection against par score for format (8.0 rpo baseline).
    if wickets_in_hand == 0 or balls_remaining == 0:
        par_score = 8.0 * overs_limit
        diff = runs - par_score
        prob = 100.0 / (1.0 + math.exp(-clamp(diff / max(10.0, overs_limit * 1.4), -4.0, 4.0)))
        return round(clamp(prob, 5.0, 95.0), 1)

    par_rpo = 8.0
    if legal_balls == 0:
        return 50.0

    current_rpo = runs / (legal_balls / 6.0)
    # Damp early-over run-rate volatility.
    stability = min(1.0, legal_balls / 24.0)
    effective_rpo = par_rpo * (1.0 - stability) + current_rpo * stability
    wicket_factor = (wickets_in_hand / max(1, max_wickets)) - (1.0 - 0.55 * (legal_balls / max_balls))

    logit = 0.28 * (effective_rpo - par_rpo) + 2.4 * wicket_factor
    prob = 100.0 / (1.0 + math.exp(-clamp(logit, -5.0, 5.0)))
    return round(clamp(prob, 5.0, 95.0), 1)


def _explain_delivery_pulse(
    *,
    runs_off_bat: int,
    extra_type: ExtraType,
    total_runs: int,
    is_wicket: bool,
    dismissal_type: str | None,
    phase: str,
    delta: float,
    consecutive_dots: int,
) -> str:
    if is_wicket:
        how = (dismissal_type or "wicket").replace("_", " ")
        return f"Wicket ({how}) swung momentum to bowling ({delta:+.1f}) in the {phase} phase."
    if runs_off_bat == 6:
        return f"Six lifted batting momentum ({delta:+.1f}) during the {phase} phase."
    if runs_off_bat == 4:
        return f"Four boosted batting momentum ({delta:+.1f}) during the {phase} phase."
    if extra_type in (ExtraType.WIDE, ExtraType.NOBALL):
        label = "Wide" if extra_type == ExtraType.WIDE else "No-ball"
        return f"{label} conceded {total_runs} extra run(s), edging momentum to batting ({delta:+.1f})."
    if total_runs == 0:
        if consecutive_dots >= 3:
            return f"Dot ball #{consecutive_dots} in a row built bowling pressure ({delta:+.1f})."
        return f"Dot ball tilted momentum slightly toward bowling ({delta:+.1f})."
    return f"{total_runs} run(s) added in the {phase} phase ({delta:+.1f} momentum shift)."


def compute_delivery_pulse(
    *,
    prev_momentum: float,
    consecutive_dots_before: int,
    innings_number: int,
    over_number: int,
    overs_limit: int,
    target: int | None,
    runs_after: int,
    wickets_after: int,
    legal_balls_after: int,
    runs_off_bat: int,
    extra_type: ExtraType,
    total_runs: int,
    is_legal: bool,
    is_wicket: bool,
    dismissal_type: str | None = None,
    max_wickets: int = 10,
) -> MatchPulsePoint:
    phase, expected_rpb, phase_mult = phase_info(over_number, overs_limit)

    if is_legal:
        runs_component = (total_runs - expected_rpb) * 2.8
    else:
        # Illegal balls always cede pressure to batting even if 0 runs off bat.
        runs_component = total_runs * 2.4

    boundary_bonus = 0.0
    if runs_off_bat == 6:
        boundary_bonus = 6.5
    elif runs_off_bat == 4:
        boundary_bonus = 4.0

    wicket_penalty = -21.0 if is_wicket else 0.0
    extras_penalty = 1.8 if extra_type in (ExtraType.WIDE, ExtraType.NOBALL) else 0.0

    consecutive_dots_after = consecutive_dots_before + 1 if (is_legal and total_runs == 0 and not is_wicket) else 0
    dot_pressure = 0.0
    if consecutive_dots_after >= 2:
        dot_pressure = -min(4.0, (consecutive_dots_after - 1) * 1.1)

    raw_delta = (runs_component + boundary_bonus + wicket_penalty + extras_penalty + dot_pressure) * phase_mult
    momentum_delta = round(clamp(raw_delta, -40.0, 40.0), 2)
    momentum_score = round(clamp(prev_momentum * MOMENTUM_DECAY + momentum_delta, MOMENTUM_MIN, MOMENTUM_MAX), 2)

    win_prob = estimate_win_probability_batting(
        innings_number=innings_number,
        runs=runs_after,
        wickets=wickets_after,
        legal_balls=legal_balls_after,
        overs_limit=overs_limit,
        target=target,
        max_wickets=max_wickets,
    )

    is_tp = bool(is_wicket or abs(momentum_delta) >= TURNING_POINT_THRESHOLD)
    explanation = _explain_delivery_pulse(
        runs_off_bat=runs_off_bat,
        extra_type=extra_type,
        total_runs=total_runs,
        is_wicket=is_wicket,
        dismissal_type=dismissal_type,
        phase=phase,
        delta=momentum_delta,
        consecutive_dots=consecutive_dots_after,
    )

    breakdown = PulseBreakdown(
        phase=phase,
        phase_multiplier=phase_mult,
        expected_runs_per_ball=expected_rpb,
        runs_component=round(runs_component, 2),
        boundary_bonus=round(boundary_bonus, 2),
        wicket_penalty=round(wicket_penalty, 2),
        extras_penalty=round(extras_penalty, 2),
        dot_pressure=round(dot_pressure, 2),
        raw_delta=round(raw_delta, 2),
    )

    return MatchPulsePoint(
        momentum_delta=momentum_delta,
        momentum_score=momentum_score,
        win_prob_batting=win_prob,
        is_turning_point=is_tp,
        explanation=explanation,
        breakdown=breakdown,
    )


def build_matchpulse_analytics(
    *,
    deliveries: list[Any],
    innings_number: int,
    overs_limit: int,
    target: int | None,
    current_runs: int,
    current_wickets: int,
    legal_balls: int,
    max_wickets: int = 10,
) -> dict[str, Any]:
    """Build MatchPulse visualization & turning-point summary from stored deliveries."""
    series: list[dict[str, Any]] = []
    turning_points: list[dict[str, Any]] = []
    overs_map: dict[int, dict[str, Any]] = {}

    prev_momentum = 0.0
    consecutive_dots = 0
    running_runs = 0
    running_wickets = 0
    running_legal_balls = 0

    for d in deliveries:
        extra_type = d.extra_type if isinstance(d.extra_type, ExtraType) else ExtraType(d.extra_type)
        running_runs += d.total_runs
        if d.is_wicket:
            running_wickets += 1
        if d.is_legal:
            running_legal_balls += 1

        point = compute_delivery_pulse(
            prev_momentum=prev_momentum,
            consecutive_dots_before=consecutive_dots,
            innings_number=innings_number,
            over_number=d.over_number,
            overs_limit=overs_limit,
            target=target,
            runs_after=running_runs,
            wickets_after=running_wickets,
            legal_balls_after=running_legal_balls,
            runs_off_bat=d.runs_off_bat,
            extra_type=extra_type,
            total_runs=d.total_runs,
            is_legal=d.is_legal,
            is_wicket=d.is_wicket,
            dismissal_type=d.dismissal_type,
            max_wickets=max_wickets,
        )

        prev_momentum = point.momentum_score
        if d.is_legal and d.total_runs == 0 and not d.is_wicket:
            consecutive_dots += 1
        else:
            consecutive_dots = 0

        over_label = f"{d.over_number}.{d.ball_in_over}"
        entry = {
            "seq": d.seq,
            "innings": d.innings_number,
            "over_number": d.over_number,
            "over": d.over_number + 1,
            "ball_in_over": d.ball_in_over,
            "over_label": over_label,
            "total_runs": d.total_runs,
            "runs_off_bat": d.runs_off_bat,
            "extra_type": extra_type.value,
            "is_legal": d.is_legal,
            "is_wicket": d.is_wicket,
            "momentum_delta": point.momentum_delta,
            "momentum_score": point.momentum_score,
            "win_prob_batting": point.win_prob_batting,
            "is_turning_point": point.is_turning_point,
            "explanation": point.explanation,
        }
        series.append(entry)
        if point.is_turning_point:
            turning_points.append(entry)

        ov = overs_map.setdefault(
            d.over_number,
            {
                "over_number": d.over_number,
                "over": d.over_number + 1,
                "runs": 0,
                "wickets": 0,
                "legal_balls": 0,
                "dots": 0,
                "fours": 0,
                "sixes": 0,
                "momentum_delta": 0.0,
            },
        )
        ov["runs"] += d.total_runs
        if d.is_wicket:
            ov["wickets"] += 1
        if d.is_legal:
            ov["legal_balls"] += 1
        if d.is_legal and d.total_runs == 0 and not d.is_wicket:
            ov["dots"] += 1
        if d.runs_off_bat == 4:
            ov["fours"] += 1
        if d.runs_off_bat == 6:
            ov["sixes"] += 1
        ov["momentum_delta"] = round(ov["momentum_delta"] + point.momentum_delta, 2)

    over_summary = []
    for ov_num in sorted(overs_map.keys()):
        row = overs_map[ov_num]
        row["bucket"] = bucket_for_over_runs(row["runs"])
        row["is_completed"] = row["legal_balls"] == 6
        over_summary.append(row)

    current_momentum = prev_momentum if series else 0.0
    current_win_prob = (
        series[-1]["win_prob_batting"]
        if series
        else estimate_win_probability_batting(
            innings_number=innings_number,
            runs=current_runs,
            wickets=current_wickets,
            legal_balls=legal_balls,
            overs_limit=overs_limit,
            target=target,
            max_wickets=max_wickets,
        )
    )

    turning_points_sorted = sorted(
        turning_points,
        key=lambda item: abs(item["momentum_delta"]),
        reverse=True,
    )[:8]

    return {
        "is_official_stat": False,
        "disclaimer": MATCHPULSE_DISCLAIMER,
        "innings": innings_number,
        "current_momentum": round(current_momentum, 2),
        "momentum_label": momentum_label(current_momentum),
        "win_prob_batting": current_win_prob,
        "win_prob_bowling": round(100.0 - current_win_prob, 1),
        "series": series,
        "turning_points": turning_points_sorted,
        "over_summary": over_summary,
    }
