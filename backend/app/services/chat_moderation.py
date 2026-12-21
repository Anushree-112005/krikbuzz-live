"""Fast rule-based chat moderation pre-filter (Phase 5 layers Groq AI on top)."""

from __future__ import annotations

import re
from dataclasses import dataclass

MAX_CHAT_LENGTH = 500

# Normalized abusive / harassment / hate / threat / spam patterns.
_BLOCKED_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "profanity",
        re.compile(
            r"\b(fuck\w*|shit\w*|bitch\w*|asshole\w*|bastard\w*|motherfuck\w*|cunt\w*|dickhead\w*)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "harassment",
        re.compile(
            r"\b(idiot|moron|loser|stupid\s+fan|shut\s+up\s+you\s+idiot|kill\s+yourself|kys|go\s+die)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "hate_slur",
        re.compile(
            r"\b(nigger\w*|faggot\w*|retard\w*|chink\w*|paki\w*)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "scam_spam",
        re.compile(
            r"(free\s+crypto|telegram\.me/|t\.me/|bit\.ly/|tinyurl\.com/|send\s+otp|guaranteed\s+fix\w*)",
            re.IGNORECASE,
        ),
    ),
]

_REPEATED_CHAR_RE = re.compile(r"(.)\1{9,}")


def _normalize_text(text: str) -> str:
    # Basic leetspeak normalization to catch simple obfuscation (e.g., f*ck, sh1t, b!tch).
    table = str.maketrans(
        {
            "0": "o",
            "1": "i",
            "3": "e",
            "4": "a",
            "5": "s",
            "@": "a",
            "$": "s",
            "!": "i",
        }
    )
    collapsed = re.sub(r"[^a-z0-9\s\.\:/]", "", text.lower().translate(table))
    return re.sub(r"\s+", " ", collapsed).strip()


@dataclass(frozen=True)
class ModerationResult:
    allowed: bool
    category: str
    reason: str | None = None
    source: str = "rule"


def moderate_chat_rule_based(text: str) -> ModerationResult:
    cleaned = text.strip()
    if not cleaned:
        return ModerationResult(
            allowed=False,
            category="empty",
            reason="Message cannot be empty.",
        )
    if len(cleaned) > MAX_CHAT_LENGTH:
        return ModerationResult(
            allowed=False,
            category="length",
            reason=f"Message must be {MAX_CHAT_LENGTH} characters or fewer.",
        )

    if _REPEATED_CHAR_RE.search(cleaned):
        return ModerationResult(
            allowed=False,
            category="spam",
            reason="Message blocked as repetitive spam.",
        )

    normalized = _normalize_text(cleaned)
    for category, pattern in _BLOCKED_PATTERNS:
        if pattern.search(cleaned) or pattern.search(normalized):
            return ModerationResult(
                allowed=False,
                category=category,
                reason=f"Message blocked by moderation policy ({category.replace('_', ' ')}).",
            )

    return ModerationResult(allowed=True, category="safe", reason=None, source="rule")
