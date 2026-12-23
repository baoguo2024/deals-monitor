# Changelog

All notable changes to this project will be documented in this file.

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
