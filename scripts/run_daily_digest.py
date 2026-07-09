#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import replace
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_DIR))

from intel.config import load_dotenv, load_runtime_config
from intel.pipeline import filter_sources_by_categories, load_sources, run_pipeline


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Collect Twitter/X intel, summarize it, and push to Telegram.")
    parser.add_argument("--settings", default="config/settings.json", help="Path to settings JSON")
    parser.add_argument("--sources", default="config/sources.json", help="Path to sources JSON")
    parser.add_argument("--env-file", default=".env", help="Path to env file")
    parser.add_argument("--dry-run", action="store_true", help="Validate config and print run plan without network calls")
    parser.add_argument("--no-ai", action="store_true", help="Use rule-based digest instead of OpenAI")
    parser.add_argument("--no-push", action="store_true", help="Do not send Telegram message")
    parser.add_argument("--lookback-hours", type=int, help="Override lookback window for this run")
    parser.add_argument("--categories", help="Comma-separated categories to collect, e.g. ai,games,roblox")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    load_dotenv(PROJECT_DIR / args.env_file)
    settings_path = resolve_project_path(args.settings)
    sources_path = resolve_project_path(args.sources)
    config = load_runtime_config(PROJECT_DIR, settings_path, sources_path)
    if args.lookback_hours is not None:
        config = replace(config, lookback_hours=args.lookback_hours)
    categories = parse_categories(args.categories)
    accounts, searches, _keywords = load_sources(config.sources_path)
    accounts, searches = filter_sources_by_categories(accounts, searches, categories)

    if args.dry_run:
        required = ["TWITTER_TOKEN"]
        if not args.no_ai:
            required.append("OPENAI_API_KEY")
        if not args.no_push:
            required.append("TELEGRAM_BOT_TOKEN")
        missing = [name for name in required if not os.environ.get(name)]
        plan = {
            "project_dir": str(PROJECT_DIR),
            "settings": str(config.settings_path),
            "sources": str(config.sources_path),
            "accounts": len(accounts),
            "searches": len(searches),
            "categories": sorted(categories) if categories else [],
            "lookback_hours": config.lookback_hours,
            "max_tweets_per_account": config.max_tweets_per_account,
            "max_search_results_per_query": config.max_search_results_per_query,
            "openai_model": config.openai_model,
            "push": not args.no_push,
            "use_ai": not args.no_ai,
            "missing_env": missing,
        }
        print(json.dumps(plan, ensure_ascii=False, indent=2))
        return 2 if missing else 0

    result = run_pipeline(config=config, use_ai=not args.no_ai, push=not args.no_push, categories=categories)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def resolve_project_path(value: str) -> Path:
    path = Path(value)
    if path.is_absolute():
        return path
    return PROJECT_DIR / path


def parse_categories(value: str | None) -> set[str] | None:
    if not value:
        return None
    categories = {part.strip() for part in value.split(",") if part.strip()}
    return categories or None


if __name__ == "__main__":
    raise SystemExit(main())
