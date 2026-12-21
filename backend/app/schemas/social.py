from datetime import datetime

from pydantic import BaseModel, Field

from app.models.prediction import PredictionBucket


class PredictionRequest(BaseModel):
    innings: int = Field(ge=1, le=2)
    over: int = Field(ge=1)
    bucket: PredictionBucket


class PredictionOut(BaseModel):
    id: str
    match_id: str
    user_id: str
    innings: int
    over: int
    bucket: PredictionBucket
    actual_runs: int | None = None
    is_correct: bool | None = None
    points_awarded: int
    status: str
    created_at: datetime | None = None
    scored_at: datetime | None = None


class ChatMessageRequest(BaseModel):
    """Exact chat contract — user identity is always derived from JWT, never request body."""

    text: str = Field(max_length=1000)


class ChatMessageOut(BaseModel):
    id: str
    match_id: str
    user_id: str
    user_name: str
    text: str
    moderation_source: str
    created_at: datetime | None = None
    seq: int | None = None


class ChatHistoryResponse(BaseModel):
    match_id: str
    messages: list[ChatMessageOut]
