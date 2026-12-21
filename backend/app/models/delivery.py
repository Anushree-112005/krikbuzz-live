import enum
from datetime import datetime
from typing import Any
from uuid import uuid4

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class ExtraType(str, enum.Enum):
    NONE = "none"
    WIDE = "wide"
    NOBALL = "noball"
    BYE = "bye"
    LEGBYE = "legbye"


class Delivery(Base):
    __tablename__ = "deliveries"
    __table_args__ = (
        UniqueConstraint("match_id", "seq", name="uq_delivery_match_seq"),
        Index("ix_deliveries_match_seq", "match_id", "seq"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    match_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("matches.id", ondelete="CASCADE"), nullable=False
    )
    innings_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("innings.id", ondelete="CASCADE"), index=True, nullable=False
    )
    seq: Mapped[int] = mapped_column(BigInteger, nullable=False)
    innings_number: Mapped[int] = mapped_column(Integer, nullable=False)
    over_number: Mapped[int] = mapped_column(Integer, nullable=False)
    ball_in_over: Mapped[int] = mapped_column(Integer, nullable=False)
    batter_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("players.id", ondelete="RESTRICT"), nullable=False
    )
    non_striker_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("players.id", ondelete="RESTRICT"), nullable=False
    )
    bowler_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("players.id", ondelete="RESTRICT"), nullable=False
    )
    runs_off_bat: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    extra_type: Mapped[ExtraType] = mapped_column(
        Enum(ExtraType, name="extra_type", values_callable=lambda obj: [e.value for e in obj]),
        default=ExtraType.NONE,
        nullable=False,
    )
    extra_runs: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_runs: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_legal: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_wicket: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    dismissal_type: Mapped[str | None] = mapped_column(String(40), nullable=True)
    dismissed_player_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("players.id", ondelete="RESTRICT"), nullable=True
    )
    commentary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    commentary_source: Mapped[str] = mapped_column(String(20), default="fallback", nullable=False)
    momentum_delta: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    momentum_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    win_prob_batting: Mapped[float] = mapped_column(Float, default=50.0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    match: Mapped["Match"] = relationship(back_populates="deliveries")
    innings: Mapped["Innings"] = relationship(back_populates="deliveries")


class MatchEvent(Base):
    __tablename__ = "match_events"
    __table_args__ = (
        UniqueConstraint("match_id", "seq", name="uq_event_match_seq"),
        Index("ix_match_events_match_seq", "match_id", "seq"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    match_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("matches.id", ondelete="CASCADE"), nullable=False
    )
    seq: Mapped[int] = mapped_column(BigInteger, nullable=False)
    event_type: Mapped[str] = mapped_column(String(40), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    match: Mapped["Match"] = relationship(back_populates="events")
