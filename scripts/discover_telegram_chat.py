#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

import requests

PROJECT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_DIR))

from intel.config import load_dotenv


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Discover Telegram chat_id from bot getUpdates.")
    parser.add_argument("--env-file", default=".env", help="Path to env file")
    parser.add_argument("--wait", type=int, default=120, help="Seconds to wait for a new message")
    parser.add_argument("--poll-interval", type=float, default=2.0, help="Polling interval in seconds")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    load_dotenv(PROJECT_DIR / args.env_file)
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is required in .env")

    print("Send a message to your Telegram bot now. For a private chat, send /start or hi.")
    print("Waiting for updates...")

    deadline = time.time() + args.wait
    last_payload: dict | None = None
    while time.time() <= deadline:
        response = requests.get(f"https://api.telegram.org/bot{token}/getUpdates", timeout=30)
        response.raise_for_status()
        payload = response.json()
        last_payload = payload
        if not payload.get("ok"):
            raise RuntimeError(f"Telegram getUpdates failed: {payload}")

        chat = latest_chat(payload.get("result", []))
        if chat:
            print(json.dumps(chat, ensure_ascii=False, indent=2))
            print(f"\nUse this in .env if you want a fixed destination:\nTELEGRAM_CHAT_ID={chat['id']}")
            return 0
        time.sleep(args.poll_interval)

    print("No chat found.")
    print("Last getUpdates response:")
    print(json.dumps(last_payload or {}, ensure_ascii=False, indent=2))
    return 2


def latest_chat(updates: object) -> dict | None:
    if not isinstance(updates, list):
        return None
    for update in reversed(updates):
        if not isinstance(update, dict):
            continue
        message = update.get("message") or update.get("channel_post") or update.get("edited_message")
        if isinstance(message, dict):
            chat = message.get("chat")
            if isinstance(chat, dict) and chat.get("id") is not None:
                return {
                    "id": str(chat["id"]),
                    "type": chat.get("type", ""),
                    "title": chat.get("title", ""),
                    "username": chat.get("username", ""),
                    "first_name": chat.get("first_name", ""),
                    "last_name": chat.get("last_name", ""),
                }
    return None


if __name__ == "__main__":
    raise SystemExit(main())

