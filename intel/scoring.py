from __future__ import annotations

import math

from .models import IntelItem


GROUP_CREDIBILITY = {
    "official": "官方确认",
    "platform": "平台信号",
    "benchmark": "榜单/评测信号",
    "model_watch": "模型观察信号",
    "open_model": "开源模型信号",
    "product": "产品信号",
    "infra": "基础设施信号",
    "database": "数据库信号",
    "reporting": "媒体报道",
    "news": "媒体/新闻",
    "analysis": "分析观点",
    "cn": "中文社区信号",
    "leaks": "爆料待验证",
    "datamine": "数据挖掘待验证",
    "community_news": "社区消息待验证",
    "deals_news": "商店/上架信号",
    "search": "搜索发现待验证",
}


def score_item(item: IntelItem, keywords_by_category: dict[str, list[str]]) -> IntelItem:
    text = item.text.lower()
    category_keywords = keywords_by_category.get(item.category, [])
    if item.category == "roblox":
        category_keywords = category_keywords + keywords_by_category.get("games", [])

    matched: list[str] = []
    keyword_score = 0.0
    for keyword in category_keywords:
        if keyword.lower() in text:
            matched.append(keyword)
            keyword_score += 1.7

    engagement_score = (
        math.log1p(item.favorite_count) * 1.15
        + math.log1p(item.retweet_count) * 1.6
        + math.log1p(item.quote_count) * 1.5
        + math.log1p(item.reply_count) * 0.9
    )

    source_bonus = 0.0
    if item.source_group in {"official", "database", "benchmark", "open_model", "model_watch", "platform"}:
        source_bonus += 2.0
    if item.source_group in {"leaks", "datamine", "community_news"}:
        source_bonus += 0.5

    item.matched_keywords = matched[:12]
    item.credibility = GROUP_CREDIBILITY.get(item.source_group, "待验证")
    item.score = round(item.source_weight + keyword_score + engagement_score + source_bonus, 2)
    return item
