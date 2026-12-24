<div align="center">

# Deals Monitor

**100% first-party, zero-dependency open-source radar for live `$0` LLM APIs, cloud free tiers, App Store prices & official pricing diffs.**

[![CI](https://github.com/baoguo2024/deals-monitor/actions/workflows/ci.yml/badge.svg)](https://github.com/baoguo2024/deals-monitor/actions/workflows/ci.yml)
[![Monitor](https://github.com/baoguo2024/deals-monitor/actions/workflows/monitor.yml/badge.svg)](https://github.com/baoguo2024/deals-monitor/actions/workflows/monitor.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](./LICENSE)

**[Live Dashboard](https://baoguo2024.github.io/deals-monitor/)** ·
**[Free Models JSON](https://baoguo2024.github.io/deals-monitor/data/free_models.json)** ·
**[RSS Feed](https://baoguo2024.github.io/deals-monitor/feed.xml)** ·
**[JSON API](https://baoguo2024.github.io/deals-monitor/data/latest_deals.json)** ·
**[简体中文文档](./README_zh-CN.md)**

</div>

---

## Why Deals Monitor?

Developers and indie builders constantly track free LLM API tiers, cloud free quotas, App Store discounts, and AI subscription pricing changes across dozens of repositories and pages.

**Deals Monitor** runs completely serverless on **GitHub Actions** using only the **Python standard library** (`0` third-party dependencies):

- **100% Official First-Party Coverage (35 Verified Live Sources — Zero Second-Hand Lists)**
  - **Live `$0` Free LLM Model APIs (2)**: Direct official APIs from **OpenRouter** and **OpenCode Go** with an instant 1-click **Copy Model ID** grid on the Live Dashboard (`data/free_models.json`).
  - **Official AI, Cloud, DB & OSS-Perk Pricing Diffs (28)**: Google Gemini / AI Ultra / AI Studio, OpenAI Codex & OSS Fund, Anthropic Claude, DeepSeek, Groq, Mistral, xAI, OpenCode Go, Cloudflare Workers / R2 / D1, Oracle Cloud Always Free, Vercel, Netlify, Render, Fly.io, Supabase, Neon, Turso, Upstash, Resend, JetBrains OSS, and GitHub.
  - **Official First-Party RSS Feeds (3)**: OpenAI Official News, GitHub Changelog, Hugging Face Blog (with keyword noise filtering).
  - **Apple Official iTunes Lookup API (2)**: Direct US & CN App Store price tracking with instant price-drop / freebie alerts.
  - **Optional Private Social Feeds (`PRIVATE_RSS_FEEDS_JSON`) + Public Telegram Channels**: Monitor official X/Twitter accounts via your own self-hosted RSSHub (`docker/rsshub/docker-compose.yml`) without leaking private URLs or alerts onto public `gh-pages`.
  - **Live Dashboard + Health Telemetry**: Auto-publishes `index.html`, `feed.xml`, `data/free_models.json`, `data/latest_deals.json`, and `data/health.json` to `gh-pages` — keeping `main` 100% pure source code.
- **7 Notification Channels Out of the Box**
  - Global: **Telegram**, **Discord**, **ntfy**, **Generic JSON Webhook** (for n8n / Make / custom bots)
  - China: **DingTalk (钉钉)**, **Feishu (飞书)**, **WeCom (企业微信)**
- **Zero Cost & Zero Maintenance**
  - Runs every 30 minutes on public GitHub Actions (free unlimited minutes) and skips no-op commits when nothing changed.

---

## Architecture

```text
config/sources.json (main branch)
        │
        ▼
GitHub Actions (every 30 min, Python 3.12 stdlib)
  ├── GitHub Repo Fetcher  ──► Free LLM API & Cloud Free Tier repos
  ├── RSS / Atom Fetcher   ──► App Store discounts & custom RSS/RSSHub feeds
  └── Web Diff Watcher     ──► Official pricing & promo pages
        │
        ├──► Push alerts to Telegram / Discord / ntfy / DingTalk / Feishu / WeCom / Webhook
        └──► Publish to `gh-pages` branch (keeps `main` clean)
               ├── index.html             (Live Dashboard)
               ├── feed.xml               (Aggregated RSS 2.0)
               └── data/latest_deals.json (Public JSON API)
```

---

## Quick Start (Fork & Run in 2 Minutes)

1. **Fork** this repository.
2. Enable **GitHub Pages** in your fork:
   - Go to **Settings → Pages → Build and deployment → Source: Deploy from a branch** → select **`gh-pages`** / **`/ (root)`**.
3. Configure any notification channel(s) you want under **Settings → Secrets and variables → Actions**:

| Channel | Required Secret(s) | Optional Secret(s) |
| :--- | :--- | :--- |
| **Telegram** | `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | — |
| **Discord** | `DISCORD_WEBHOOK` | — |
| **ntfy** | `NTFY_TOPIC` | `NTFY_SERVER` (default `https://ntfy.sh`), `NTFY_TOKEN` |
| **DingTalk (钉钉)** | `DINGTALK_WEBHOOK` | `DINGTALK_SECRET` (HMAC-SHA256 signing) |
| **Feishu (飞书)** | `FEISHU_WEBHOOK` | `FEISHU_SECRET` (HMAC-SHA256 signing) |
| **WeCom (企业微信)** | `WECOM_WEBHOOK` | — |
| **Generic Webhook** | `GENERIC_WEBHOOK` | — |

4. **Test your webhook**: Go to **Actions → Deals Monitor → Run workflow**, check **`test_notify`**, and run.

> **Security Note**: Never commit webhook URLs or tokens into `config/sources.json` in a public repository. Always store them in GitHub Actions Secrets.

---

## Customize Sources

Edit [`config/sources.json`](./config/sources.json) to add or disable any source:

```json
{
  "id": "web-custom-pricing",
  "name": "Example AI Pricing",
  "category": "Web Pricing Watch",
  "url": "https://example.com/pricing",
  "enabled": true,
  "focus_regex": "",
  "ignore_patterns": []
}
```

First-time runs establish a clean baseline without spamming your notification channels; subsequent runs alert only on genuine new items or page diffs.

---

## Local CLI Usage

Requires Python 3.10+ (no `pip install` dependencies needed):

```bash
# Run unit tests
python -m unittest discover -s tests -v

# Dry run (fetch only, no file writes or notifications)
python -m src.monitor --dry-run

# Generate local dashboard & RSS into ./_site without pushing notifications
python -m src.monitor --output-dir _site --no-notify

# Optional: install as CLI tool
pip install -e .
deals-monitor --help
```

---

## Roadmap

- [x] `v0.1.0`: Zero-dependency core engine, `gh-pages` branch separation, static Live Dashboard, RSS/JSON outputs, 7 notification channels, CI workflow
- [x] `v0.2.0`: First-party OpenRouter & OpenCode Go free-model API watchers, direct Apple iTunes Lookup price tracker, official pricing/changelog/RSS sources
- [x] `v0.3.0`: 100% official first-party default config (35 live sources), Live `$0` Free Models Quick-Copy dashboard section, source health telemetry (`health.json`), private social RSS secret (`PRIVATE_RSS_FEEDS_JSON`) + RSSHub Docker guide, public Telegram channel fetcher
- [ ] `v0.4.0`: Optional AI noise-reduction & deal summarizer (OpenAI-compatible APIs) + PyPI CLI package + MCP server mode for coding agents (OpenCode / Claude Code / Codex)

---

## Contributing

Contributions, new free-resource sources, and bug reports are welcome! Please read [CONTRIBUTING.md](./CONTRIBUTING.md) first.

## License

[MIT](./LICENSE)
