"""Ask the Match AI route: POST /api/matches/{match_id}/ask."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_optional_user
from app.core.database import get_db
from app.core.rate_limit import SlidingWindowRateLimiter
from app.models.user import User
from app.schemas.ai import AskMatchRequest, AskMatchResponse
from app.services.ask_match_service import ask_the_match

router = APIRouter(prefix="/api/matches", tags=["ai"])

# Protect AI endpoints from abuse (10 questions per 60 seconds per user or client host).
ask_rate_limiter = SlidingWindowRateLimiter(max_requests=10, window_seconds=60.0)


@router.post("/{match_id}/ask", response_model=AskMatchResponse)
async def ask_match_endpoint(
    match_id: str,
    payload: AskMatchRequest,
    request: Request,
    current_user: User | None = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
) -> AskMatchResponse:
    cleaned = payload.question.strip()
    if len(cleaned) < 2:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Question must contain at least 2 characters.",
        )

    rate_key = (
        f"user:{current_user.id}"
        if current_user is not None
        else f"ip:{request.client.host if request.client else 'unknown'}"
    )
    allowed, retry_after, _remaining = await ask_rate_limiter.check_and_record(rate_key)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many Ask the Match requests. Try again in {retry_after}s.",
            headers={"Retry-After": str(retry_after)},
        )

    try:
        result = await ask_the_match(
            db,
            match_id=match_id,
            question=cleaned,
            user_id=current_user.id if current_user is not None else None,
        )
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from None

    return AskMatchResponse(**result)
