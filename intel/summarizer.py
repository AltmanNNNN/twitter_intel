from __future__ import annotations

import json
import os
from datetime import datetime
from typing import Any

import requests

from .models import IntelItem


def fallback_digest(title: str, items: list[IntelItem], report_date: str) -> str:
    lines = [f"# {title}｜{report_date}", "", "## 今日重点"]
    if not items:
        lines.append("过去一个周期没有筛到新的高分信息。")
        return "\n".join(lines)

    for idx, item in enumerate(items[:8], start=1):
        lines.append(f"{idx}. [{item.category}] @{item.source_handle}: {item.text[:120]} ({item.credibility})")
        lines.append(f"   {item.url}")

    sections = [("ai", "AI 新模型 / 热点"), ("games", "Steam / 主机 / 大厂游戏"), ("roblox", "Roblox / UGC")]
    for category, heading in sections:
        category_items = [item for item in items if item.category == category]
        if not category_items:
            continue
        lines.extend(["", f"## {heading}"])
        for item in category_items[:10]:
            lines.append(
                f"- @{item.source_handle}｜{item.credibility}｜score {item.score}: {item.text[:180]}\n  {item.url}"
            )
    return "\n".join(lines)


def openai_digest(
    title: str,
    items: list[IntelItem],
    report_date: str,
    model: str,
    max_output_tokens: int,
) -> str:
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is required for AI summarization")

    payload_items = [
        {
            "category": item.category,
            "source": f"@{item.source_handle}",
            "source_group": item.source_group,
            "credibility": item.credibility,
            "score": item.score,
            "created_at": item.created_at,
            "text": item.text,
            "url": item.url,
            "metrics": {
                "likes": item.favorite_count,
                "retweets": item.retweet_count,
                "quotes": item.quote_count,
                "replies": item.reply_count,
                "views": item.view_count,
            },
            "matched_keywords": item.matched_keywords,
            "source_note": item.source_note,
        }
        for item in items
    ]

    instructions = (
        "你是一个严谨的中文情报编辑。只允许使用用户提供的 tweets JSON，不要引入外部事实，不要编造。"
        "目标是给用户每天较全面地了解：新的 AI 热点和模型；Steam、Roblox、主机和大厂游戏新消息。"
        "必须区分：官方确认、平台/数据库信号、媒体报道、爆料待验证。"
        "爆料、传闻和数据挖掘即使不准确也可能有跟踪价值，不要因为未经证实就丢弃；"
        "但必须明确写“待验证”，并避免把它说成事实。每条重要信息保留来源 URL。"
        "输出 Telegram 友好的纯文本 Markdown，不要使用表格。内容可以偏全面，但保持可读。"
    )

    user_input = {
        "report_title": title,
        "report_date": report_date,
        "items": payload_items,
        "output_format": [
            "标题",
            "今日最重要 5 条",
            "AI 新模型 / 热点",
            "Steam / 主机 / 大厂游戏",
            "Roblox / UGC",
            "爆料 / 传闻待验证",
            "值得继续盯",
        ],
    }

    response = requests.post(
        "https://api.openai.com/v1/responses",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": model,
            "instructions": instructions,
            "input": json.dumps(user_input, ensure_ascii=False),
            "max_output_tokens": max_output_tokens,
            "temperature": 0.2,
            "store": False,
        },
        timeout=90,
    )
    response.raise_for_status()
    data: dict[str, Any] = response.json()
    text = extract_output_text(data)
    if not text:
        raise RuntimeError("OpenAI response did not contain output text")
    return text.strip()


def extract_output_text(data: dict[str, Any]) -> str:
    output_text = data.get("output_text")
    if isinstance(output_text, str):
        return output_text

    parts: list[str] = []
    output = data.get("output")
    if isinstance(output, list):
        for item in output:
            if not isinstance(item, dict):
                continue
            content = item.get("content")
            if not isinstance(content, list):
                continue
            for block in content:
                if isinstance(block, dict) and block.get("type") == "output_text":
                    text = block.get("text")
                    if isinstance(text, str):
                        parts.append(text)
    return "\n".join(parts)


def report_date_string(now: datetime) -> str:
    return now.strftime("%Y-%m-%d")
