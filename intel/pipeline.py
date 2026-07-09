from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from .config import RuntimeConfig, read_json
from .models import IntelItem, SearchSource, SourceAccount
from .normalize import normalize_account_tweet, normalize_search_tweet, parse_datetime
from .opentwitter import OpenTwitterClient
from .scoring import score_item
from .storage import IntelStore
from .summarizer import fallback_digest, openai_digest, report_date_string
from .telegram import send_telegram_message


def load_sources(path: Path) -> tuple[list[SourceAccount], list[SearchSource], dict[str, list[str]]]:
    raw = read_json(path)
    accounts = [
        SourceAccount(
            handle=str(item["handle"]).strip().lstrip("@"),
            category=str(item["category"]),
            group=str(item["group"]),
            weight=float(item.get("weight", 5)),
            note=str(item.get("note", "")),
        )
        for item in raw.get("accounts", [])
        if isinstance(item, dict)
    ]
    searches = [
        SearchSource(
            name=str(item["name"]),
            category=str(item["category"]),
            query=str(item["query"]),
            lang=str(item.get("lang", "")),
            product=str(item.get("product", "Top")),
            weight=float(item.get("weight", 5)),
        )
        for item in raw.get("searches", [])
        if isinstance(item, dict)
    ]
    keywords = raw.get("keywords", {})
    if not isinstance(keywords, dict):
        keywords = {}
    normalized_keywords = {
        str(category): [str(keyword) for keyword in values]
        for category, values in keywords.items()
        if isinstance(values, list)
    }
    return accounts, searches, normalized_keywords


def filter_sources_by_categories(
    accounts: list[SourceAccount],
    searches: list[SearchSource],
    categories: set[str] | None,
) -> tuple[list[SourceAccount], list[SearchSource]]:
    if not categories:
        return accounts, searches
    return (
        [account for account in accounts if account.category in categories],
        [search for search in searches if search.category in categories],
    )


def collect_items(
    config: RuntimeConfig,
    accounts: list[SourceAccount],
    searches: list[SearchSource],
) -> tuple[list[IntelItem], list[dict[str, str]]]:
    since_dt = datetime.now(timezone.utc) - timedelta(hours=config.lookback_hours)
    since_date = since_dt.date().isoformat()
    until_date = (datetime.now(timezone.utc) + timedelta(days=1)).date().isoformat()
    items: list[IntelItem] = []
    errors: list[dict[str, str]] = []

    def account_task(account: SourceAccount) -> tuple[list[IntelItem], dict[str, str] | None]:
        client = OpenTwitterClient(timeout=config.request_timeout_seconds, retries=config.request_retries)
        try:
            tweets = client.get_user_tweets(account.handle, config.max_tweets_per_account)
        except Exception as exc:
            return [], {
                "type": "account",
                "source": account.handle,
                "error": str(exc) or repr(exc),
            }
        task_items: list[IntelItem] = []
        for tweet in tweets:
            item = normalize_account_tweet(tweet, account)
            if item and is_recent_enough(item, since_dt):
                task_items.append(item)
        return task_items, None

    def search_task(search: SearchSource) -> tuple[list[IntelItem], dict[str, str] | None]:
        client = OpenTwitterClient(timeout=config.request_timeout_seconds, retries=config.request_retries)
        try:
            tweets = client.search(
                keywords=search.query,
                max_results=config.max_search_results_per_query,
                product=search.product,
                lang=search.lang,
                since_date=since_date,
                until_date=until_date,
            )
        except Exception as exc:
            return [], {
                "type": "search",
                "source": search.name,
                "error": str(exc) or repr(exc),
            }
        task_items: list[IntelItem] = []
        for tweet in tweets:
            item = normalize_search_tweet(tweet, search)
            if item and is_recent_enough(item, since_dt):
                task_items.append(item)
        return task_items, None

    workers = max(1, config.collector_workers)
    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = [executor.submit(account_task, account) for account in accounts]
        futures.extend(executor.submit(search_task, search) for search in searches)
        for future in as_completed(futures):
            task_items, error = future.result()
            items.extend(task_items)
            if error:
                errors.append(error)

    return dedupe_items(items), errors


def is_recent_enough(item: IntelItem, since_dt: datetime) -> bool:
    parsed = parse_datetime(item.created_at)
    if parsed is None:
        return True
    return parsed >= since_dt


def dedupe_items(items: list[IntelItem]) -> list[IntelItem]:
    by_id: dict[str, IntelItem] = {}
    for item in items:
        existing = by_id.get(item.item_id)
        if existing is None or item.source_weight > existing.source_weight:
            by_id[item.item_id] = item
    return list(by_id.values())


def select_items(
    items: list[IntelItem],
    keywords_by_category: dict[str, list[str]],
    min_score: float,
    max_items: int,
) -> list[IntelItem]:
    scored = [score_item(item, keywords_by_category) for item in items]
    selected = [item for item in scored if item.score >= min_score]
    selected.sort(key=lambda item: item.score, reverse=True)
    return selected[:max_items]


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def run_pipeline(
    config: RuntimeConfig,
    use_ai: bool,
    push: bool,
    categories: set[str] | None = None,
) -> dict[str, Any]:
    accounts, searches, keywords = load_sources(config.sources_path)
    accounts, searches = filter_sources_by_categories(accounts, searches, categories)
    now_local = datetime.now(ZoneInfo(config.timezone))
    run_slug = now_local.strftime("%Y%m%d_%H%M%S")
    run_dir = config.output_dir / run_slug
    run_dir.mkdir(parents=True, exist_ok=True)

    store = IntelStore(config.database_path)
    run_id = store.start_run()
    pushed = False
    digest_path = run_dir / "digest.md"

    try:
        collected, collection_errors = collect_items(config, accounts, searches)
        selected_candidates = select_items(
            collected,
            keywords_by_category=keywords,
            min_score=config.min_score,
            max_items=max(config.max_items_for_ai * 2, config.max_items_for_ai),
        )
        new_items, updated_count = store.upsert_items(selected_candidates)
        selected_new = sorted(new_items, key=lambda item: item.score, reverse=True)[: config.max_items_for_ai]

        report_date = report_date_string(now_local)
        if use_ai and selected_new:
            digest = openai_digest(
                title=config.report_title,
                items=selected_new,
                report_date=report_date,
                model=config.openai_model,
                max_output_tokens=config.openai_max_output_tokens,
            )
        else:
            digest = fallback_digest(config.report_title, selected_new, report_date)

        digest_path.write_text(digest, encoding="utf-8")
        write_json(run_dir / "collected_items.json", [item.to_dict() for item in collected])
        write_json(run_dir / "selected_new_items.json", [item.to_dict() for item in selected_new])
        write_json(run_dir / "collection_errors.json", collection_errors)

        if push:
            send_telegram_message(digest, config.telegram_disable_web_page_preview)
            pushed = True

        store.finish_run(
            run_id=run_id,
            collected_count=len(collected),
            new_count=len(new_items),
            selected_count=len(selected_new),
            digest_path=str(digest_path),
            pushed=pushed,
        )
        result = {
            "run_id": run_id,
            "run_dir": str(run_dir),
            "digest_path": str(digest_path),
            "collected_items_path": str(run_dir / "collected_items.json"),
            "selected_new_items_path": str(run_dir / "selected_new_items.json"),
            "collection_errors_path": str(run_dir / "collection_errors.json"),
            "account_source_count": len(accounts),
            "search_source_count": len(searches),
            "categories": sorted(categories) if categories else [],
            "collected_count": len(collected),
            "candidate_count": len(selected_candidates),
            "new_count": len(new_items),
            "updated_count": updated_count,
            "selected_count": len(selected_new),
            "collection_error_count": len(collection_errors),
            "pushed": pushed,
        }
        write_json(config.output_dir / "latest_run.json", result)
        return result
    except Exception:
        store.finish_run(
            run_id=run_id,
            collected_count=0,
            new_count=0,
            selected_count=0,
            digest_path=str(digest_path),
            pushed=False,
        )
        raise
    finally:
        store.close()
