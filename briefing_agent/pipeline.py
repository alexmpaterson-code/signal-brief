from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from pathlib import Path

from .config import Settings, load_source_config
from .editorial import create_briefing
from .email_delivery import DeliveryResult, deliver
from .enrichment import enrich_articles
from .models import RenderedBriefing
from .ranking import score_articles
from .render import render_briefing
from .sources import collect_articles


LOGGER = logging.getLogger(__name__)


def _write_artifacts(rendered: RenderedBriefing, output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "briefing.html").write_text(rendered.html, encoding="utf-8")
    (output_dir / "briefing.txt").write_text(rendered.text, encoding="utf-8")
    payload = {
        "subject": rendered.subject,
        "generated_at": rendered.generated_at.isoformat(),
        "briefing": rendered.briefing.model_dump(mode="json"),
        "sources": {
            article_id: article.to_dict()
            for article_id, article in rendered.articles_by_id.items()
            if article_id
            in {story.article_id for story in rendered.briefing.stories}
        },
    }
    (output_dir / "briefing.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def run(
    settings: Settings,
    *,
    send_email: bool = True,
    now: datetime | None = None,
) -> tuple[RenderedBriefing, DeliveryResult | None]:
    now = (now or datetime.now(UTC)).astimezone(UTC)
    source_config = load_source_config(settings.sources_path)
    articles = collect_articles(
        source_config,
        now=now,
        lookback_hours=settings.lookback_hours,
    )
    ranked = score_articles(
        articles,
        watchlist=list(source_config.get("watchlist", [])),
        thought_leaders=list(
            source_config.get("identity_thought_leaders", [])
        ),
        trusted_domains=list(source_config.get("trusted_domains", [])),
        now=now,
    )
    pool = ranked[: settings.editorial_pool_size]
    if len(pool) < settings.min_items:
        raise RuntimeError(
            f"Only {len(pool)} eligible stories reached the editorial desk; "
            "the briefing was withheld."
        )
    enrich_articles(pool)
    briefing = create_briefing(
        pool,
        model=settings.openai_model,
        reasoning_effort=settings.reasoning_effort,
        min_items=settings.min_items,
        max_items=settings.max_items,
    )
    rendered = render_briefing(
        briefing,
        pool,
        template_path=settings.template_path,
        generated_at=now,
    )
    _write_artifacts(rendered, settings.output_dir)
    LOGGER.info("Briefing rendered with %d stories", len(briefing.stories))

    result = None
    if send_email:
        result = deliver(
            rendered,
            provider=settings.email_provider,
            sender=settings.email_from,
            recipients=settings.email_to,
        )
        if result.duplicate_prevented:
            LOGGER.info("Duplicate daily send prevented by %s", result.provider)
        else:
            LOGGER.info(
                "Briefing delivered by %s as %s",
                result.provider,
                result.message_id,
            )
    return rendered, result


def write_sample(
    settings: Settings,
    *,
    output_path: Path,
    now: datetime | None = None,
) -> RenderedBriefing:
    from .sample import sample_content

    briefing, articles = sample_content(now)
    rendered = render_briefing(
        briefing,
        articles,
        template_path=settings.template_path,
        generated_at=now,
        preview=True,
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(rendered.html, encoding="utf-8")
    return rendered
