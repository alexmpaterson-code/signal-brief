from __future__ import annotations

from datetime import UTC, datetime, timedelta

from briefing_agent.models import Article
from briefing_agent.sources import (
    _parse_feed,
    canonical_url,
    deduplicate_articles,
)


def test_parse_feed_enforces_24_hour_window() -> None:
    now = datetime(2026, 7, 29, 6, 0, tzinfo=UTC)
    xml = b"""<?xml version="1.0"?>
    <rss version="2.0"><channel><title>Test</title>
      <item>
        <title>Fresh identity security story</title>
        <link>https://example.com/fresh?utm_source=rss</link>
        <pubDate>Wed, 29 Jul 2026 01:00:00 GMT</pubDate>
        <description><![CDATA[<p>A material IAM development.</p>]]></description>
      </item>
      <item>
        <title>Old story</title>
        <link>https://example.com/old</link>
        <pubDate>Mon, 27 Jul 2026 01:00:00 GMT</pubDate>
      </item>
      <item>
        <title>Undated story</title>
        <link>https://example.com/undated</link>
      </item>
    </channel></rss>"""
    articles = _parse_feed(
        xml,
        {
            "name": "Test feed",
            "category": "Identity & Access",
            "priority": 1,
        },
        now=now,
        lookback_hours=24,
    )
    assert len(articles) == 1
    assert articles[0].title == "Fresh identity security story"
    assert articles[0].summary == "A material IAM development."
    assert articles[0].url == "https://example.com/fresh"


def test_canonical_url_removes_tracking_but_preserves_content_query() -> None:
    url = (
        "HTTPS://Example.com/story/?id=7&utm_medium=email"
        "&utm_source=rss#fragment"
    )
    assert canonical_url(url) == "https://example.com/story?id=7"


def test_deduplicate_keeps_higher_priority_version() -> None:
    now = datetime.now(UTC)
    lower = Article(
        id="lower",
        title="Company reports major identity breach - Daily News",
        url="https://low.example/story",
        source="Daily News",
        published_at=now,
        priority_hint=0.2,
    )
    higher = Article(
        id="higher",
        title="Company reports major identity breach | Trusted Wire",
        url="https://trusted.example/story",
        source="Trusted Wire",
        published_at=now - timedelta(minutes=5),
        priority_hint=2.0,
    )
    result = deduplicate_articles([lower, higher])
    assert [article.id for article in result] == ["higher"]


def test_deduplicate_clusters_headline_containment() -> None:
    now = datetime.now(UTC)
    first = Article(
        id="one",
        title="Saviynt launches Zuma as AI identity security platform",
        url="https://one.example/story",
        source="One",
        published_at=now,
        priority_hint=2,
    )
    second = Article(
        id="two",
        title=(
            "Saviynt launches Zuma AI identity security platform as ARR tops "
            "$300 million"
        ),
        url="https://two.example/story",
        source="Two",
        published_at=now,
        priority_hint=1,
    )
    assert [item.id for item in deduplicate_articles([first, second])] == ["one"]
