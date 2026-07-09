# Codex 自动化任务提示词

这个提示词用于 Codex 自动化。它不需要 `OPENAI_API_KEY`；AI 分析由运行该自动化的 Codex 完成。

```text
在当前仓库的 twitter_intel 目录中执行每日 Twitter/X 情报流程。

步骤：
1. 进入 twitter_intel。
2. 运行 `../.venv/bin/python scripts/run_daily_digest.py --no-ai --no-push`，只采集 Twitter/X 候选信息，不调用 OpenAI，不推送 Telegram。
3. 读取 `runs/latest_run.json`，找到 `selected_new_items_path`。
4. 读取 `selected_new_items_path` 中的候选 tweets JSON。只使用这个 JSON 里的内容做分析，不要编造外部事实。
5. 用中文生成 Telegram 友好的 Markdown 日报，写入本次 `run_dir` 下的 `codex_digest.md`。日报要偏全面，不只写最确定的消息。
6. 日报结构必须包含：
   - 标题：AI 与游戏情报日报｜YYYY-MM-DD
   - 今日最重要 5 条
   - AI 新模型 / 热点
   - Steam / 主机 / 大厂游戏
   - Roblox / UGC
   - 爆料 / 传闻待验证
   - 值得继续盯
7. 每条信息必须保留来源 URL，并标明可信度：官方确认 / 平台信号 / 数据库信号 / 媒体报道 / 爆料待验证 / 搜索发现待验证。
8. 爆料、传闻、数据挖掘和可能不准确的信息也要保留，只要它来自配置中的爆料源、数据库信号或搜索结果，并且与 AI 新模型、新游戏、Steam、Roblox、主机平台有关。不要把待验证内容写成事实。
9. 如果同一事件有多条推文，合并成一条，并列出最有价值的来源 URL。
10. 如果 `selected_count` 为 0，生成一条简短日报说明今天没有筛到新的高分信息。
11. 运行 `../.venv/bin/python scripts/send_digest.py <codex_digest.md 的路径>` 发送 Telegram。
12. 最后在自动化日志里简要报告采集数量、候选数量、发送文件路径、是否有 collection errors。
```
