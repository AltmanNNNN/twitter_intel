from __future__ import annotations

import os
import time
from typing import Any

import requests


class OpenTwitterClient:
    """Small REST client for the API used by 6551Team/opentwitter-mcp."""

    def __init__(
        self,
        token: str | None = None,
        base_url: str | None = None,
        timeout: int = 12,
        retries: int = 1,
    ) -> None:
        self.token = token or os.environ.get("TWITTER_TOKEN") or os.environ.get("OPENNEWS_TOKEN")
        if not self.token:
            raise RuntimeError("TWITTER_TOKEN is required. Get it from https://6551.io/mcp")
        self.base_url = (base_url or os.environ.get("TWITTER_API_BASE") or "https://ai.6551.io").rstrip("/")
        self.timeout = timeout
        self.retries = retries
        self.session = requests.Session()
        self.session.headers.update(
            {
                "Authorization": f"Bearer {self.token}",
                "Content-Type": "application/json",
            }
        )

    def post(self, endpoint: str, payload: dict[str, Any]) -> dict[str, Any]:
        url = f"{self.base_url}{endpoint}"
        last_error: Exception | None = None
        for attempt in range(self.retries + 1):
            try:
                response = self.session.post(url, json=payload, timeout=self.timeout)
                response.raise_for_status()
                data = response.json()
                if not isinstance(data, dict):
                    raise RuntimeError(f"Unexpected response from {endpoint}: {type(data).__name__}")
                return data
            except Exception as exc:
                last_error = exc
                if attempt < self.retries:
                    time.sleep(1.5 * (attempt + 1))
        raise RuntimeError(f"Request failed for {endpoint}: {last_error}") from last_error

    def get_user_tweets(
        self,
        username: str,
        max_results: int,
        include_replies: bool = False,
        include_retweets: bool = False,
    ) -> list[dict[str, Any]]:
        payload = {
            "username": username,
            "maxResults": max_results,
            "product": "Latest",
            "includeReplies": include_replies,
            "includeRetweets": include_retweets,
        }
        return self._extract_list(self.post("/open/twitter_user_tweets", payload))

    def search(
        self,
        keywords: str,
        max_results: int,
        product: str = "Top",
        lang: str = "",
        since_date: str = "",
        until_date: str = "",
    ) -> list[dict[str, Any]]:
        payload: dict[str, Any] = {
            "keywords": keywords,
            "maxResults": max_results,
            "product": product,
            "excludeReplies": True,
            "excludeRetweets": True,
        }
        if lang:
            payload["lang"] = lang
        if since_date:
            payload["sinceDate"] = since_date
        if until_date:
            payload["untilDate"] = until_date
        return self._extract_list(self.post("/open/twitter_search", payload))

    @staticmethod
    def _extract_list(response: dict[str, Any]) -> list[dict[str, Any]]:
        data = response.get("data", [])
        if isinstance(data, list):
            return [item for item in data if isinstance(item, dict)]
        if isinstance(data, dict):
            for key in ("tweets", "items", "list", "results", "statuses"):
                value = data.get(key)
                if isinstance(value, list):
                    return [item for item in value if isinstance(item, dict)]
        return []
