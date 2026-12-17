"""Rich terminal interface for Omni Scraper."""

from __future__ import annotations

import argparse
import asyncio
import json
from collections.abc import Sequence
from typing import Any

from dotenv import load_dotenv
from rich.console import Console
from rich.table import Table

from omni_scraper import __version__
from omni_scraper.connectors.http import configure_logging
from omni_scraper.connectors.registry import available_sources
from omni_scraper.paths import CONFIG_DIR
from omni_scraper.pipelines.jev_evaluator import JevBatchResult, JevEvaluator
from omni_scraper.pipelines.normalize import ScrapeResult
from omni_scraper.pipelines.provider_registry import provider_manifest
from omni_scraper.workflows.escalation_orchestrator import EscalationOrchestrator

console = Console()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="omni-scraper",
        description="Collect public and authorized data sources into one normalized schema.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    run = subparsers.add_parser("run", help="Run a multi-source scrape and optional Jev evaluation")
    run.add_argument("--query", required=True, help="Search query or an http(s) URL")
    run.add_argument(
        "--sources",
        default="hackernews,github,arxiv,techmeme,rss",
        help="Comma-separated source names",
    )
    run.add_argument("--limit", type=int, default=25, help="Maximum documents per source")
    run.add_argument(
        "--jev-preset",
        default="market_opportunity_scanner",
        help="Preset name from the bundled jev_presets.json (omni-scraper presets)",
    )
    run.add_argument("--no-evaluate", action="store_true", help="Skip Jev evaluation")
    run.add_argument("--force-heavy", action="store_true", help="Skip direct APIs and use heavy providers")
    run.add_argument("--no-standard", action="store_true", help="Disable Playwright standard path")
    run.add_argument("--no-heavy", action="store_true", help="Disable Bright Data/Apify heavy path")
    run.add_argument("--format", choices=("table", "json"), default="table")

    subparsers.add_parser("sources", help="List configured source names")
    subparsers.add_parser("presets", help="List configured Jev presets")
    subparsers.add_parser("providers", help="Show provider capabilities, endpoints, workflows and skills")
    subparsers.add_parser("provider-drift", help="Compare provider catalogs and upstream commits with the committed snapshot")
    return parser


async def _provider_drift() -> dict[str, Any]:
    from omni_scraper.pipelines.provider_maintenance import check_drift
    return await check_drift()


async def run_scrape(args: argparse.Namespace) -> tuple[ScrapeResult, JevBatchResult | None]:
    sources = [part.strip() for part in args.sources.split(",") if part.strip()]
    orchestrator = EscalationOrchestrator(
        sources=sources,
        force_heavy=args.force_heavy,
        allow_standard=not args.no_standard,
        allow_heavy=not args.no_heavy,
    )
    result = await orchestrator.run(args.query, limit=max(args.limit, 1))
    evaluation = None
    if not args.no_evaluate:
        evaluator = JevEvaluator(preset_name=args.jev_preset)
        evaluation = await evaluator.evaluate_many(result.documents)
    return result, evaluation


def main(argv: Sequence[str] | None = None) -> int:
    load_dotenv()
    args = build_parser().parse_args(argv)
    configure_logging()
    if args.command == "sources":
        console.print("\n".join(available_sources()))
        return 0
    if args.command == "presets":
        console.print("\n".join(_preset_names()))
        return 0
    if args.command == "providers":
        console.print_json(json.dumps(provider_manifest(), ensure_ascii=False))
        return 0
    if args.command == "provider-drift":
        console.print_json(json.dumps(asyncio.run(_provider_drift()), ensure_ascii=False))
        return 0
    result, evaluation = asyncio.run(run_scrape(args))
    if args.format == "json":
        console.print_json(
            json.dumps(
                {
                    "scrape": result.model_dump(mode="json"),
                    "evaluation": evaluation.model_dump(mode="json") if evaluation else None,
                },
                ensure_ascii=False,
            )
        )
    else:
        _render_table(result, evaluation)
    return 1 if result.errors and not result.documents else 0


def _preset_names() -> list[str]:
    path = CONFIG_DIR / "jev_presets.json"
    payload: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return sorted(payload)


def _render_table(result: ScrapeResult, evaluation: JevBatchResult | None) -> None:
    scores = {item.document_id: item for item in evaluation.results} if evaluation else {}
    table = Table(title=f"Omni Scraper: {result.query}", show_lines=False)
    table.add_column("Source", style="cyan", no_wrap=True)
    table.add_column("Title", style="white", overflow="fold")
    table.add_column("Score", justify="right", style="green")
    table.add_column("Action", style="magenta")
    table.add_column("URL", style="blue", overflow="fold")
    for document in result.documents:
        evaluation_item = scores.get(document.id)
        table.add_row(
            document.source,
            document.title,
            f"{evaluation_item.score:.2f}" if evaluation_item else "-",
            evaluation_item.recommended_action if evaluation_item else "-",
            document.url,
        )
    console.print(table)
    console.print(
        f"[dim]documents={len(result.documents)} errors={len(result.errors)} "
        f"attempts={','.join(result.metadata.get('attempts', [])) or 'none'}[/dim]"
    )
    for error in result.errors:
        console.print(f"[yellow]{error.source}[/yellow]: {error.message}")


if __name__ == "__main__":
    raise SystemExit(main())
