from typing import Any

from pydantic import BaseModel, Field

from app.models.delivery import ExtraType


class MatchSummaryScore(BaseModel):
    batting_team: str
    bowling_team: str
    runs: int
    wickets: int
    legal_balls: int
    overs: str
    crr: float
    rrr: float | None = None
    recent_balls: list[str] = Field(default_factory=list)


class MatchSummaryOut(BaseModel):
    id: str
    title: str
    team_a_name: str
    team_a_short: str
    team_b_name: str
    team_b_short: str
    venue: str
    overs_limit: int
    status: str
    current_innings: int
    target: int | None = None
    result_text: str | None = None
    is_demo: bool
    latest_seq: int
    score: MatchSummaryScore | None = None


class MatchesListResponse(BaseModel):
    matches: list[MatchSummaryOut]


class BallsListResponse(BaseModel):
    balls: list[dict[str, Any]]


class SimulateRequest(BaseModel):
    """Optional overrides for admin manual scoring; empty body simulates a realistic ball."""

    count: int = Field(default=1, ge=1, le=12)
    runs_off_bat: int | None = Field(default=None, ge=0, le=6)
    extra_type: ExtraType | None = None
    extra_runs: int | None = Field(default=None, ge=0, le=7)
    is_wicket: bool = False
    dismissal_type: str | None = None
    dismissed_is_non_striker: bool = False
    bowler_id: str | None = None
    commentary: str | None = Field(default=None, max_length=240)
