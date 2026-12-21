"""PredictX Arena (predictions + leaderboard) and Stadium Social (fan chat) routes."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_fan
from app.core.database import get_db
from app.core.rate_limit import chat_rate_limiter
from app.models.chat import ChatMessage, ModerationStatus
from app.models.match import Match
from app.models.user import User
from app.schemas.social import (
    ChatHistoryResponse,
    ChatMessageOut,
    ChatMessageRequest,
    PredictionRequest,
)
from app.services.ai_service import ai_service
from app.services.predictions_service import (
    DuplicatePredictionError,
    PredictionLockedError,
    get_leaderboard,
    get_user_predictions,
    serialize_prediction,
    submit_prediction,
)
from app.services.ws_manager import append_lifecycle_event, ws_manager

router = APIRouter(prefix="/api/matches", tags=["predictx-social"])


@router.post("/{match_id}/predictions", status_code=status.HTTP_201_CREATED)
async def create_prediction(
    match_id: str,
    payload: PredictionRequest,
    current_user: User = Depends(require_fan),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    try:
        prediction = await submit_prediction(
            db,
            match_id=match_id,
            user_id=current_user.id,
            innings=payload.innings,
            over=payload.over,
            bucket=payload.bucket,
        )
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from None
    except DuplicatePredictionError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from None
    except (PredictionLockedError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from None

    return serialize_prediction(prediction)


@router.get("/{match_id}/predictions/me")
async def list_my_predictions(
    match_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    match = await db.get(Match, match_id)
    if match is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Match '{match_id}' not found",
        )
    items = await get_user_predictions(db, match_id=match_id, user_id=current_user.id)
    return {"match_id": match_id, "predictions": items}


@router.get("/{match_id}/leaderboard")
async def match_leaderboard(
    match_id: str,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    try:
        return await get_leaderboard(db, match_id)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from None


@router.get("/{match_id}/chat", response_model=ChatHistoryResponse)
async def list_chat_messages(
    match_id: str,
    limit: int = Query(default=50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
) -> ChatHistoryResponse:
    match = await db.get(Match, match_id)
    if match is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Match '{match_id}' not found",
        )

    res = await db.execute(
        select(ChatMessage, User.name)
        .join(User, User.id == ChatMessage.user_id)
        .where(
            ChatMessage.match_id == match_id,
            ChatMessage.status == ModerationStatus.APPROVED,
        )
        .order_by(ChatMessage.created_at.desc())
        .limit(limit)
    )
    rows = list(reversed(res.all()))

    messages = [
        ChatMessageOut(
            id=msg.id,
            match_id=msg.match_id,
            user_id=msg.user_id,
            user_name=user_name,
            text=msg.text,
            moderation_source=msg.moderation_source,
            created_at=msg.created_at,
        )
        for msg, user_name in rows
    ]
    return ChatHistoryResponse(match_id=match_id, messages=messages)


@router.post("/{match_id}/chat", status_code=status.HTTP_201_CREATED)
async def send_chat_message(
    match_id: str,
    payload: ChatMessageRequest,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    match = await db.get(Match, match_id)
    if match is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Match '{match_id}' not found",
        )

    # 1. Sliding-window rate limit: 5 messages per 10 seconds per authenticated user.
    allowed, retry_after, remaining = await chat_rate_limiter.check_and_record(current_user.id)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit exceeded: max 5 messages per 10 seconds. Try again in {retry_after}s.",
            headers={"Retry-After": str(retry_after)},
        )

    # 2. Two-tier moderation: fast rule pre-filter + AI JSON moderation with safe fallback.
    # Rejected messages are NEVER persisted or broadcast.
    moderation = await ai_service.moderate_message(payload.text)
    if not moderation.allowed:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=moderation.reason or "Message blocked by moderation policy.",
        )

    cleaned_text = payload.text.strip()
    now_iso = datetime.now(timezone.utc).isoformat()

    # 3. Always derive sender strictly from JWT (current_user), preventing impersonation.
    msg = ChatMessage(
        match_id=match_id,
        user_id=current_user.id,
        text=cleaned_text,
        status=ModerationStatus.APPROVED,
        moderation_reason=None,
        moderation_source=moderation.source,
    )
    db.add(msg)
    await db.flush()

    event_payload = await append_lifecycle_event(
        db,
        match_id,
        "chat",
        {
            "id": msg.id,
            "match_id": match_id,
            "user_id": current_user.id,
            "user_name": current_user.name,
            "text": cleaned_text,
            "moderation_source": moderation.source,
            "created_at": now_iso,
        },
        commit=True,
    )

    # 4. Broadcast approved message AFTER DB commit using existing WS manager.
    await ws_manager.broadcast(match_id, event_payload)

    response.headers["X-RateLimit-Remaining"] = str(remaining)
    return {
        "id": msg.id,
        "match_id": match_id,
        "user_id": current_user.id,
        "user_name": current_user.name,
        "text": cleaned_text,
        "moderation_source": moderation.source,
        "created_at": now_iso,
        "seq": event_payload["seq"],
    }
