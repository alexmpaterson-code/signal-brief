from __future__ import annotations

import argparse
import logging
from pathlib import Path

from .config import ROOT, Settings
from .pipeline import run, write_sample


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m briefing_agent",
        description="Generate and deliver The Signal Brief.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    run_parser = subparsers.add_parser("run", help="Generate a live briefing.")
    run_parser.add_argument(
        "--no-send",
        action="store_true",
        help="Generate artifacts without sending email.",
    )
    sample_parser = subparsers.add_parser(
        "sample", help="Render an illustrative HTML preview."
    )
    sample_parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "sample" / "briefing-preview.html",
    )
    return parser


def main() -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s — %(message)s",
    )
    args = _parser().parse_args()
    settings = Settings.from_env()
    if args.command == "sample":
        rendered = write_sample(settings, output_path=args.output)
        print(f"Wrote {args.output.resolve()} ({len(rendered.briefing.stories)} stories)")
        return 0

    rendered, result = run(settings, send_email=not args.no_send)
    delivery = (
        "not sent"
        if result is None
        else (
            "duplicate prevented"
            if result.duplicate_prevented
            else f"sent via {result.provider}"
        )
    )
    print(
        f"Generated {len(rendered.briefing.stories)} stories; "
        f"{delivery}; artifacts in {settings.output_dir.resolve()}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
