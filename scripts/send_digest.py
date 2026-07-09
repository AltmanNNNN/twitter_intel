#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_DIR))

from intel.config import load_dotenv, load_runtime_config
from intel.telegram import send_telegram_message


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Send a Markdown digest file to Telegram.")
    parser.add_argument("digest", nargs="?", help="Digest Markdown path. Defaults to runs/latest_run.json digest_path.")
    parser.add_argument("--settings", default="config/settings.json", help="Path to settings JSON")
    parser.add_argument("--env-file", default=".env", help="Path to env file")
    parser.add_argument("--dry-run", action="store_true", help="Print message length without sending")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    load_dotenv(PROJECT_DIR / args.env_file)
    config = load_runtime_config(PROJECT_DIR, resolve_project_path(args.settings), PROJECT_DIR / "config/sources.json")
    digest_path = resolve_digest_path(args.digest)
    text = digest_path.read_text(encoding="utf-8").strip()
    if not text:
        raise RuntimeError(f"Digest is empty: {digest_path}")

    if args.dry_run:
        print(json.dumps({"digest_path": str(digest_path), "characters": len(text)}, ensure_ascii=False, indent=2))
        return 0

    send_telegram_message(text, config.telegram_disable_web_page_preview)
    print(json.dumps({"sent": True, "digest_path": str(digest_path), "characters": len(text)}, ensure_ascii=False, indent=2))
    return 0


def resolve_project_path(value: str) -> Path:
    path = Path(value)
    if path.is_absolute():
        return path
    return PROJECT_DIR / path


def resolve_digest_path(value: str | None) -> Path:
    if value:
        path = Path(value)
        if not path.is_absolute():
            path = PROJECT_DIR / path
        return path

    latest_path = PROJECT_DIR / "runs/latest_run.json"
    if not latest_path.exists():
        raise RuntimeError("No digest path provided and runs/latest_run.json does not exist")
    latest = json.loads(latest_path.read_text(encoding="utf-8"))
    digest_path = Path(str(latest["digest_path"]))
    if not digest_path.is_absolute():
        digest_path = PROJECT_DIR / digest_path
    return digest_path


if __name__ == "__main__":
    raise SystemExit(main())

