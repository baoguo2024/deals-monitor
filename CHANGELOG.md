# Changelog

All notable changes to this project will be documented in this file.

## [0.1.0] - 2026-12-23

### Added
- Zero-dependency Python 3.10+ monitoring engine supporting GitHub upstream repos, RSS/Atom feeds, and custom web page text diffs.
- Clean branch separation: automated data, RSS (`feed.xml`), JSON API (`data/latest_deals.json`), and Live Dashboard (`index.html`) publish exclusively to `gh-pages`, keeping `main` focused on source code.
- Responsive static GitHub Pages dashboard with live category filtering, instant search, and dark/light theme toggle.
- 7 built-in notification channels: Telegram, Discord, ntfy, DingTalk (with HMAC-SHA256 signing), Feishu (with HMAC-SHA256 signing), WeCom, and Generic JSON Webhook.
- Automatic noise filtering for `dependabot` / `renovate` commits and pinned RSS boilerplate entries.
- Multi-version CI matrix (Python 3.10 / 3.11 / 3.12), `pyproject.toml` packaging, bilingual documentation (`README.md` + `README_zh-CN.md`), and community templates.
