from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from .models import IntelItem, SearchSource, SourceAccount


def clean_handle(value: str) -> str:
    return str(value or "").strip().lstrip("@")


def parse_count(value: Any) -> int:
    if value is None or value == "":
        return 0
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return 0


def parse_datetime(value: str) -> datetime | None:
    if not value:
        return None
    raw = str(value).strip()
    candidates = [
        raw,
        raw.replace("Z", "+00:00"),
    ]
    for candidate in candidates:
        try:
            dt = datetime.fromisoformat(candidate)
            if dt.tzinfo is None:
                return dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc)
        except ValueError:
            continue
    # Twitter-style fallback: Tue Feb 20 12:00:00 +0000 2024
    for fmt in ("%a %b %d %H:%M:%S %z %Y", "%Y-%m-%d %H:%M:%S%z", "%Y-%m-%d %H:%M:%S"):
        try:
            dt = datetime.strptime(raw, fmt)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc)
        except ValueError:
            continue
    return None


def tweet_text(tweet: dict[str, Any]) -> str:
    for key in ("text", "fullText", "content", "body"):
        value = tweet.get(key)
        if isinstance(value, str) and value.strip():
            return " ".join(value.split())
    return ""


def tweet_id(tweet: dict[str, Any]) -> str:
    for key in ("id", "idStr", "id_str", "tweetId", "tweet_id", "twId"):
        value = tweet.get(key)
        if value is not None and str(value).strip():
            return str(value).strip()
    return ""


def tweet_handle(tweet: dict[str, Any], fallback: str) -> str:
    for key in ("userScreenName", "screenName", "username", "twAccount"):
        value = tweet.get(key)
        if isinstance(value, str) and value.strip():
            return clean_handle(value)
    user = tweet.get("user")
    if isinstance(user, dict):
        for key in ("screenName", "screen_name", "username"):
            value = user.get(key)
            if isinstance(value, str) and value.strip():
                return clean_handle(value)
    return clean_handle(fallback)


def normalize_account_tweet(tweet: dict[str, Any], source: SourceAccount) -> IntelItem | None:
    return normalize_tweet(
        tweet=tweet,
        category=source.category,
        source_group=source.group,
        source_note=source.note,
        source_weight=source.weight,
        source_name=source.handle,
        fallback_handle=source.handle,
    )


def normalize_search_tweet(tweet: dict[str, Any], source: SearchSource) -> IntelItem | None:
    return normalize_tweet(
        tweet=tweet,
        category=source.category,
        source_group="search",
        source_note=f"keyword search: {source.query}",
        source_weight=source.weight,
        source_name=source.name,
        fallback_handle="",
    )


def normalize_tweet(
    tweet: dict[str, Any],
    category: str,
    source_group: str,
    source_note: str,
    source_weight: float,
    source_name: str,
    fallback_handle: str,
) -> IntelItem | None:
    tw_id = tweet_id(tweet)
    text = tweet_text(tweet)
    if not tw_id or not text:
        return None

    handle = tweet_handle(tweet, fallback_handle)
    url = f"https://x.com/{handle}/status/{tw_id}" if handle else f"https://x.com/i/web/status/{tw_id}"
    created_at = str(tweet.get("createdAt") or tweet.get("created_at") or tweet.get("date") or "")

    return IntelItem(
        item_id=tw_id,
        tweet_id=tw_id,
        url=url,
        text=text,
        created_at=created_at,
        source_handle=handle,
        source_name=source_name,
        category=category,
        source_group=source_group,
        source_note=source_note,
        source_weight=float(source_weight),
        favorite_count=parse_count(tweet.get("favoriteCount") or tweet.get("likeCount") or tweet.get("likes")),
        retweet_count=parse_count(tweet.get("retweetCount") or tweet.get("retweets")),
        reply_count=parse_count(tweet.get("replyCount") or tweet.get("replies")),
        quote_count=parse_count(tweet.get("quoteCount") or tweet.get("quotes")),
        view_count=parse_count(tweet.get("viewCount") or tweet.get("views")),
        language=str(tweet.get("language") or tweet.get("lang") or ""),
        raw=tweet,
    )

