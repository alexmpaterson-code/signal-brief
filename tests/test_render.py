from __future__ import annotations

from datetime import UTC, datetime

from briefing_agent.config import DEFAULT_TEMPLATE_PATH
from briefing_agent.render import render_briefing
from briefing_agent.sample import sample_content


def test_rendered_email_has_broadsheet_structure_and_source_links() -> None:
    now = datetime(2026, 7, 29, 6, 0, tzinfo=UTC)
    briefing, articles = sample_content(now)
    rendered = render_briefing(
        briefing,
        articles,
        template_path=DEFAULT_TEMPLATE_PATH,
        generated_at=now,
        preview=True,
    )
    assert rendered.subject == "[PREVIEW] The Signal Brief — 29 July 2026"
    assert "Executive summary" in rendered.html
    assert "DEMONSTRATION EDITION" in rendered.html
    assert rendered.html.count('class="story-number"') == 4
    assert "https://example.com/identity" in rendered.html
    assert "WHY IT MATTERS" in rendered.text
    assert "background:#ffffff" in rendered.html
    assert "font:400 16px/25px Arial,Helvetica,sans-serif" in rendered.html
    assert "Signal over noise" not in rendered.html
    assert "AI-assisted editorial selection" not in rendered.html
    assert "preceding 24 hours" not in rendered.text
