"""Fast deterministic fallback commentary so live scoring never waits on AI."""

from __future__ import annotations

from app.models.delivery import ExtraType


def generate_fallback_commentary(
    *,
    batter_name: str,
    bowler_name: str,
    runs_off_bat: int,
    extra_type: ExtraType,
    extra_runs: int,
    is_wicket: bool,
    dismissal_type: str | None = None,
) -> tuple[str, str]:
    """Return (one_line_commentary, 'fallback')."""
    if is_wicket:
        how = (dismissal_type or "out").replace("_", " ")
        return (
            f"OUT! {batter_name} dismissed ({how}) off {bowler_name} — huge breakthrough.",
            "fallback",
        )
    if extra_type == ExtraType.WIDE:
        return (
            f"Wide from {bowler_name}, {extra_runs} extra run(s) gifted to the batting side.",
            "fallback",
        )
    if extra_type == ExtraType.NOBALL:
        if runs_off_bat > 0:
            return (
                f"No-ball! {batter_name} cashes in for {runs_off_bat} off {bowler_name}.",
                "fallback",
            )
        return (f"No-ball overstepped by {bowler_name}, free hit pressure builds.", "fallback")
    if extra_type == ExtraType.BYE:
        return (f"Beats bat and keeper — {extra_runs} bye(s) taken.", "fallback")
    if extra_type == ExtraType.LEGBYE:
        return (f"Clips the pad off {bowler_name}, {extra_runs} leg-bye(s) run.", "fallback")
    if runs_off_bat == 6:
        return (f"SIX! {batter_name} launches {bowler_name} cleanly over the ropes.", "fallback")
    if runs_off_bat == 4:
        return (f"FOUR! {batter_name} punches {bowler_name} through the gap.", "fallback")
    if runs_off_bat == 0:
        return (f"Dot ball — tight line from {bowler_name} keeps {batter_name} quiet.", "fallback")
    if runs_off_bat == 1:
        return (f"{batter_name} works {bowler_name} for a brisk single.", "fallback")
    if runs_off_bat == 2:
        return (f"Good running — {batter_name} picks up two off {bowler_name}.", "fallback")
    return (f"{batter_name} takes {runs_off_bat} runs off {bowler_name}.", "fallback")
