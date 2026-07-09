#!/usr/bin/env python3
from __future__ import annotations

import getpass
import os
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]
ENV_PATH = PROJECT_DIR / ".env"


FIELDS = [
    ("TWITTER_TOKEN", "6551 / opentwitter token", True),
    ("OPENAI_API_KEY", "OpenAI API key, optional when using Codex automation", False),
    ("OPENAI_MODEL", "OpenAI model", False),
    ("TELEGRAM_BOT_TOKEN", "Telegram bot token", True),
    ("TELEGRAM_CHAT_ID", "Telegram chat id, optional after you message the bot once", False),
]


def read_existing_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
    return values


def masked(value: str) -> str:
    if len(value) <= 8:
        return "*" * len(value)
    return f"{value[:4]}...{value[-4:]}"


def prompt_value(key: str, label: str, required: bool, current: str) -> str:
    suffix = f" [{masked(current)}]" if current else ""
    prompt = f"{label}{suffix}: "
    if key.endswith("TOKEN") or key.endswith("KEY"):
        value = getpass.getpass(prompt)
    else:
        value = input(prompt).strip()
    if not value and current:
        return current
    if not value and not required:
        return ""
    while required and not value:
        value = getpass.getpass(f"{label} is required: ") if key.endswith("TOKEN") or key.endswith("KEY") else input(
            f"{label} is required: "
        ).strip()
    return value


def main() -> int:
    existing = read_existing_env(ENV_PATH)
    values: dict[str, str] = {}
    print(f"Writing local secrets to {ENV_PATH}")
    print("Press Enter to keep an existing value.\n")

    for key, label, required in FIELDS:
        default = existing.get(key, "")
        if key == "OPENAI_MODEL" and not default:
            default = "gpt-4.1-mini"
        values[key] = prompt_value(key, label, required, default)

    lines = [
        f"{key}={value}"
        for key, value in values.items()
        if value
    ]
    lines.append("TWITTER_API_BASE=https://ai.6551.io")
    ENV_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    os.chmod(ENV_PATH, 0o600)
    print(f"\nWrote {ENV_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
