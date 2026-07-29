from __future__ import annotations

import ipaddress
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urlsplit

import requests
from bs4 import BeautifulSoup

from .models import Article


LOGGER = logging.getLogger(__name__)


def _safe_public_url(url: str) -> bool:
    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.hostname:
        return False
    try:
        address = ipaddress.ip_address(parts.hostname)
    except ValueError:
        return parts.hostname.casefold() not in {"localhost"}
    return not (
        address.is_private
        or address.is_loopback
        or address.is_link_local
        or address.is_reserved
    )


def _extract_page(url: str) -> str:
    if not _safe_public_url(url):
        return ""
    host = (urlsplit(url).hostname or "").casefold()
    if host.endswith("news.google.com"):
        return ""
    response = requests.get(
        url,
        timeout=(5, 12),
        headers={
            "User-Agent": (
                "TheSignalBrief/1.0 "
                "(daily executive briefing; contact repository owner)"
            )
        },
    )
    response.raise_for_status()
    content_type = response.headers.get("Content-Type", "")
    if "html" not in content_type.casefold():
        return ""
    if len(response.content) > 3_000_000:
        return ""

    soup = BeautifulSoup(response.text, "html.parser")
    description = ""
    meta = soup.find("meta", attrs={"property": "og:description"}) or soup.find(
        "meta", attrs={"name": "description"}
    )
    if meta:
        description = str(meta.get("content", "")).strip()
    paragraphs = [
        paragraph.get_text(" ", strip=True)
        for paragraph in soup.select("article p, main p")
        if len(paragraph.get_text(" ", strip=True)) >= 50
    ]
    combined = "\n".join([description, *paragraphs[:8]]).strip()
    return combined[:6_000]


def enrich_articles(articles: list[Article], *, limit: int = 18) -> list[Article]:
    targets = articles[:limit]
    with ThreadPoolExecutor(max_workers=min(8, max(1, len(targets)))) as executor:
        futures = {
            executor.submit(_extract_page, article.url): article
            for article in targets
        }
        for future in as_completed(futures):
            article = futures[future]
            try:
                article.content = future.result()
            except Exception as exc:
                LOGGER.debug("Could not enrich %s: %s", article.url, exc)
    return articles
