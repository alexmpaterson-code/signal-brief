from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


@dataclass(slots=True)
class Article:
    id: str
    title: str
    url: str
    source: str
    published_at: datetime
    summary: str = ""
    feed_name: str = ""
    category_hint: str = ""
    priority_hint: float = 0.0
    content: str = ""
    matched_watchlist: list[str] = field(default_factory=list)
    matched_thought_leaders: list[str] = field(default_factory=list)
    breach_classification: str = ""
    score: float = 0.0

    def to_prompt_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "source": self.source,
            "published_at_utc": self.published_at.isoformat(),
            "summary": self.summary[:1_200],
            "article_excerpt": self.content[:2_500],
            "category_hint": self.category_hint,
            "watchlist_matches": self.matched_watchlist,
            "identity_thought_leader_matches": self.matched_thought_leaders,
            "breach_classification": self.breach_classification,
            "machine_priority_score": round(self.score, 2),
        }

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["published_at"] = self.published_at.isoformat()
        return payload


class Category(str, Enum):
    IDENTITY = "Identity & Access"
    AI = "Artificial Intelligence"
    CYBER = "Cybersecurity"
    TECH = "Technology & Markets"
    WORLD = "Geopolitics & Economics"


class Priority(str, Enum):
    CRITICAL = "Critical"
    HIGH = "High"


class Story(BaseModel):
    model_config = ConfigDict(extra="forbid")

    article_id: str = Field(description="ID of the single best source article")
    category: Category
    priority: Priority
    headline: str = Field(min_length=12, max_length=130)
    summary: str = Field(min_length=40, max_length=700)
    why_it_matters: str = Field(min_length=30, max_length=420)

    @field_validator("headline", "summary", "why_it_matters")
    @classmethod
    def no_markup(cls, value: str) -> str:
        return value.replace("<", "").replace(">", "").strip()


class Briefing(BaseModel):
    model_config = ConfigDict(extra="forbid")

    executive_summary: str = Field(min_length=60, max_length=1_100)
    stories: list[Story] = Field(min_length=3, max_length=5)


@dataclass(slots=True)
class RenderedBriefing:
    subject: str
    html: str
    text: str
    briefing: Briefing
    articles_by_id: dict[str, Article]
    generated_at: datetime
