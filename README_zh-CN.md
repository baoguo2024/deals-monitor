# Deals Monitor

> [English README](./README.md) · [在线看板 (Live Demo)](https://baoguo2024.github.io/deals-monitor/) · [聚合 RSS](https://baoguo2024.github.io/deals-monitor/feed.xml) · [JSON 接口](https://baoguo2024.github.io/deals-monitor/data/latest_deals.json)

基于 **GitHub Actions（公开仓库免费无限额度）** 运行的零依赖开源监控雷达，专注于自动追踪 **免费 LLM API 额度、云服务免费资源、App Store 限免降价、以及自定义定价/优惠网页变化**。

## 核心特性

- **17 个一手官方直抓源 + 7 个开源社区兜底源**：
  - **一手免费大模型 API 直抓**：直连 OpenRouter、OpenCode Go 官方 Models API，上新 `$0` 免费模型第一时间发现；
  - **苹果官方 iTunes API 直查**：直接向苹果官方接口查美区/国区 App 实时价格，降价或限免立刻告警；
  - **各大 AI 与云厂商官方定价/更新日志直抓**：覆盖 Google Gemini、OpenAI Codex / OSS、Anthropic Claude、DeepSeek、Cloudflare Workers、GitHub Changelog、Hugging Face Blog；
  - **开源情报库兜底**：同步追踪 `awesome-free-llm-apis`、`free-llm-api-hub`、`free-for-dev` 等高星开源清单。
- **零第三方依赖**：纯 Python 3.10+ 标准库实现，启动快、免维护。
- **代码与数据分支彻底隔离**：主分支 `main` 仅保存干净的源代码与配置，自动抓取的数据、RSS 与网页看板统一发布在 `gh-pages` 分支，**无变动时不产生空提交**。
- **内置在线静态看板**：自动生成支持搜索、分类筛选、`First-Party` 一手来源徽章、深浅色切换的 GitHub Pages 网页看板。
- **7 大推送渠道开箱即用**：
  - 国内：**钉钉（支持加签）**、**飞书（支持签名校验）**、**企业微信**
  - 海外/通用：**Telegram**、**Discord**、**ntfy**、**通用 JSON Webhook**（可直接对接 n8n / Make）
- **默认每 30 分钟自动巡检一次**，首次新增源自动建立基线，避免初始化刷屏。

---

## 快速配置推送（2 分钟上手）

由于本仓库为**公开仓库**，**切勿将 Webhook 地址或密钥写进代码文件**。请打开仓库：

**`Settings` → `Secrets and variables` → `Actions` → `New repository secret`**

按需添加任意一个或多个 Secret（配哪个就推哪个）：

| 渠道 | 必填 Secret | 可选 Secret | 说明 |
| :--- | :--- | :--- | :--- |
| **钉钉群机器人** | `DINGTALK_WEBHOOK` | `DINGTALK_SECRET` | 群设置 → 机器人 → 自定义；开启加签时填 `SEC...` |
| **飞书群机器人** | `FEISHU_WEBHOOK` | `FEISHU_SECRET` | 群设置 → 群机器人 → 自定义机器人；开启签名校验时填密钥 |
| **企业微信群机器人** | `WECOM_WEBHOOK` | — | 群设置 → 群机器人 → 添加机器人 |
| **Telegram** | `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | — | 通过 `@BotFather` 创建机器人 |
| **Discord** | `DISCORD_WEBHOOK` | — | 频道设置 → 整合 → Webhook |
| **ntfy** | `NTFY_TOPIC` | `NTFY_SERVER`, `NTFY_TOKEN` | 手机安装 ntfy App 订阅同名主题即可 |
| **通用 Webhook** | `GENERIC_WEBHOOK` | — | POST 标准 JSON，适合接 n8n / 自建服务 |

### 一键验证推送
配置好 Secret 后，进入仓库 **`Actions` → `Deals Monitor` → `Run workflow`**，勾选 **`test_notify`** 并运行，即可收到测试推送。

---

## 如何自定义监控源

直接编辑 [`config/sources.json`](./config/sources.json) 并提交到 `main` 分支：

- `github_repos`：追踪任意开源免费资源仓库的新提交与新增链接（自动过滤 `dependabot` / `renovate` 噪音）。
- `rss_feeds`：追踪任意 RSS 2.0 / Atom 源（如 App Store 限免、官方博客、自建 RSSHub），支持 `include_keywords` / `exclude_keywords`。
- `web_watches`：追踪任意网页文本变动并输出 Diff 摘要，支持 `focus_regex` 与 `ignore_patterns`。

---

## 本地运行与测试

```bash
# 运行单元测试
python -m unittest discover -s tests -v

# 本地试跑（不写文件、不发推送）
python -m src.monitor --dry-run

# 本地生成看板和 RSS 到 ./_site 目录
python -m src.monitor --output-dir _site --no-notify
```

## 开源协议

[MIT](./LICENSE)
