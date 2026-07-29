from __future__ import annotations

from datetime import UTC, datetime, timedelta

from briefing_agent.models import Article
from briefing_agent.ranking import score_articles


def _article(
    article_id: str, title: str, *, age: int = 2, url: str = "https://x.test/a"
) -> Article:
    return Article(
        id=article_id,
        title=title,
        url=url,
        source="Source",
        published_at=datetime.now(UTC) - timedelta(hours=age),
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
        trusted_domains=["saviynt.com"],
    )
    assert ranked[0].id == "leader"
    assert ranked[0].matched_watchlist == ["Jim Routh"]
    assert ranked[0].score > promo.score + 5


def test_recent_major_breach_gets_impact_weight() -> None:
    breach = _article(
        "breach",
        "Government confirms widespread ransomware data breach",
    )
    generic = _article("generic", "Technology company announces office expansion")
    ranked = score_articles(
        [generic, breach],
        watchlist=[],
        trusted_domains=[],
    )
    assert ranked[0].id == "breach"
