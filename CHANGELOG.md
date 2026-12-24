# Changelog

All notable changes to this project will be documented in this file.

## [0.3.0] - 2026-12-24

### Added
- **100% Official First-Party Default Sources (35 Live Sources)**: Removed all third-party community lists from the default config and expanded official pricing/free-tier/perk coverage to 35 verified official endpoints (OpenRouter, OpenCode Go, Google Gemini, OpenAI, Anthropic, DeepSeek, Groq, Mistral, xAI, Cloudflare Workers/R2/D1, Oracle Cloud Always Free, Vercel, Netlify, Render, Fly.io, Supabase, Neon, Turso, Upstash, Resend, JetBrains OSS, GitHub, Hugging Face, and Apple App Store US/CN).
- **Live `$0` Free LLM Models Quick-Copy Section**: Automatically publishes `data/free_models.json` and renders an interactive 1-click **Copy ID** card grid at the top of the GitHub Pages dashboard.
- **Automated Source Health Telemetry**: Exports `data/health.json` and displays real-time `OK / Total` source health right on the dashboard.
- **Private Social / Custom RSS Secret Support (`PRIVATE_RSS_FEEDS_JSON`)**: Monitor official X/Twitter accounts via a self-hosted RSSHub (`docker/rsshub/docker-compose.yml` included) — private feeds notify your webhooks only and never leak URLs or items onto public `gh-pages`.
- **Zero-Auth Public Telegram Channel Fetcher** (`src/fetchers/telegram_channels.py`).
- Upgraded GitHub Actions workflows to `actions/checkout@v7` and `actions/setup-python@v7` (clean Node 24 runtime, zero deprecation warnings).

## [0.2.0] - 2026-12-23

### Added
- **First-party Free LLM Model API Watcher** (`src/fetchers/free_models_api.py`): Directly queries OpenRouter (`/api/v1/models`) and OpenCode Go (`/inference/go/v1/models`) official APIs to detect newly added `$0` free models with zero intermediary lag.
- **First-party Apple App Store Official Price Watcher** (`src/fetchers/appstore_api.py`): Directly queries Apple's iTunes Lookup API (`itunes.apple.com/lookup`) across regions (US / CN) and alerts immediately on price drops or limited-time freebies.
- **Expanded Official First-Party Pricing, Changelog & RSS Sources**: Added official pricing/changelog monitors for Google Gemini API, OpenAI Codex & OpenAI News, OpenAI Codex for Open Source, Anthropic Claude API, DeepSeek API, Cloudflare Workers, GitHub Changelog, and Hugging Face Blog (17 first-party sources total).
- **`First-Party` Origin Badges** on the Live Web Dashboard so users can distinguish direct official sources from community-curated lists at a glance.

## [0.1.0] - 2026-12-23

### Added
- Zero-dependency Python 3.10+ monitoring engine supporting GitHub upstream repos, RSS/Atom feeds, and custom web page text diffs.
- Clean branch separation: automated data, RSS (`feed.xml`), JSON API (`data/latest_deals.json`), and Live Dashboard (`index.html`) publish exclusively to `gh-pages`, keeping `main` focused on source code.
- Responsive static GitHub Pages dashboard with live category filtering, instant search, and dark/light theme toggle.
- 7 built-in notification channels: Telegram, Discord, ntfy, DingTalk (with HMAC-SHA256 signing), Feishu (with HMAC-SHA256 signing), WeCom, and Generic JSON Webhook.
- Automatic noise filtering for `dependabot` / `renovate` commits and pinned RSS boilerplate entries.
- Multi-version CI matrix (Python 3.10 / 3.11 / 3.12), `pyproject.toml` packaging, bilingual documentation (`README.md` + `README_zh-CN.md`), and community templates.
