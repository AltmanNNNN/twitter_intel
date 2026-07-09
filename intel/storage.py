from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from .models import IntelItem


SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    item_id TEXT PRIMARY KEY,
    tweet_id TEXT NOT NULL,
    url TEXT NOT NULL,
    text TEXT NOT NULL,
    created_at TEXT,
    source_handle TEXT,
    source_name TEXT,
    category TEXT,
    source_group TEXT,
    source_note TEXT,
    source_weight REAL,
    favorite_count INTEGER,
    retweet_count INTEGER,
    reply_count INTEGER,
    quote_count INTEGER,
    view_count INTEGER,
    language TEXT,
    matched_keywords TEXT,
    score REAL,
    credibility TEXT,
    raw_json TEXT,
    first_seen_at TEXT NOT NULL,
    last_seen_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    collected_count INTEGER DEFAULT 0,
    new_count INTEGER DEFAULT 0,
    selected_count INTEGER DEFAULT 0,
    digest_path TEXT,
    pushed INTEGER DEFAULT 0
);
"""


class IntelStore:
    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self.conn = sqlite3.connect(path)
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    def start_run(self) -> int:
        started_at = datetime.now(timezone.utc).isoformat()
        cur = self.conn.execute("INSERT INTO runs (started_at) VALUES (?)", (started_at,))
        self.conn.commit()
        return int(cur.lastrowid)

    def finish_run(
        self,
        run_id: int,
        collected_count: int,
        new_count: int,
        selected_count: int,
        digest_path: str,
        pushed: bool,
    ) -> None:
        self.conn.execute(
            """
            UPDATE runs
            SET finished_at = ?, collected_count = ?, new_count = ?, selected_count = ?, digest_path = ?, pushed = ?
            WHERE id = ?
            """,
            (
                datetime.now(timezone.utc).isoformat(),
                collected_count,
                new_count,
                selected_count,
                digest_path,
                1 if pushed else 0,
                run_id,
            ),
        )
        self.conn.commit()

    def upsert_items(self, items: list[IntelItem]) -> tuple[list[IntelItem], int]:
        new_items: list[IntelItem] = []
        updated = 0
        now = datetime.now(timezone.utc).isoformat()

        for item in items:
            exists = self.conn.execute("SELECT 1 FROM items WHERE item_id = ?", (item.item_id,)).fetchone()
            if exists:
                self.conn.execute(
                    """
                    UPDATE items
                    SET favorite_count = ?, retweet_count = ?, reply_count = ?, quote_count = ?,
                        view_count = ?, matched_keywords = ?, score = ?, credibility = ?,
                        raw_json = ?, last_seen_at = ?
                    WHERE item_id = ?
                    """,
                    (
                        item.favorite_count,
                        item.retweet_count,
                        item.reply_count,
                        item.quote_count,
                        item.view_count,
                        json.dumps(item.matched_keywords, ensure_ascii=False),
                        item.score,
                        item.credibility,
                        json.dumps(item.raw, ensure_ascii=False),
                        now,
                        item.item_id,
                    ),
                )
                updated += 1
            else:
                self.conn.execute(
                    """
                    INSERT INTO items (
                        item_id, tweet_id, url, text, created_at, source_handle, source_name,
                        category, source_group, source_note, source_weight, favorite_count,
                        retweet_count, reply_count, quote_count, view_count, language,
                        matched_keywords, score, credibility, raw_json, first_seen_at, last_seen_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        item.item_id,
                        item.tweet_id,
                        item.url,
                        item.text,
                        item.created_at,
                        item.source_handle,
                        item.source_name,
                        item.category,
                        item.source_group,
                        item.source_note,
                        item.source_weight,
                        item.favorite_count,
                        item.retweet_count,
                        item.reply_count,
                        item.quote_count,
                        item.view_count,
                        item.language,
                        json.dumps(item.matched_keywords, ensure_ascii=False),
                        item.score,
                        item.credibility,
                        json.dumps(item.raw, ensure_ascii=False),
                        now,
                        now,
                    ),
                )
                new_items.append(item)
        self.conn.commit()
        return new_items, updated

