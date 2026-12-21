"""Initial Krikbuzz Live schema

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-21 22:12:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

user_role = postgresql.ENUM("fan", "admin", name="user_role", create_type=False)
match_status = postgresql.ENUM(
    "scheduled", "live", "innings_break", "completed", name="match_status", create_type=False
)
player_role = postgresql.ENUM(
    "batter", "bowler", "allrounder", "wk", name="player_role", create_type=False
)
extra_type = postgresql.ENUM(
    "none", "wide", "noball", "bye", "legbye", name="extra_type", create_type=False
)
prediction_bucket = postgresql.ENUM(
    "0-5", "6-10", "11+", name="prediction_bucket", create_type=False
)
prediction_status = postgresql.ENUM(
    "pending", "scored", "void", name="prediction_status", create_type=False
)
moderation_status = postgresql.ENUM(
    "approved", "blocked", name="moderation_status", create_type=False
)


def upgrade() -> None:
    bind = op.get_bind()
    for enum_type in (
        user_role,
        match_status,
        player_role,
        extra_type,
        prediction_bucket,
        prediction_status,
        moderation_status,
    ):
        enum_type.create(bind, checkfirst=True)

    op.create_table(
        "users",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", user_role, nullable=False, server_default="fan"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "matches",
        sa.Column("id", sa.String(length=64), primary_key=True, nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("team_a_name", sa.String(length=120), nullable=False),
        sa.Column("team_a_short", sa.String(length=10), nullable=False),
        sa.Column("team_b_name", sa.String(length=120), nullable=False),
        sa.Column("team_b_short", sa.String(length=10), nullable=False),
        sa.Column("venue", sa.String(length=200), nullable=False),
        sa.Column("overs_limit", sa.Integer(), nullable=False, server_default="20"),
        sa.Column("status", match_status, nullable=False, server_default="scheduled"),
        sa.Column("toss_winner", sa.String(length=120), nullable=True),
        sa.Column("toss_decision", sa.String(length=20), nullable=True),
        sa.Column("current_innings", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("target", sa.Integer(), nullable=True),
        sa.Column("result_text", sa.String(length=255), nullable=True),
        sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("latest_seq", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )

    op.create_table(
        "players",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column(
            "match_id",
            sa.String(length=64),
            sa.ForeignKey("matches.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("team_name", sa.String(length=120), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("role", player_role, nullable=False, server_default="batter"),
        sa.Column("batting_order", sa.Integer(), nullable=False),
        sa.Column("bowling_style", sa.String(length=60), nullable=True),
        sa.UniqueConstraint("match_id", "team_name", "batting_order", name="uq_player_order"),
    )
    op.create_index("ix_players_match_id", "players", ["match_id"], unique=False)

    op.create_table(
        "innings",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column(
            "match_id",
            sa.String(length=64),
            sa.ForeignKey("matches.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("innings_number", sa.Integer(), nullable=False),
        sa.Column("batting_team", sa.String(length=120), nullable=False),
        sa.Column("bowling_team", sa.String(length=120), nullable=False),
        sa.Column("runs", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("wickets", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("legal_balls", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("extras_wides", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("extras_noballs", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("extras_byes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("extras_legbyes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_completed", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.UniqueConstraint("match_id", "innings_number", name="uq_match_innings_number"),
    )
    op.create_index("ix_innings_match_id", "innings", ["match_id"], unique=False)

    op.create_table(
        "deliveries",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column(
            "match_id",
            sa.String(length=64),
            sa.ForeignKey("matches.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "innings_id",
            sa.String(length=36),
            sa.ForeignKey("innings.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("seq", sa.BigInteger(), nullable=False),
        sa.Column("innings_number", sa.Integer(), nullable=False),
        sa.Column("over_number", sa.Integer(), nullable=False),
        sa.Column("ball_in_over", sa.Integer(), nullable=False),
        sa.Column(
            "batter_id",
            sa.String(length=36),
            sa.ForeignKey("players.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "non_striker_id",
            sa.String(length=36),
            sa.ForeignKey("players.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "bowler_id",
            sa.String(length=36),
            sa.ForeignKey("players.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("runs_off_bat", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("extra_type", extra_type, nullable=False, server_default="none"),
        sa.Column("extra_runs", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_runs", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_legal", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("is_wicket", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("dismissal_type", sa.String(length=40), nullable=True),
        sa.Column(
            "dismissed_player_id",
            sa.String(length=36),
            sa.ForeignKey("players.id", ondelete="RESTRICT"),
            nullable=True,
        ),
        sa.Column("commentary", sa.Text(), nullable=False, server_default=""),
        sa.Column("commentary_source", sa.String(length=20), nullable=False, server_default="fallback"),
        sa.Column("momentum_delta", sa.Float(), nullable=False, server_default="0"),
        sa.Column("momentum_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("win_prob_batting", sa.Float(), nullable=False, server_default="50"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.UniqueConstraint("match_id", "seq", name="uq_delivery_match_seq"),
    )
    op.create_index("ix_deliveries_innings_id", "deliveries", ["innings_id"], unique=False)
    op.create_index("ix_deliveries_match_seq", "deliveries", ["match_id", "seq"], unique=False)

    op.create_table(
        "match_events",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column(
            "match_id",
            sa.String(length=64),
            sa.ForeignKey("matches.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("seq", sa.BigInteger(), nullable=False),
        sa.Column("event_type", sa.String(length=40), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.UniqueConstraint("match_id", "seq", name="uq_event_match_seq"),
    )
    op.create_index("ix_match_events_match_seq", "match_events", ["match_id", "seq"], unique=False)

    op.create_table(
        "predictions",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column(
            "match_id",
            sa.String(length=64),
            sa.ForeignKey("matches.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("innings", sa.Integer(), nullable=False),
        sa.Column("over", sa.Integer(), nullable=False),
        sa.Column("bucket", prediction_bucket, nullable=False),
        sa.Column("actual_runs", sa.Integer(), nullable=True),
        sa.Column("is_correct", sa.Boolean(), nullable=True),
        sa.Column("points_awarded", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", prediction_status, nullable=False, server_default="pending"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("scored_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("match_id", "user_id", "innings", "over", name="uq_user_over_prediction"),
    )
    op.create_index("ix_predictions_match_id", "predictions", ["match_id"], unique=False)
    op.create_index("ix_predictions_user_id", "predictions", ["user_id"], unique=False)
    op.create_index(
        "ix_predictions_match_innings_over",
        "predictions",
        ["match_id", "innings", "over"],
        unique=False,
    )

    op.create_table(
        "user_scores",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column(
            "match_id",
            sa.String(length=64),
            sa.ForeignKey("matches.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("total_points", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("correct_predictions", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_predictions", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("current_streak", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.UniqueConstraint("match_id", "user_id", name="uq_match_user_score"),
    )
    op.create_index(
        "ix_user_scores_leaderboard",
        "user_scores",
        ["match_id", "total_points"],
        unique=False,
    )

    op.create_table(
        "chat_messages",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column(
            "match_id",
            sa.String(length=64),
            sa.ForeignKey("matches.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("status", moderation_status, nullable=False, server_default="approved"),
        sa.Column("moderation_reason", sa.String(length=255), nullable=True),
        sa.Column("moderation_source", sa.String(length=20), nullable=False, server_default="rule"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_chat_messages_match_created",
        "chat_messages",
        ["match_id", "created_at"],
        unique=False,
    )

    op.create_table(
        "ai_qa_logs",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column(
            "match_id",
            sa.String(length=64),
            sa.ForeignKey("matches.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("answer", sa.Text(), nullable=False),
        sa.Column("grounded_facts", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("provider", sa.String(length=30), nullable=False, server_default="fallback"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index("ix_ai_qa_logs_match_id", "ai_qa_logs", ["match_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_ai_qa_logs_match_id", table_name="ai_qa_logs")
    op.drop_table("ai_qa_logs")
    op.drop_index("ix_chat_messages_match_created", table_name="chat_messages")
    op.drop_table("chat_messages")
    op.drop_index("ix_user_scores_leaderboard", table_name="user_scores")
    op.drop_table("user_scores")
    op.drop_index("ix_predictions_match_innings_over", table_name="predictions")
    op.drop_index("ix_predictions_user_id", table_name="predictions")
    op.drop_index("ix_predictions_match_id", table_name="predictions")
    op.drop_table("predictions")
    op.drop_index("ix_match_events_match_seq", table_name="match_events")
    op.drop_table("match_events")
    op.drop_index("ix_deliveries_match_seq", table_name="deliveries")
    op.drop_index("ix_deliveries_innings_id", table_name="deliveries")
    op.drop_table("deliveries")
    op.drop_index("ix_innings_match_id", table_name="innings")
    op.drop_table("innings")
    op.drop_index("ix_players_match_id", table_name="players")
    op.drop_table("players")
    op.drop_table("matches")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")

    bind = op.get_bind()
    for enum_type in (
        moderation_status,
        prediction_status,
        prediction_bucket,
        extra_type,
        player_role,
        match_status,
        user_role,
    ):
        enum_type.drop(bind, checkfirst=True)
