from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class SourceAccount:
    handle: str
    category: str
    group: str
    weight: float
    note: str = ""


@dataclass
class SearchSource:
    name: str
    category: str
    query: str
    lang: str = ""
    product: str = "Top"
    weight: float = 5.0


@dataclass
class IntelItem:
    item_id: str
    tweet_id: str
    url: str
    text: str
    created_at: str
    source_handle: str
    source_name: str
    category: str
    source_group: str
    source_note: str
    source_weight: float
    favorite_count: int = 0
    retweet_count: int = 0
    reply_count: int = 0
    quote_count: int = 0
    view_count: int = 0
    language: str = ""
    matched_keywords: list[str] = field(default_factory=list)
    score: float = 0.0
    credibility: str = "待验证"
    raw: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

