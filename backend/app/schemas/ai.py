from typing import Any

from pydantic import BaseModel, Field


class AskMatchRequest(BaseModel):
    question: str = Field(min_length=2, max_length=400)


class AskMatchResponse(BaseModel):
    answer: str
    grounded_facts: dict[str, Any]
    provider: str
    used_fallback: bool
