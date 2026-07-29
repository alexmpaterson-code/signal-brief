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

BREACH_TERMS = (
    "breach",
    "data breach",
    "security breach",
    "cyberattack",
    "cyber attack",
    "ransomware",
    "records exposed",
    "records stolen",
    "customer data stolen",
    "stolen data",
)

# A routine victim announcement is not enough for the executive briefing.
# These signals indicate that an incident may have consequences beyond one
# organisation. Decisive signals qualify on their own; otherwise two material
# scale signals are required.
DECISIVE_BREACH_SIGNALS = (
    "critical infrastructure",
    "nation-state",
    "nation state",
    "supply chain",
    "systemic",
    "widespread disruption",
)

MATERIAL_BREACH_SIGNALS = (
    "millions",
    "billion",
    "global",
    "emergency",
    "government",
    "major outage",
    "shutdown",
    "identity provider",
    "cloud provider",
    "telecommunications",
    "healthcare system",
)


def _contains(text: str, term: str) -> bool:
    if " " in term or "-" in term:
        return term in text
    return re.search(rf"\b{re.escape(term)}", text) is not None


def _matches(values: list[str], text: str) -> list[str]:
    matches = [value for value in values if value.casefold() in text]
    return [
        value
        for value in matches
        if not any(
            value.casefold() != other.casefold()
            and value.casefold() in other.casefold()
            for other in matches
        )
    ]


def _classify_breach(text: str) -> str:
    if not any(term in text for term in BREACH_TERMS):
        return ""
    if any(term in text for term in DECISIVE_BREACH_SIGNALS):
        return "industry-critical"
    material_hits = sum(term in text for term in MATERIAL_BREACH_SIGNALS)
    return "industry-critical" if material_hits >= 2 else "routine-or-limited"


def score_articles(
    articles: list[Article],
    *,
    watchlist: list[str],
    thought_leaders: list[str] | None = None,
    trusted_domains: list[str],
    now: datetime | None = None,
) -> list[Article]:
    now = (now or datetime.now(UTC)).astimezone(UTC)
    thought_leaders = thought_leaders or []
    trusted = {domain.casefold().removeprefix("www.") for domain in trusted_domains}

    for article in articles:
        text = f"{article.title} {article.summary}".casefold()
        attribution = f"{article.source} {article.feed_name}".casefold()
        searchable = f"{text} {attribution}"
        score = article.priority_hint
        topic_hits: set[str] = set()
        for topic, (weight, terms) in TOPIC_TERMS.items():
            hits = sum(1 for term in terms if _contains(text, term))
            if hits:
                topic_hits.add(topic)
                score += weight + min(hits - 1, 2) * 0.35

        matches = _matches(watchlist, searchable)
        article.matched_watchlist = matches
        if matches:
            score += 5.0 + min(len(matches) - 1, 2) * 0.5

        leader_matches = _matches(thought_leaders, searchable)
        article.matched_thought_leaders = leader_matches
        if leader_matches:
            # Substantive identity analysis from a named leader should normally
            # reach the editorial desk ahead of routine incident reporting.
            score += 6.0 + min(len(leader_matches) - 1, 2) * 0.5
            if "identity" in topic_hits:
                score += 1.5
            if _matches(thought_leaders, attribution):
                score += 1.5

        article.breach_classification = _classify_breach(text)
        if article.breach_classification == "routine-or-limited":
            score -= 4.5
        elif article.breach_classification == "industry-critical":
            score += 2.0

        impact_hits = sum(1 for term in IMPACT_TERMS if term in text)
        score += min(impact_hits, 3) * 0.65

        host = (urlsplit(article.url).hostname or "").casefold().removeprefix("www.")
        if host in trusted:
            score += 1.1

        age_hours = max(0.0, (now - article.published_at).total_seconds() / 3600)
        score += max(0.0, 1.6 * math.exp(-age_hours / 18))

        if not topic_hits and not matches and not leader_matches:
            score -= 2.0
        if any(term in text for term in LOW_SIGNAL_TERMS):
            score -= 2.2

        article.score = round(score, 3)

    return sorted(
        articles,
        key=lambda item: (item.score, item.published_at),
        reverse=True,
    )
