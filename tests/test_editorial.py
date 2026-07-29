from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from briefing_agent.editorial import create_briefing
from briefing_agent.models import (
    Article,
    Briefing,
    Category,
    Priority,
    Story,
)


def _articles() -> list[Article]:
    return [
        Article(
            id=f"id-{index}",
            title=f"Story {index}",
            url=f"https://example.com/{index}",
            source="Wire",
            published_at=datetime.now(UTC),
            summary="A detailed and material development for enterprise leaders.",
        )
        for index in range(5)
    ]


def _briefing(ids: list[str]) -> Briefing:
    return Briefing(
        executive_summary=(
            "The day's highest-priority developments point to material changes "
            "in enterprise identity, cyber risk and technology strategy."
        ),
        stories=[
            Story(
                article_id=article_id,
                category=Category.IDENTITY,
                priority=Priority.HIGH,
                headline=f"Material identity development number {index}",
                summary=(
                    "The source reports a sufficiently detailed development "
                    "that has direct implications for enterprise leaders."
                ),
                why_it_matters=(
                    "Executives should review ownership, access policy and "
                    "evidence before the next control assessment."
                ),
            )
            for index, article_id in enumerate(ids, start=1)
        ],
    )


class _Responses:
    def __init__(self, briefings: list[Briefing]) -> None:
        self.briefings = briefings
        self.calls = 0

    def parse(self, **_: object) -> SimpleNamespace:
        briefing = self.briefings[min(self.calls, len(self.briefings) - 1)]
        self.calls += 1
        return SimpleNamespace(output_parsed=briefing)


def test_editorial_retries_unknown_article_id() -> None:
    responses = _Responses(
        [_briefing(["missing", "id-1", "id-2"]), _briefing(["id-0", "id-1", "id-2"])]
    )
    client = SimpleNamespace(responses=responses)
    result = create_briefing(
        _articles(),
        model="test",
        reasoning_effort="low",
        client=client,  # type: ignore[arg-type]
    )
    assert [story.article_id for story in result.stories] == [
        "id-0",
        "id-1",
        "id-2",
    ]
    assert responses.calls == 2


def test_editorial_refuses_to_pad_when_candidates_are_sparse() -> None:
    with pytest.raises(RuntimeError, match="at least 3"):
        create_briefing(
            _articles()[:2],
            model="test",
            reasoning_effort="low",
            client=SimpleNamespace(),  # type: ignore[arg-type]
        )
