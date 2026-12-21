from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.models.delivery import ExtraType


class DeliveryRecordOut(BaseModel):
    id: str
    match_id: str
    innings: int
    seq: int
    over_number: int
    over: int
    ball_in_over: int
    over_label: str
    batter_id: str
    batter_name: str | None = None
    non_striker_id: str
    non_striker_name: str | None = None
    bowler_id: str
    bowler_name: str | None = None
    runs_off_bat: int
    extra_type: ExtraType
    extra_runs: int
    total_runs: int
    is_legal: bool
    is_wicket: bool
    dismissal_type: str | None = None
    dismissed_player_id: str | None = None
    commentary: str
    commentary_source: str
    momentum_delta: float
    momentum_score: float
    win_prob_batting: float
    created_at: datetime | None = None


class BatterCardRow(BaseModel):
    player_id: str
    name: str
    runs: int
    balls: int
    fours: int
    sixes: int
    strike_rate: float
    is_out: bool
    dismissal_type: str | None = None
    on_strike: bool
    is_batting: bool


class BowlerCardRow(BaseModel):
    player_id: str
    name: str
    legal_balls: int
    overs: str
    maidens: int
    runs_conceded: int
    wickets: int
    economy: float
    wides: int
    noballs: int


class MatchPulseOut(BaseModel):
    is_official_stat: bool = False
    disclaimer: str
    innings: int
    current_momentum: float
    momentum_label: str
    win_prob_batting: float
    win_prob_bowling: float
    series: list[dict[str, Any]] = Field(default_factory=list)
    turning_points: list[dict[str, Any]] = Field(default_factory=list)
    over_summary: list[dict[str, Any]] = Field(default_factory=list)
