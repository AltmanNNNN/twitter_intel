# Twitter Intel Daily Digest

这个目录实现一个基于 Twitter/X 信息源的每日情报系统：

1. 通过 6551 `opentwitter-mcp` 同源 REST API 拉取账号推文和关键词搜索结果。
2. 用 SQLite 对 tweet 去重。
3. 用规则对 AI 新模型、Steam/主机新游戏、Roblox 相关信息打分。
4. 生成中文摘要：可以用 OpenAI Responses API，也可以交给本地 Codex 自动化完成。
5. 通过 Telegram Bot 推送。

参考能力边界：

- `opentwitter-mcp` 使用 `https://ai.6551.io/open/twitter_*` 端点，需要 `TWITTER_TOKEN`。
- Telegram Bot API 使用 `sendMessage`。
- OpenAI 摘要使用 Responses API。Codex 自动化模式不需要 `OPENAI_API_KEY`。

## 目录

```text
twitter_intel/
  config/
    settings.json
    sources.json
  data/
    intel.sqlite
  intel/
    ...
  scripts/
    run_daily_digest.py
    send_digest.py
  runs/
  SOURCES.md
  .env.example
  requirements.txt
  cron.example
```

## 安装

在仓库根目录执行：

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r twitter_intel/requirements.txt
```

## 配置密钥

```bash
cp twitter_intel/.env.example twitter_intel/.env
```

然后填写：

```text
TWITTER_TOKEN=6551 token
OPENAI_API_KEY=OpenAI API key # 仅 OpenAI 摘要模式需要
TELEGRAM_BOT_TOKEN=Telegram bot token
TELEGRAM_CHAT_ID=Telegram chat id # 可选；不填时会从 getUpdates 自动取最近对话
```

`TWITTER_TOKEN` 从 `https://6551.io/mcp` 获取。

也可以用交互式脚本写入本机 `.env`，输入内容不会显示在终端：

```bash
cd twitter_intel
../.venv/bin/python scripts/setup_env.py
```

Telegram 获取方式：

1. 找 `@BotFather` 创建 bot，拿到 `TELEGRAM_BOT_TOKEN`。
2. 给 bot 发一条消息。
3. 如果不想手动配置 `TELEGRAM_CHAT_ID`，到这里就够了；脚本会自动从 `getUpdates` 取最近对话。
4. 如果要固定推送到某个私聊、群或频道，再手动配置 `TELEGRAM_CHAT_ID`。

如果 `getUpdates` 返回空的 `result: []`，可以用本地脚本等待消息并打印 chat id：

```bash
cd twitter_intel
../.venv/bin/python scripts/discover_telegram_chat.py
```

## 试运行

只验证配置，不访问网络：

```bash
cd twitter_intel
../.venv/bin/python scripts/run_daily_digest.py --dry-run
```

采集并生成摘要，但不推 Telegram：

```bash
cd twitter_intel
../.venv/bin/python scripts/run_daily_digest.py --no-push
```

完整运行并推送 Telegram：

```bash
cd twitter_intel
../.venv/bin/python scripts/run_daily_digest.py
```

不用 OpenAI，仅用规则摘要：

```bash
cd twitter_intel
../.venv/bin/python scripts/run_daily_digest.py --no-ai --no-push
```

## Codex 自动化模式

如果希望“AI 分析”由本地 Codex 完成，不使用 `OPENAI_API_KEY`，流程是：

```bash
cd twitter_intel
../.venv/bin/python scripts/run_daily_digest.py --no-ai --no-push
```

这一步只采集 Twitter/X、去重、打分，并写出：

```text
runs/latest_run.json
runs/YYYYMMDD_HHMMSS/selected_new_items.json
```

然后让 Codex 自动化读取 `selected_new_items.json`，用 Codex 自己生成日报 Markdown，最后调用：

```bash
../.venv/bin/python scripts/send_digest.py runs/YYYYMMDD_HHMMSS/codex_digest.md
```

可直接使用的自动化提示词在：

```text
CODEX_AUTOMATION_PROMPT.md
```

默认采集最近 72 小时的推文。日报会保留爆料、传闻和数据挖掘信息，但会明确标注为待验证。

## 定时运行

`cron.example` 给了北京时间每天 09:00 的示例。

更推荐先手动运行一次 `--no-push`，确认内容质量和账号清单，再打开每日推送。

## 调整信息源

编辑：

```text
config/sources.json
```

可以增删账号、修改权重、修改搜索关键词。

评分原则：

- 官方、数据库、榜单源权重高。
- 爆料源会保留，但摘要里必须标为“待验证”。
- 二手搬运内容如果没有明确来源，会被规则压低。
