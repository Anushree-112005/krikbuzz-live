from dataclasses import dataclass

from app.models.delivery import ExtraType
from app.services.matchpulse import (
    bucket_for_over_runs,
    build_matchpulse_analytics,
    compute_delivery_pulse,
    estimate_win_probability_batting,
)


@dataclass
class PulseDelivery:
    seq: int
    innings_number: int
    over_number: int
    ball_in_over: int
    runs_off_bat: int
    extra_type: ExtraType
    total_runs: int
    is_legal: bool
    is_wicket: bool
    dismissal_type: str | None = None


def test_boundary_lifts_and_wicket_drops_momentum() -> None:
    six_pulse = compute_delivery_pulse(
        prev_momentum=0.0,
        consecutive_dots_before=0,
        innings_number=1,
        over_number=0,
        overs_limit=20,
        target=None,
        runs_after=6,
        wickets_after=0,
        legal_balls_after=1,
        runs_off_bat=6,
        extra_type=ExtraType.NONE,
        total_runs=6,
        is_legal=True,
        is_wicket=False,
    )
    assert six_pulse.momentum_delta > 12.0
    assert six_pulse.momentum_score > 12.0
    assert six_pulse.is_turning_point is True
    assert "six" in six_pulse.explanation.lower()

    wicket_pulse = compute_delivery_pulse(
        prev_momentum=six_pulse.momentum_score,
        consecutive_dots_before=0,
        innings_number=1,
        over_number=0,
        overs_limit=20,
        target=None,
        runs_after=6,
        wickets_after=1,
        legal_balls_after=2,
        runs_off_bat=0,
        extra_type=ExtraType.NONE,
        total_runs=0,
        is_legal=True,
        is_wicket=True,
        dismissal_type="bowled",
    )
    assert wicket_pulse.momentum_delta < -15.0
    assert wicket_pulse.momentum_score < six_pulse.momentum_score
    assert wicket_pulse.is_turning_point is True
    assert "wicket" in wicket_pulse.explanation.lower()


def test_win_probability_terminal_states() -> None:
    assert (
        estimate_win_probability_batting(
            innings_number=2, runs=150, wickets=4, legal_balls=100, overs_limit=20, target=150
        )
        == 100.0
    )
    assert (
        estimate_win_probability_batting(
            innings_number=2, runs=140, wickets=10, legal_balls=100, overs_limit=20, target=150
        )
        == 0.0
    )
    assert (
        estimate_win_probability_batting(
            innings_number=2, runs=149, wickets=5, legal_balls=120, overs_limit=20, target=150
        )
        == 50.0
    )


def test_build_matchpulse_analytics_from_recorded_balls() -> None:
    deliveries = [
        PulseDelivery(1, 1, 0, 1, 0, ExtraType.NONE, 0, True, False),
        PulseDelivery(2, 1, 0, 2, 0, ExtraType.NONE, 0, True, False),
        PulseDelivery(3, 1, 0, 3, 4, ExtraType.NONE, 4, True, False),
        PulseDelivery(4, 1, 0, 4, 6, ExtraType.NONE, 6, True, False),
        PulseDelivery(5, 1, 0, 5, 0, ExtraType.NONE, 0, True, True, "caught"),
        PulseDelivery(6, 1, 0, 6, 1, ExtraType.NONE, 1, True, False),
    ]
    analytics = build_matchpulse_analytics(
        deliveries=deliveries,
        innings_number=1,
        overs_limit=20,
        target=None,
        current_runs=11,
        current_wickets=1,
        legal_balls=6,
    )
    assert analytics["is_official_stat"] is False
    assert "unofficial" in analytics["disclaimer"].lower()
    assert len(analytics["series"]) == 6
    assert analytics["turning_points"]
    assert abs(analytics["turning_points"][0]["momentum_delta"]) >= abs(
        analytics["turning_points"][-1]["momentum_delta"]
    )
    assert len(analytics["over_summary"]) == 1
    assert analytics["over_summary"][0]["runs"] == 11
    assert analytics["over_summary"][0]["bucket"] == "11+"
    assert analytics["over_summary"][0]["is_completed"] is True
    assert bucket_for_over_runs(5) == "0-5"
    assert bucket_for_over_runs(8) == "6-10"
    assert bucket_for_over_runs(11) == "11+"
