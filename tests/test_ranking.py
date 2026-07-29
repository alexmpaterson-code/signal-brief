from __future__ import annotations

from datetime import UTC, datetime, timedelta

from briefing_agent.models import Article
from briefing_agent.ranking import score_articles


def _article(
    article_id: str,
    title: str,
    *,
    age: int = 2,
    url: str = "https://x.test/a",
    source: str = "Source",
    summary: str = "",
) -> Article:
    return Article(
        id=article_id,
        title=title,
        url=url,
        source=source,
        published_at=datetime.now(UTC) - timedelta(hours=age),
        summary=summary,
    )


def test_watchlist_and_material_identity_story_outranks_low_signal() -> None:
    leader = _article(
        "leader",
        "Jim Routh explains why non-human identity governance is now critical",
        url="https://saviynt.com/story",
    )
    promo = _article("promo", "Join our AI webinar: top 10 trends")
    ranked = score_articles(
        [promo, leader],
        watchlist=["Jim Routh"],
        thought_leaders=["Jim Routh"],
        trusted_domains=["saviynt.com"],
    )
    assert ranked[0].id == "leader"
    assert ranked[0].matched_watchlist == ["Jim Routh"]
    assert ranked[0].matched_thought_leaders == ["Jim Routh"]
    assert ranked[0].score > promo.score + 5


def test_routine_breach_is_deprioritized_below_identity_analysis() -> None:
    breach = _article(
        "breach",
        "Retailer reports ransomware data breach",
    )
    identity = _article(
        "identity",
        "Enterprises rethink non-human identity governance",
    )
    ranked = score_articles(
        [breach, identity],
        watchlist=[],
        trusted_domains=[],
    )
    assert ranked[0].id == "identity"
    assert breach.breach_classification == "routine-or-limited"


def test_industry_critical_breach_gets_impact_weight() -> None:
    breach = _article(
        "breach",
        "Nation-state supply-chain breach disrupts critical infrastructure",
    )
    generic = _article("generic", "Technology company announces office expansion")
    ranked = score_articles(
        [generic, breach],
        watchlist=[],
        trusted_domains=[],
    )
    assert ranked[0].id == "breach"
    assert breach.breach_classification == "industry-critical"


def test_thought_leader_byline_is_a_strong_priority_signal() -> None:
    leader = _article(
        "leader",
        "A new operating model for non-human identity governance",
        source="Jim Routh",
    )
    comparable = _article(
        "comparable",
        "A practical operating model for non-human identity governance",
    )
    ranked = score_articles(
        [comparable, leader],
        watchlist=[],
        thought_leaders=["Jim Routh"],
        trusted_domains=[],
    )
    assert ranked[0].id == "leader"
    assert leader.matched_thought_leaders == ["Jim Routh"]
    assert leader.score > comparable.score + 7


def test_thought_leader_alias_does_not_duplicate_a_canonical_match() -> None:
    leader = _article(
        "leader",
        "Sachin Nayyar on the next identity security control plane",
    )
    score_articles(
        [leader],
        watchlist=[],
        thought_leaders=["Sachin Nayyar", "Sachin Naya"],
        trusted_domains=[],
    )
    assert leader.matched_thought_leaders == ["Sachin Nayyar"]
