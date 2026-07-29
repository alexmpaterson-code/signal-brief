from __future__ import annotations

from datetime import UTC, datetime

from briefing_agent.config import DEFAULT_TEMPLATE_PATH
from briefing_agent.email_delivery import send_resend
from briefing_agent.render import render_briefing
from briefing_agent.sample import sample_content


class _Response:
    status_code = 200

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict[str, str]:
        return {"id": "email-123"}


def test_resend_uses_daily_idempotency_key(monkeypatch) -> None:
    now = datetime(2026, 7, 29, 6, 0, tzinfo=UTC)
    briefing, articles = sample_content(now)
    rendered = render_briefing(
        briefing,
        articles,
        template_path=DEFAULT_TEMPLATE_PATH,
        generated_at=now,
    )
    captured: dict[str, object] = {}

    def fake_post(*args, **kwargs):
        captured.update(kwargs)
        return _Response()

    monkeypatch.setenv("RESEND_API_KEY", "test-key")
    monkeypatch.setattr("briefing_agent.email_delivery.requests.post", fake_post)
    result = send_resend(
        rendered,
        sender="Brief <brief@example.com>",
        recipients=("reader@example.com",),
    )
    assert result.message_id == "email-123"
    headers = captured["headers"]
    assert isinstance(headers, dict)
    assert str(headers["Idempotency-Key"]).endswith("/2026-07-29")
