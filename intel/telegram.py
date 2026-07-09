from __future__ import annotations

import os

import requests


def telegram_error(response: requests.Response) -> RuntimeError:
    try:
        payload = response.json()
    except ValueError:
        payload = {"description": response.text[:300]}
    description = payload.get("description") if isinstance(payload, dict) else ""
    return RuntimeError(f"Telegram API failed: HTTP {response.status_code} {description}")


def get_latest_chat_id(token: str) -> str:
    response = requests.get(f"https://api.telegram.org/bot{token}/getUpdates", timeout=30)
    if response.status_code >= 400:
        raise telegram_error(response)
    data = response.json()
    if not data.get("ok"):
        raise RuntimeError(f"Telegram getUpdates failed: {data}")

    updates = data.get("result", [])
    for update in reversed(updates):
        message = update.get("message") or update.get("channel_post") or update.get("edited_message")
        if isinstance(message, dict):
            chat = message.get("chat")
            if isinstance(chat, dict) and chat.get("id") is not None:
                return str(chat["id"])

    raise RuntimeError(
        "TELEGRAM_CHAT_ID is not set and getUpdates returned no chats. "
        "Send one message to your bot first, then run again."
    )


def split_message(text: str, limit: int = 3900) -> list[str]:
    if len(text) <= limit:
        return [text]
    chunks: list[str] = []
    remaining = text
    while remaining:
        if len(remaining) <= limit:
            chunks.append(remaining)
            break
        split_at = remaining.rfind("\n", 0, limit)
        if split_at < limit * 0.6:
            split_at = limit
        chunks.append(remaining[:split_at].strip())
        remaining = remaining[split_at:].strip()
    return chunks


def send_telegram_message(text: str, disable_web_page_preview: bool = True) -> None:
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID")
    if not token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is required")
    if not chat_id:
        chat_id = get_latest_chat_id(token)

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    for chunk in split_message(text):
        response = requests.post(
            url,
            json={
                "chat_id": chat_id,
                "text": chunk,
                "disable_web_page_preview": disable_web_page_preview,
            },
            timeout=30,
        )
        if response.status_code >= 400:
            raise telegram_error(response)
        data = response.json()
        if not data.get("ok"):
            raise RuntimeError(f"Telegram sendMessage failed: {data}")
