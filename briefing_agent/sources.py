from __future__ import annotations

import hashlib
import logging
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime, timedelta
from difflib import SequenceMatcher
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from time import struct_time
from typing import Any
from urllib.parse import parse_qsl, quote_plus, urlencode, urlsplit, urlunsplit

import feedparser
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .models import Article


LOGGER = logging.getLogger(__name__)
GOOGLE_NEWS_BASE = "https://news.google.com/rss/search"
TRACKING_PARAMS = {
    "fbclid",
    "gclid",
    "mc_cid",
    "mc_eid",
    "ref",
    "source",
}


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self.parts.append(data)


def strip_html(value: str) -> str:
    parser = _TextExtractor()
    try:
        parser.feed(value or "")
    except Exception:
        return re.sub(r"<[^>]+>", " ", value or "")
    return re.sub(r"\s+", " ", " ".join(parser.parts)).strip()


def _session() -> requests.Session:
    session = requests.Session()
    retries = Retry(
        total=2,
        backoff_factor=0.35,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=frozenset({"GET"}),
    )
    session.mount("https://", HTTPAdapter(max_retries=retries))
    session.headers.update(
        {
            "User-Agent": (
                "TheSignalBrief/1.0 "
                "(daily executive briefing; contact repository owner)"
            )
        }
    )
    return session


def canonical_url(url: str) -> str:
    parts = urlsplit(url.strip())
    query = [
        (key, value)
        for key, value in parse_qsl(parts.query, keep_blank_values=True)
        if not key.lower().startswith("utm_") and key.lower() not in TRACKING_PARAMS
    ]
    return urlunsplit(
        (
            parts.scheme.lower(),
            parts.netloc.lower(),
            parts.path.rstrip("/") or "/",
            urlencode(query),
            "",
        )
    )


def article_id(url: str) -> str:
    return hashlib.sha256(canonical_url(url).encode("utf-8")).hexdigest()[:16]


def _entry_datetime(entry: Any) -> datetime | None:
    for attr in ("published_parsed", "updated_parsed", "created_parsed"):
        value: struct_time | None = entry.get(attr)
        if value:
            return datetime(*value[:6], tzinfo=UTC)
    for attr in ("published", "updated", "created"):
        value = entry.get(attr)
        if value:
            try:
                parsed = parsedate_to_datetime(value)
                return (
                    parsed.replace(tzinfo=UTC)
                    if parsed.tzinfo is None
                    else parsed.astimezone(UTC)
                )
            except (TypeError, ValueError, OverflowError):
                continue
    return None


def _entry_source(entry: Any, fallback: str) -> str:
    source = entry.get("source") or {}
    if isinstance(source, dict) and source.get("title"):
        return strip_html(source["title"])
    author = strip_html(entry.get("author", ""))
    return author or fallback


def _parse_feed(
    body: bytes,
    feed: dict[str, Any],
    *,
    now: datetime,
    lookback_hours: int,
) -> list[Article]:
    parsed = feedparser.parse(body)
    if parsed.bozo and not parsed.entries:
        raise ValueError(f"Invalid feed: {parsed.get('bozo_exception')}")

    cutoff = now - timedelta(hours=lookback_hours)
    articles: list[Article] = []
    for entry in parsed.entries:
        published = _entry_datetime(entry)
        if not published or published < cutoff or published > now + timedelta(minutes=15):
            continue
        url = (entry.get("link") or "").strip()
        title = strip_html(entry.get("title", ""))
        if not url or not title:
            continue
        summary = strip_html(
            entry.get("summary") or entry.get("description") or ""
        )
        articles.append(
            Article(
                id=article_id(url),
                title=title,
                url=canonical_url(url),
                source=_entry_source(entry, str(feed["name"])),
                published_at=published,
                summary=summary[:2_000],
                feed_name=str(feed["name"]),
                category_hint=str(feed.get("category", "")),
                priority_hint=float(feed.get("priority", 0)),
            )
        )
    return articles


def _google_feed(query: dict[str, Any]) -> dict[str, Any]:
    search = f"({query['query']}) when:1d"
    url = (
        f"{GOOGLE_NEWS_BASE}?q={quote_plus(search)}"
        "&hl=en-GB&gl=GB&ceid=GB:en"
    )
    return {**query, "url": url}


def _fetch_one(
    feed: dict[str, Any],
    *,
    now: datetime,
    lookback_hours: int,
) -> list[Article]:
    response = _session().get(str(feed["url"]), timeout=(5, 18))
    response.raise_for_status()
    return _parse_feed(
        response.content, feed, now=now, lookback_hours=lookback_hours
    )


def collect_articles(
    source_config: dict[str, Any],
    *,
    now: datetime | None = None,
    lookback_hours: int = 24,
) -> list[Article]:
    now = (now or datetime.now(UTC)).astimezone(UTC)
    feeds = list(source_config.get("feeds", []))
    feeds.extend(
        _google_feed(query)
        for query in source_config.get("google_news_queries", [])
    )
    collected: list[Article] = []
    with ThreadPoolExecutor(max_workers=min(10, max(1, len(feeds)))) as executor:
        futures = {
            executor.submit(
                _fetch_one,
                feed,
                now=now,
                lookback_hours=lookback_hours,
            ): feed
            for feed in feeds
        }
        for future in as_completed(futures):
            feed = futures[future]
            try:
                items = future.result()
                LOGGER.info("Collected %d items from %s", len(items), feed["name"])
                collected.extend(items)
            except Exception as exc:
                LOGGER.warning("Source unavailable (%s): %s", feed["name"], exc)

    deduped = deduplicate_articles(collected)
    LOGGER.info(
        "Collected %d fresh articles; %d remain after deduplication",
        len(collected),
        len(deduped),
    )
    return deduped


def _normal_title(title: str) -> str:
    value = title.casefold()
    value = re.sub(r"\s+[-|]\s+[^-|]{2,50}$", "", value)
    value = re.sub(r"[^a-z0-9\s]", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def _same_story(left: str, right: str) -> bool:
    if left == right:
        return True
    if not left or not right:
        return False
    ratio = SequenceMatcher(None, left, right).ratio()
    left_words, right_words = set(left.split()), set(right.split())
    union = left_words | right_words
    smaller = min(len(left_words), len(right_words))
    jaccard = len(left_words & right_words) / len(union) if union else 0
    containment = (
        len(left_words & right_words) / smaller if smaller else 0
    )
    return (
        ratio >= 0.86
        or jaccard >= 0.78
        or (len(left_words & right_words) >= 5 and containment >= 0.68)
    )


def deduplicate_articles(articles: list[Article]) -> list[Article]:
    ordered = sorted(
        articles,
        key=lambda item: (item.priority_hint, item.published_at),
        reverse=True,
    )
    kept: list[Article] = []
    normalized: list[str] = []
    seen_urls: set[str] = set()
    for article in ordered:
        url = canonical_url(article.url)
        title = _normal_title(article.title)
        if url in seen_urls or any(_same_story(title, other) for other in normalized):
            continue
        seen_urls.add(url)
        normalized.append(title)
        kept.append(article)
    return kept
