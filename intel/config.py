from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class RuntimeConfig:
    project_dir: Path
    settings_path: Path
    sources_path: Path
    lookback_hours: int
    max_tweets_per_account: int
    max_search_results_per_query: int
    max_items_for_ai: int
    min_score: float
    collector_workers: int
    request_timeout_seconds: int
    request_retries: int
    timezone: str
    report_title: str
    output_dir: Path
    database_path: Path
    openai_model: str
    openai_max_output_tokens: int
    telegram_disable_web_page_preview: bool


def load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def read_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return data


def resolve_path(base: Path, value: str) -> Path:
    path = Path(value)
    if path.is_absolute():
        return path
    return base / path


def load_runtime_config(project_dir: Path, settings_path: Path, sources_path: Path) -> RuntimeConfig:
    settings = read_json(settings_path)
    openai_model = os.environ.get("OPENAI_MODEL") or str(settings.get("openai_model", "gpt-4.1-mini"))
    return RuntimeConfig(
        project_dir=project_dir,
        settings_path=settings_path,
        sources_path=sources_path,
        lookback_hours=int(settings.get("lookback_hours", 24)),
        max_tweets_per_account=int(settings.get("max_tweets_per_account", 25)),
        max_search_results_per_query=int(settings.get("max_search_results_per_query", 25)),
        max_items_for_ai=int(settings.get("max_items_for_ai", 45)),
        min_score=float(settings.get("min_score", 7.0)),
        collector_workers=int(settings.get("collector_workers", 6)),
        request_timeout_seconds=int(settings.get("request_timeout_seconds", 12)),
        request_retries=int(settings.get("request_retries", 1)),
        timezone=str(settings.get("timezone", "Asia/Shanghai")),
        report_title=str(settings.get("report_title", "AI 与游戏情报日报")),
        output_dir=resolve_path(project_dir, str(settings.get("output_dir", "runs"))),
        database_path=resolve_path(project_dir, str(settings.get("database_path", "data/intel.sqlite"))),
        openai_model=openai_model,
        openai_max_output_tokens=int(settings.get("openai_max_output_tokens", 2200)),
        telegram_disable_web_page_preview=bool(settings.get("telegram_disable_web_page_preview", True)),
    )
