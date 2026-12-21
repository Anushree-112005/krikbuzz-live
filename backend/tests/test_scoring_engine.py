from dataclasses import dataclass

import pytest

from app.models.delivery import ExtraType
from app.services.scoring_engine import (
    DeliveryInput,
    compute_required_run_rate,
    compute_run_rate,
    derive_innings_state,
    format_overs,
    normalize_and_validate_delivery,
)


@dataclass
class FakeDelivery:
    batter_id: str
    non_striker_id: str
    bowler_id: str
    runs_off_bat: int = 0
    extra_type: ExtraType = ExtraType.NONE
    extra_runs: int = 0
    is_wicket: bool = False
    dismissal_type: str | None = None
    dismissed_player_id: str | None = None
    commentary: str = ""
    commentary_source: str = "fallback"

    @property
    def is_legal(self) -> bool:
        return self.extra_type not in (ExtraType.WIDE, ExtraType.NOBALL)

    @property
    def total_runs(self) -> int:
        return self.runs_off_bat + self.extra_runs


BATTERS = [f"B{i}" for i in range(1, 12)]
BOWLERS = ["W1", "W2", "W3"]


def _play(
    inputs: list[DeliveryInput],
    *,
    batters: list[str] = BATTERS,
    bowlers: list[str] = BOWLERS,
    overs_limit: int = 2,
    target: int | None = None,
):
    recorded: list[FakeDelivery] = []
    for item in inputs:
        norm = normalize_and_validate_delivery(item)
        state = derive_innings_state(
            deliveries=recorded,
            batting_order_ids=batters,
            bowler_pool_ids=bowlers,
            overs_limit=overs_limit,
            target=target,
        )
        assert not state.is_completed, "Attempted delivery after innings completed"
        dismissed_id = None
        if norm.is_wicket:
            dismissed_id = (
                state.non_striker_id
                if norm.dismissed_is_non_striker
                else state.striker_id
            )
        recorded.append(
            FakeDelivery(
                batter_id=state.striker_id,
                non_striker_id=state.non_striker_id,
                bowler_id=state.current_bowler_id,
                runs_off_bat=norm.runs_off_bat,
                extra_type=norm.extra_type,
                extra_runs=norm.extra_runs,
                is_wicket=norm.is_wicket,
                dismissal_type=norm.dismissal_type,
                dismissed_player_id=dismissed_id,
            )
        )
    return derive_innings_state(
        deliveries=recorded,
        batting_order_ids=batters,
        bowler_pool_ids=bowlers,
        overs_limit=overs_limit,
        target=target,
    )


def test_format_overs_and_rates() -> None:
    assert format_overs(0) == "0.0"
    assert format_overs(5) == "0.5"
    assert format_overs(6) == "1.0"
    assert format_overs(15) == "2.3"
    assert compute_run_rate(10, 0) == 0.0
    assert compute_run_rate(18, 12) == 9.0
    assert compute_required_run_rate(None, 20, 12, 20) is None
    assert compute_required_run_rate(100, 100, 60, 20) == 0.0
    assert compute_required_run_rate(120, 90, 90, 20) == 6.0


def test_normal_deliveries_boundaries_and_strike_rotation() -> None:
    state = _play(
        [
            DeliveryInput(runs_off_bat=1),  # B1 -> 1, swap -> B2 strikes
            DeliveryInput(runs_off_bat=4),  # B2 -> 4, B2 stays
            DeliveryInput(runs_off_bat=6),  # B2 -> 6, B2 stays
            DeliveryInput(runs_off_bat=3),  # B2 -> 3, swap -> B1 strikes
            DeliveryInput(runs_off_bat=0),  # B1 -> 0, B1 stays
            DeliveryInput(runs_off_bat=1),  # B1 -> 1, swap + over-end swap => B1 stays!
        ],
        overs_limit=5,
    )
    assert state.runs == 15
    assert state.wickets == 0
    assert state.legal_balls == 6
    assert state.overs == "1.0"
    assert state.striker_id == "B1"
    assert state.non_striker_id == "B2"
    assert state.current_bowler_id == "W2"

    b1 = next(b for b in state.batting_card if b.player_id == "B1")
    b2 = next(b for b in state.batting_card if b.player_id == "B2")
    assert (b1.runs, b1.balls, b1.fours, b1.sixes) == (2, 3, 0, 0)
    assert (b2.runs, b2.balls, b2.fours, b2.sixes) == (13, 3, 1, 1)
    assert b2.strike_rate == round((13 / 3) * 100, 2)


def test_wides_and_noballs_do_not_advance_legal_balls() -> None:
    state = _play(
        [
            DeliveryInput(extra_type=ExtraType.WIDE, extra_runs=1),  # no ball faced, no strike swap
            DeliveryInput(extra_type=ExtraType.WIDE, extra_runs=2),  # 1 ran between wickets -> swap to B2
            DeliveryInput(extra_type=ExtraType.NOBALL, extra_runs=1, runs_off_bat=4),  # B2 gets 4, 1 ball faced, +5 total
            DeliveryInput(runs_off_bat=0),  # first legal ball!
        ],
        overs_limit=5,
    )
    assert state.runs == 8
    assert state.legal_balls == 1
    assert state.overs == "0.1"
    assert state.extras_wides == 3
    assert state.extras_noballs == 1
    assert state.extras_total == 4

    b1 = next(b for b in state.batting_card if b.player_id == "B1")
    b2 = next(b for b in state.batting_card if b.player_id == "B2")
    assert (b1.runs, b1.balls) == (0, 0)  # wides don't count as balls faced
    assert (b2.runs, b2.balls, b2.fours) == (4, 2, 1)  # no-ball + legal dot

    w1 = state.bowling_card[0]
    assert (w1.legal_balls, w1.runs_conceded, w1.wides, w1.noballs) == (1, 8, 3, 1)


def test_byes_and_legbyes_not_charged_to_bowler_or_batter() -> None:
    state = _play(
        [
            DeliveryInput(extra_type=ExtraType.BYE, extra_runs=1),  # swap -> B2
            DeliveryInput(extra_type=ExtraType.LEGBYE, extra_runs=2),  # stay -> B2
            DeliveryInput(extra_type=ExtraType.LEGBYE, extra_runs=1),  # swap -> B1
            DeliveryInput(runs_off_bat=0),
            DeliveryInput(runs_off_bat=0),
            DeliveryInput(runs_off_bat=0),
        ],
        overs_limit=5,
    )
    assert state.runs == 4
    assert state.legal_balls == 6
    assert state.extras_byes == 1
    assert state.extras_legbyes == 3
    assert state.extras_total == 4

    # All batters scored 0 off the bat.
    assert sum(b.runs for b in state.batting_card) == 0
    # Bowler concedes 0 runs (only byes/legbyes) -> counts as maiden over!
    w1 = state.bowling_card[0]
    assert w1.runs_conceded == 0
    assert w1.maidens == 1
    assert w1.economy == 0.0


def test_wickets_non_striker_runout_and_all_out() -> None:
    state = _play(
        [
            DeliveryInput(is_wicket=True, dismissal_type="bowled"),  # B1 out, bowler wicket, B3 in
            DeliveryInput(is_wicket=True, dismissal_type="run_out", dismissed_is_non_striker=True),  # B2 out, NOT bowler wicket, B4 in
        ],
        batters=["B1", "B2", "B3", "B4"],
        overs_limit=2,
    )
    assert state.wickets == 2
    assert state.striker_id == "B3"
    assert state.non_striker_id == "B4"
    assert state.bowling_card[0].wickets == 1  # run_out excluded

    # 3rd wicket ends innings (4-player team -> max 3 wickets)
    state_all_out = _play(
        [
            DeliveryInput(is_wicket=True, dismissal_type="bowled"),
            DeliveryInput(is_wicket=True, dismissal_type="run_out", dismissed_is_non_striker=True),
            DeliveryInput(is_wicket=True, dismissal_type="caught"),
        ],
        batters=["B1", "B2", "B3", "B4"],
        overs_limit=2,
    )
    assert state_all_out.is_completed is True
    assert state_all_out.completion_reason == "all_out"
    assert len(state_all_out.fall_of_wickets) == 3


def test_overs_limit_and_second_innings_chase_outcomes() -> None:
    # 1st innings completes at overs limit (1 over)
    first_inn = _play([DeliveryInput(runs_off_bat=2)] * 6, overs_limit=1)
    assert first_inn.is_completed is True
    assert first_inn.completion_reason == "overs_completed"
    assert first_inn.runs == 12

    # 2nd innings chase wins by wickets mid-over
    chase_win = _play(
        [DeliveryInput(runs_off_bat=6), DeliveryInput(runs_off_bat=6), DeliveryInput(runs_off_bat=4)],
        overs_limit=1,
        target=13,
    )
    assert chase_win.is_completed is True
    assert chase_win.completion_reason == "won_by_wickets"
    assert chase_win.legal_balls == 3

    # 2nd innings defended (won by runs)
    defended = _play([DeliveryInput(runs_off_bat=1)] * 6, overs_limit=1, target=13)
    assert defended.is_completed is True
    assert defended.completion_reason == "won_by_runs"

    # 2nd innings exact tie
    tied = _play([DeliveryInput(runs_off_bat=2)] * 6, overs_limit=1, target=13)
    assert tied.is_completed is True
    assert tied.completion_reason == "tied"


def test_invalid_delivery_inputs_rejected() -> None:
    with pytest.raises(ValueError):
        normalize_and_validate_delivery(DeliveryInput(runs_off_bat=7))
    with pytest.raises(ValueError):
        normalize_and_validate_delivery(DeliveryInput(runs_off_bat=2, extra_type=ExtraType.WIDE, extra_runs=1))
    with pytest.raises(ValueError):
        normalize_and_validate_delivery(DeliveryInput(extra_type=ExtraType.WIDE, extra_runs=0))
    with pytest.raises(ValueError):
        normalize_and_validate_delivery(
            DeliveryInput(extra_type=ExtraType.NOBALL, extra_runs=1, is_wicket=True, dismissal_type="bowled")
        )
    with pytest.raises(ValueError):
        normalize_and_validate_delivery(
            DeliveryInput(extra_type=ExtraType.WIDE, extra_runs=1, is_wicket=True, dismissal_type="caught")
        )
    with pytest.raises(ValueError):
        normalize_and_validate_delivery(
            DeliveryInput(is_wicket=True, dismissal_type="bowled", dismissed_is_non_striker=True)
        )
    with pytest.raises(ValueError):
        normalize_and_validate_delivery(DeliveryInput(is_wicket=False, dismissal_type="bowled"))
