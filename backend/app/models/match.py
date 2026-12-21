import enum
from datetime import datetime
from uuid import uuid4

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class MatchStatus(str, enum.Enum):
    SCHEDULED = "scheduled"
    LIVE = "live"
    INNINGS_BREAK = "innings_break"
    COMPLETED = "completed"


class PlayerRole(str, enum.Enum):
    BATTER = "batter"
    BOWLER = "bowler"
    ALLROUNDER = "allrounder"
    WK = "wk"


class Match(Base):
    __tablename__ = "matches"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    team_a_name: Mapped[str] = mapped_column(String(120), nullable=False)
    team_a_short: Mapped[str] = mapped_column(String(10), nullable=False)
    team_b_name: Mapped[str] = mapped_column(String(120), nullable=False)
    team_b_short: Mapped[str] = mapped_column(String(10), nullable=False)
    venue: Mapped[str] = mapped_column(String(200), nullable=False)
    overs_limit: Mapped[int] = mapped_column(Integer, default=20, nullable=False)
    status: Mapped[MatchStatus] = mapped_column(
        Enum(MatchStatus, name="match_status", values_callable=lambda obj: [e.value for e in obj]),
        default=MatchStatus.SCHEDULED,
        nullable=False,
    )
    toss_winner: Mapped[str | None] = mapped_column(String(120), nullable=True)
    toss_decision: Mapped[str | None] = mapped_column(String(20), nullable=True)
    current_innings: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    target: Mapped[int | None] = mapped_column(Integer, nullable=True)
    result_text: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    latest_seq: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    players: Mapped[list["Player"]] = relationship(
        back_populates="match", cascade="all, delete-orphan"
    )
    innings: Mapped[list["Innings"]] = relationship(
        back_populates="match", cascade="all, delete-orphan"
    )
    deliveries: Mapped[list["Delivery"]] = relationship(
        back_populates="match", cascade="all, delete-orphan"
    )
    events: Mapped[list["MatchEvent"]] = relationship(
        back_populates="match", cascade="all, delete-orphan"
    )


class Player(Base):
    __tablename__ = "players"
    __table_args__ = (
        UniqueConstraint("match_id", "team_name", "batting_order", name="uq_player_order"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    match_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("matches.id", ondelete="CASCADE"), index=True, nullable=False
    )
    team_name: Mapped[str] = mapped_column(String(120), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    role: Mapped[PlayerRole] = mapped_column(
        Enum(PlayerRole, name="player_role", values_callable=lambda obj: [e.value for e in obj]),
        default=PlayerRole.BATTER,
        nullable=False,
    )
    batting_order: Mapped[int] = mapped_column(Integer, nullable=False)
    bowling_style: Mapped[str | None] = mapped_column(String(60), nullable=True)

    match: Mapped["Match"] = relationship(back_populates="players")


class Innings(Base):
    __tablename__ = "innings"
    __table_args__ = (
        UniqueConstraint("match_id", "innings_number", name="uq_match_innings_number"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    match_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("matches.id", ondelete="CASCADE"), index=True, nullable=False
    )
    innings_number: Mapped[int] = mapped_column(Integer, nullable=False)
    batting_team: Mapped[str] = mapped_column(String(120), nullable=False)
    bowling_team: Mapped[str] = mapped_column(String(120), nullable=False)
    runs: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    wickets: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    legal_balls: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    extras_wides: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    extras_noballs: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    extras_byes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    extras_legbyes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    match: Mapped["Match"] = relationship(back_populates="innings")
    deliveries: Mapped[list["Delivery"]] = relationship(
        back_populates="innings", cascade="all, delete-orphan"
    )
