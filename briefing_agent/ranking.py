from __future__ import annotations

import math
import re
from datetime import UTC, datetime
from urllib.parse import urlsplit

from .models import Article


TOPIC_TERMS: dict[str, tuple[float, tuple[str, ...]]] = {
    "identity": (
        3.2,
        (
            "identity security",
            "identity governance",
            "identity and access",
            "access management",
            "privileged access",
            "non-human identity",
            "machine identity",
            "zero trust",
            "passkey",
            "authentication",
        ),
    ),
    "cyber": (
        2.7,
        (
            "ransomware",
            "cyberattack",
            "data breach",
            "security breach",
            "actively exploited",
            "zero-day",
            "zero day",
            "critical vulnerability",
            "supply chain attack",
            "malware",
        ),
    ),
    "ai": (
        1.7,
        (
            "artificial intelligence",
            "generative ai",
            "frontier model",
            "ai agent",
            "agentic ai",
            "large language model",
            "semiconductor",
            "ai regulation",
        ),
    ),
    "world": (
        1.0,
        (
            "sanctions",
            "tariff",
            "antitrust",
            "export control",
            "regulation",
            "geopolit",
            "central bank",
            "interest rate",
            "trade war",
        ),
    ),
}

IMPACT_TERMS = (
    "critical",
    "emergency",
    "nation-state",
    "government",
    "millions",
    "billion",
    "widespread",
    "global",
    "systemic",
    "confirmed",
    "disrupted",
    "shutdown",
    "stolen",
)

LOW_SIGNAL_TERMS = (
    "webinar",
    "sponsored",
    "how to",
    "top 10",
    "roundup",
    "podcast episode",
    "hiring",
    "award",
    "press release",
    "announces",
    "launches",
)


def _contains(text: str, term: str) -> bool:
    if " " in term or "-" in term:
        return term in text
    return re.search(rf"\b{re.escape(term)}", text) is not None


def score_articles(
    articles: list[Article],
    *,
    watchlist: list[str],
    trusted_domains: list[str],
    now: datetime | None = None,
) -> list[Article]:
    now = (now or datetime.now(UTC)).astimezone(UTC)
    watchlist_folded = [(name, name.casefold()) for name in watchlist]
    trusted = {domain.casefold().removeprefix("www.") for domain in trusted_domains}

    for article in articles:
        text = f"{article.title} {article.summary}".casefold()
        score = article.priority_hint
        topic_hits = 0
        for weight, terms in TOPIC_TERMS.values():
            hits = sum(1 for term in terms if _contains(text, term))
            if hits:
                topic_hits += 1
                score += weight + min(hits - 1, 2) * 0.35

        matches = [
            canonical
            for canonical, folded in watchlist_folded
            if folded in text
        ]
        article.matched_watchlist = matches
        if matches:
            score += 5.0 + min(len(matches) - 1, 2) * 0.5

        impact_hits = sum(1 for term in IMPACT_TERMS if term in text)
        score += min(impact_hits, 3) * 0.65

        host = (urlsplit(article.url).hostname or "").casefold().removeprefix("www.")
        if host in trusted:
            score += 1.1

        age_hours = max(0.0, (now - article.published_at).total_seconds() / 3600)
        score += max(0.0, 1.6 * math.exp(-age_hours / 18))

        if topic_hits == 0 and not matches:
            score -= 2.0
        if any(term in text for term in LOW_SIGNAL_TERMS):
            score -= 2.2

        article.score = round(score, 3)

    return sorted(
        articles,
        key=lambda item: (item.score, item.published_at),
        reverse=True,
    )
