import asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import dispose_engine, get_session_factory
from app.core.security import hash_password
from app.models.match import Innings, Match, MatchStatus, Player, PlayerRole
from app.models.user import User, UserRole

DEMO_TEAM_A = {
    "name": "Mumbai Strikers",
    "short": "MSK",
    "players": [
        ("Aarav Sharma", PlayerRole.BATTER, None),
        ("Rohan Kulkarni", PlayerRole.WK, None),
        ("Vikramaditya Nair", PlayerRole.BATTER, None),
        ("Karan Verma", PlayerRole.ALLROUNDER, "Right-arm medium"),
        ("Devansh Joshi", PlayerRole.BATTER, None),
        ("Siddharth Iyer", PlayerRole.ALLROUNDER, "Off-break"),
        ("Harsh Patel", PlayerRole.ALLROUNDER, "Left-arm orthodox"),
        ("Pranav Deshmukh", PlayerRole.BOWLER, "Right-arm fast"),
        ("Arjun Rao", PlayerRole.BOWLER, "Leg-break"),
        ("Kabir Malhotra", PlayerRole.BOWLER, "Right-arm fast-medium"),
        ("Nikhil Sawant", PlayerRole.BOWLER, "Left-arm fast"),
    ],
}

DEMO_TEAM_B = {
    "name": "Bengaluru Blaze",
    "short": "BLZ",
    "players": [
        ("Reyansh Reddy", PlayerRole.BATTER, None),
        ("Tanmay Gupta", PlayerRole.BATTER, None),
        ("Aditya Menon", PlayerRole.WK, None),
        ("Shreyas Gowda", PlayerRole.ALLROUNDER, "Right-arm medium"),
        ("Ishaan Choudhary", PlayerRole.BATTER, None),
        ("Varun Hegde", PlayerRole.ALLROUNDER, "Off-break"),
        ("Raghav Shetty", PlayerRole.ALLROUNDER, "Leg-break"),
        ("Yashwanth Kumar", PlayerRole.BOWLER, "Right-arm fast"),
        ("Anirudh Bhat", PlayerRole.BOWLER, "Left-arm medium"),
        ("Mayank Thakur", PlayerRole.BOWLER, "Right-arm fast-medium"),
        ("Samarth Rao", PlayerRole.BOWLER, "Left-arm wrist spin"),
    ],
}


async def seed_demo_match(session: AsyncSession, match_id: str | None = None) -> Match:
    settings = get_settings()
    target_id = match_id or settings.demo_match_id

    existing = await session.get(Match, target_id)
    if existing is not None:
        return existing

    match = Match(
        id=target_id,
        title=f"{DEMO_TEAM_A['name']} vs {DEMO_TEAM_B['name']} (Live Demo)",
        team_a_name=DEMO_TEAM_A["name"],
        team_a_short=DEMO_TEAM_A["short"],
        team_b_name=DEMO_TEAM_B["name"],
        team_b_short=DEMO_TEAM_B["short"],
        venue="Wankhede MatchPulse Arena, Mumbai",
        overs_limit=20,
        status=MatchStatus.LIVE,
        toss_winner=DEMO_TEAM_A["name"],
        toss_decision="bat",
        current_innings=1,
        is_demo=(target_id == settings.demo_match_id),
        latest_seq=0,
    )
    session.add(match)
    await session.flush()

    for team in (DEMO_TEAM_A, DEMO_TEAM_B):
        for order, (name, role, bowling_style) in enumerate(team["players"], start=1):
            session.add(
                Player(
                    match_id=match.id,
                    team_name=team["name"],
                    name=name,
                    role=role,
                    batting_order=order,
                    bowling_style=bowling_style,
                )
            )

    session.add(
        Innings(
            match_id=match.id,
            innings_number=1,
            batting_team=DEMO_TEAM_A["name"],
            bowling_team=DEMO_TEAM_B["name"],
        )
    )

    await session.commit()
    await session.refresh(match)
    return match


async def seed_admin_user(session: AsyncSession) -> User | None:
    settings = get_settings()
    if not settings.admin_email or not settings.admin_password:
        return None

    normalized_email = settings.admin_email.strip().lower()
    result = await session.execute(select(User).where(User.email == normalized_email))
    existing = result.scalar_one_or_none()
    if existing is not None:
        return existing

    admin = User(
        email=normalized_email,
        name=settings.admin_name.strip() or "Match Admin",
        password_hash=hash_password(settings.admin_password),
        role=UserRole.ADMIN,
    )
    session.add(admin)
    await session.commit()
    await session.refresh(admin)
    return admin


async def run_seed() -> None:
    session_factory = get_session_factory()
    async with session_factory() as session:
        match = await seed_demo_match(session)
        admin = await seed_admin_user(session)
        print(f"Seeded demo match: id={match.id}, status={match.status.value}")
        if admin is not None:
            print(f"Seeded admin user: email={admin.email}, role={admin.role.value}")
        else:
            print("Admin seed skipped (ADMIN_EMAIL / ADMIN_PASSWORD not set).")
    await dispose_engine()


if __name__ == "__main__":
    asyncio.run(run_seed())
