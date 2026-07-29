from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from .models import Article, Briefing, RenderedBriefing


def _portable_date(generated_at: datetime) -> str:
    # Windows does not support the %-d directive.
    day = generated_at.astimezone(UTC)
    return f"{day.day} {day.strftime('%B %Y')}"


def render_briefing(
    briefing: Briefing,
    articles: list[Article],
    *,
    template_path: Path,
    generated_at: datetime | None = None,
    preview: bool = False,
) -> RenderedBriefing:
    generated_at = (generated_at or datetime.now(UTC)).astimezone(UTC)
    articles_by_id = {article.id: article for article in articles}
    missing = [
        story.article_id
        for story in briefing.stories
        if story.article_id not in articles_by_id
    ]
    if missing:
        raise ValueError(f"Cannot render missing source articles: {missing}")

    environment = Environment(
        loader=FileSystemLoader(str(template_path.parent)),
        autoescape=select_autoescape(("html", "xml")),
        trim_blocks=True,
        lstrip_blocks=True,
    )
    template = environment.get_template(template_path.name)
    story_rows = [
        {"story": story, "article": articles_by_id[story.article_id]}
        for story in briefing.stories
    ]
    date_label = _portable_date(generated_at)
    html = template.render(
        briefing=briefing,
        story_rows=story_rows,
        generated_at=generated_at,
        date_label=date_label,
        preview=preview,
    )
    subject_prefix = "[PREVIEW] " if preview else ""
    subject = f"{subject_prefix}The Signal Brief — {date_label}"
    text = render_plain_text(
        briefing,
        articles_by_id,
        generated_at=generated_at,
        preview=preview,
    )
    return RenderedBriefing(
        subject=subject,
        html=html,
        text=text,
        briefing=briefing,
        articles_by_id=articles_by_id,
        generated_at=generated_at,
    )


def render_plain_text(
    briefing: Briefing,
    articles_by_id: dict[str, Article],
    *,
    generated_at: datetime,
    preview: bool = False,
) -> str:
    lines = [
        "THE SIGNAL BRIEF",
        f"{_portable_date(generated_at)} · 06:00 GMT edition",
    ]
    if preview:
        lines.append("DEMONSTRATION EDITION — illustrative content, not live news")
    lines.extend(
        [
            "",
            "EXECUTIVE SUMMARY",
            briefing.executive_summary,
            "",
        ]
    )
    for index, story in enumerate(briefing.stories, start=1):
        article = articles_by_id[story.article_id]
        lines.extend(
            [
                f"{index:02d} · {story.category.value.upper()} · {story.priority.value.upper()}",
                story.headline,
                story.summary,
                f"WHY IT MATTERS: {story.why_it_matters}",
                f"SOURCE: {article.source} — {article.url}",
                "",
            ]
        )
    lines.extend(
        [
            "The Signal Brief selects only the highest-priority developments "
            "published during the preceding 24 hours.",
        ]
    )
    return "\n".join(lines)
