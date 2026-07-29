from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SOURCES_PATH = ROOT / "config" / "sources.yaml"
DEFAULT_TEMPLATE_PATH = ROOT / "briefing_agent" / "templates" / "briefing.html.j2"


def _env_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    value = os.getenv(name)
    return int(value) if value else default


@dataclass(frozen=True, slots=True)
class Settings:
    openai_model: str
    reasoning_effort: str
    lookback_hours: int
    min_items: int
    max_items: int
    editorial_pool_size: int
    email_provider: str
    email_from: str
    email_to: tuple[str, ...]
    sources_path: Path
    template_path: Path
    output_dir: Path

    @classmethod
    def from_env(cls) -> "Settings":
        recipients = tuple(
            item.strip()
            for item in os.getenv("EMAIL_TO", "").split(",")
            if item.strip()
        )
        settings = cls(
            openai_model=os.getenv("OPENAI_MODEL", "gpt-5.6"),
            reasoning_effort=os.getenv("OPENAI_REASONING_EFFORT", "medium"),
            lookback_hours=_env_int("BRIEFING_LOOKBACK_HOURS", 24),
            min_items=_env_int("BRIEFING_MIN_ITEMS", 3),
            max_items=_env_int("BRIEFING_MAX_ITEMS", 5),
            editorial_pool_size=_env_int("EDITORIAL_POOL_SIZE", 24),
            email_provider=os.getenv("EMAIL_PROVIDER", "resend").lower(),
            email_from=os.getenv(
                "EMAIL_FROM", "The Signal Brief <brief@example.com>"
            ),
            email_to=recipients,
            sources_path=Path(
                os.getenv("BRIEFING_SOURCES_PATH", str(DEFAULT_SOURCES_PATH))
            ),
            template_path=Path(
                os.getenv("BRIEFING_TEMPLATE_PATH", str(DEFAULT_TEMPLATE_PATH))
            ),
            output_dir=Path(os.getenv("BRIEFING_OUTPUT_DIR", str(ROOT / "output"))),
        )
        settings.validate()
        return settings

    def validate(self) -> None:
        if not 3 <= self.min_items <= self.max_items <= 5:
            raise ValueError(
                "Story limits must satisfy 3 <= min <= max <= 5; "
                f"got {self.min_items}..{self.max_items}."
            )
        if self.lookback_hours < 1 or self.lookback_hours > 72:
            raise ValueError("BRIEFING_LOOKBACK_HOURS must be between 1 and 72.")
        if self.reasoning_effort not in {
            "none",
            "low",
            "medium",
            "high",
            "xhigh",
            "max",
        }:
            raise ValueError("OPENAI_REASONING_EFFORT is not supported.")


def load_source_config(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        payload = yaml.safe_load(handle) or {}
    if not payload.get("feeds") and not payload.get("google_news_queries"):
        raise ValueError(f"No sources configured in {path}.")
    return payload
