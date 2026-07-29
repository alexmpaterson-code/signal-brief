from __future__ import annotations

from datetime import UTC, datetime, timedelta

from .models import Article, Briefing, Category, Priority, Story


def sample_content(
    generated_at: datetime | None = None,
) -> tuple[Briefing, list[Article]]:
    generated_at = (generated_at or datetime.now(UTC)).astimezone(UTC)
    articles = [
        Article(
            id="sample-identity",
            title="Boards move machine identities onto the risk register",
            url="https://example.com/identity",
            source="Illustrative Identity Review",
            published_at=generated_at - timedelta(hours=3, minutes=20),
            summary="Illustrative preview content.",
            category_hint="Identity & Access",
        ),
        Article(
            id="sample-breach",
            title="Critical supplier compromise tests third-party access controls",
            url="https://example.com/breach",
            source="Illustrative Cyber Desk",
            published_at=generated_at - timedelta(hours=6, minutes=5),
            summary="Illustrative preview content.",
            category_hint="Cybersecurity",
        ),
        Article(
            id="sample-ai",
            title="Agentic AI puts delegated access under scrutiny",
            url="https://example.com/ai",
            source="Illustrative Technology Journal",
            published_at=generated_at - timedelta(hours=9, minutes=40),
            summary="Illustrative preview content.",
            category_hint="Artificial Intelligence",
        ),
        Article(
            id="sample-policy",
            title="New export controls redraw the AI infrastructure map",
            url="https://example.com/policy",
            source="Illustrative World Briefing",
            published_at=generated_at - timedelta(hours=14, minutes=15),
            summary="Illustrative preview content.",
            category_hint="Geopolitics & Economics",
        ),
    ]
    briefing = Briefing(
        executive_summary=(
            "Identity is becoming the control plane for two converging risks: "
            "autonomous software acting at machine speed and concentrated "
            "technology supply chains. The practical theme for leaders is "
            "accountability—knowing which human approved an agent, which "
            "supplier can reach critical systems, and where policy shifts may "
            "change that exposure."
        ),
        stories=[
            Story(
                article_id="sample-identity",
                category=Category.IDENTITY,
                priority=Priority.CRITICAL,
                headline="Machine identities move from inventory problem to board risk",
                summary=(
                    "An illustrative survey finds that enterprises are creating "
                    "service accounts and workload credentials faster than they "
                    "can assign ownership, review privilege or enforce expiry."
                ),
                why_it_matters=(
                    "Treat non-human identity governance as a control programme "
                    "with accountable owners, not a one-off discovery exercise."
                ),
            ),
            Story(
                article_id="sample-breach",
                category=Category.CYBER,
                priority=Priority.CRITICAL,
                headline="Supplier compromise exposes the hidden reach of standing access",
                summary=(
                    "A fictional incident used for this design preview shows "
                    "how a trusted support connection could become a route into "
                    "multiple customer environments before containment."
                ),
                why_it_matters=(
                    "Third-party identities need time-bounded access, session "
                    "evidence and rapid revocation across every connected tenant."
                ),
            ),
            Story(
                article_id="sample-ai",
                category=Category.AI,
                priority=Priority.HIGH,
                headline="Agentic AI turns delegation into the next access challenge",
                summary=(
                    "As software agents begin to initiate workflows, approve "
                    "routine actions and call enterprise tools, conventional "
                    "user-centric access models leave important policy gaps."
                ),
                why_it_matters=(
                    "Every agent needs a distinct identity, constrained authority "
                    "and a traceable link to the person and policy behind it."
                ),
            ),
            Story(
                article_id="sample-policy",
                category=Category.WORLD,
                priority=Priority.HIGH,
                headline="Export controls reshape where AI capacity can be built",
                summary=(
                    "This illustrative policy story demonstrates how restrictions "
                    "on advanced chips and infrastructure investment could alter "
                    "cloud capacity, vendor strategy and cross-border deployment."
                ),
                why_it_matters=(
                    "Technology road maps should model policy concentration risk "
                    "alongside cost, performance and data-residency constraints."
                ),
            ),
        ],
    )
    return briefing, articles
