"""Main CLI & orchestrator for deals-monitor."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.fetchers.appstore_api import check_appstore_watch
from src.fetchers.free_models_api import check_free_models_api
from src.fetchers.github_repos import check_github_repo
from src.fetchers.rss_feeds import check_rss_feed
from src.fetchers.telegram_channels import check_telegram_channel
from src.fetchers.web_watch import check_web_watch
from src.notifiers import DEFAULT_DASHBOARD_URL, dispatch_notifications
from src.renderer import update_readme, write_html_dashboard, write_rss_feed

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = ROOT_DIR / "config" / "sources.json"


def _load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def _save_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _merge_history(
    new_items: list[dict[str, Any]],
    existing_items: list[dict[str, Any]],
    max_items: int,
) -> list[dict[str, Any]]:
    merged: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for item in new_items + existing_items:
        item_id = item.get("id")
        if not item_id or item_id in seen_ids:
            continue
        seen_ids.add(item_id)
        merged.append(item)
        if len(merged) >= max_items:
            break
    merged.sort(key=lambda x: x.get("published_at") or "", reverse=True)
    return merged[:max_items]


def _load_private_rss_feeds() -> list[dict[str, Any]]:
    """Optionally load private RSS feeds (e.g. self-hosted RSSHub for X) from env secret."""
    raw = os.environ.get("PRIVATE_RSS_FEEDS_JSON", "").strip()
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, list):
            return [item for item in parsed if isinstance(item, dict) and item.get("url")]
    except Exception as exc:
        print(f"[private-rss][error] Invalid PRIVATE_RSS_FEEDS_JSON: {exc}")
    return []


def run_monitor(
    config_path: Path = DEFAULT_CONFIG_PATH,
    output_dir: Path = ROOT_DIR,
    dry_run: bool = False,
    no_notify: bool = False,
    test_notify: bool = False,
    force_render: bool = False,
) -> int:
    if test_notify:
        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        sample = [
            {
                "id": f"test:{now_iso}",
                "source_id": "test",
                "source_name": "deals-monitor",
                "category": "System Test",
                "origin": "first-party",
                "title": "Notification channel test succeeded",
                "url": DEFAULT_DASHBOARD_URL,
                "summary": f"Test notification triggered from deals-monitor at UTC {now_iso}.",
                "published_at": now_iso,
            }
        ]
        channels = dispatch_notifications(sample, title="Deals Monitor — Notification Test")
        if not channels:
            print(
                "[test-notify] No notification secrets configured "
                "(TELEGRAM_BOT_TOKEN+TELEGRAM_CHAT_ID, DISCORD_WEBHOOK, NTFY_TOPIC, "
                "DINGTALK_WEBHOOK, FEISHU_WEBHOOK, WECOM_WEBHOOK, or GENERIC_WEBHOOK)."
            )
            return 1
        print(f"[test-notify] Sent test notification to: {', '.join(channels)}")
        return 0

    config = _load_json(config_path, {})
    settings = config.get("settings", {})
    timeout = int(settings.get("request_timeout_sec", 20))
    max_history = int(settings.get("max_history_items", 150))
    max_notify = int(settings.get("max_items_per_notification", 12))

    data_dir = output_dir / "data"
    state_path = data_dir / "state.json"
    history_path = data_dir / "latest_deals.json"
    free_models_path = data_dir / "free_models.json"
    health_path = data_dir / "health.json"
    feed_path = output_dir / "feed.xml"
    html_path = output_dir / "index.html"
    readme_path = output_dir / "README.md"

    default_state = {
        "free_models_apis": {},
        "appstore_watches": {},
        "github_repos": {},
        "rss_feeds": {},
        "telegram_channels": {},
        "web_watches": {},
        "private_rss_hashes": {},
    }
    state = _load_json(state_path, default_state)
    for k, v in default_state.items():
        state.setdefault(k, dict(v))
    prev_state_serialized = json.dumps(state, ensure_ascii=False, sort_keys=True)

    history = _load_json(history_path, [])
    prev_history_serialized = json.dumps(history, ensure_ascii=False, sort_keys=True)
    prev_free_models = _load_json(free_models_path, [])
    prev_free_models_serialized = json.dumps(prev_free_models, ensure_ascii=False, sort_keys=True)

    notify_items: list[dict[str, Any]] = []
    history_additions: list[dict[str, Any]] = []
    live_free_models: list[dict[str, Any]] = []
    failed_sources: list[dict[str, str]] = []
    enabled_sources = 0

    # 1. First-party free LLM models JSON APIs
    for source in config.get("free_models_apis", []):
        if not source.get("enabled", True):
            continue
        enabled_sources += 1
        sid = source["id"]
        try:
            n_items, h_items, new_src_state, live_models = check_free_models_api(
                source, state["free_models_apis"].get(sid), timeout=timeout
            )
            state["free_models_apis"][sid] = new_src_state
            notify_items.extend(n_items)
            history_additions.extend(h_items)
            live_free_models.extend(live_models)
            print(
                f"[models-api] {source['name']}: free={new_src_state.get('free_count', 0)}, "
                f"+{len(n_items)} new, +{len(h_items)} recorded"
            )
        except Exception as exc:
            msg = f"[models-api][error] {source['name']}: {exc}"
            print(msg)
            failed_sources.append({"id": sid, "name": source["name"], "error": str(exc)[:160]})

    # 2. First-party Apple App Store Lookup API watches
    for source in config.get("appstore_watches", []):
        if not source.get("enabled", True):
            continue
        enabled_sources += 1
        sid = source["id"]
        try:
            n_items, h_items, new_src_state = check_appstore_watch(
                source, state["appstore_watches"].get(sid), timeout=timeout
            )
            state["appstore_watches"][sid] = new_src_state
            notify_items.extend(n_items)
            history_additions.extend(h_items)
            print(
                f"[appstore-api] {source['name']}: tracked={len(new_src_state.get('prices', {}))}, "
                f"+{len(n_items)} price drops"
            )
        except Exception as exc:
            msg = f"[appstore-api][error] {source['name']}: {exc}"
            print(msg)
            failed_sources.append({"id": sid, "name": source["name"], "error": str(exc)[:160]})

    # 3. GitHub repos (optional)
    for source in config.get("github_repos", []):
        if not source.get("enabled", True):
            continue
        enabled_sources += 1
        sid = source["id"]
        try:
            n_items, h_items, new_src_state = check_github_repo(
                source, state["github_repos"].get(sid), timeout=timeout
            )
            state["github_repos"][sid] = new_src_state
            notify_items.extend(n_items)
            history_additions.extend(h_items)
            print(f"[github] {source['name']}: +{len(n_items)} new, +{len(h_items)} recorded")
        except Exception as exc:
            msg = f"[github][error] {source['name']}: {exc}"
            print(msg)
            failed_sources.append({"id": sid, "name": source["name"], "error": str(exc)[:160]})

    # 4. Official RSS / Atom feeds
    for source in config.get("rss_feeds", []):
        if not source.get("enabled", True):
            continue
        enabled_sources += 1
        sid = source["id"]
        try:
            n_items, h_items, new_src_state = check_rss_feed(
                source, state["rss_feeds"].get(sid), timeout=timeout
            )
            state["rss_feeds"][sid] = new_src_state
            notify_items.extend(n_items)
            history_additions.extend(h_items)
            print(f"[rss] {source['name']}: +{len(n_items)} new, +{len(h_items)} recorded")
        except Exception as exc:
            msg = f"[rss][error] {source['name']}: {exc}"
            print(msg)
            failed_sources.append({"id": sid, "name": source["name"], "error": str(exc)[:160]})

    # 5. Public Telegram channels (zero-auth)
    for source in config.get("telegram_channels", []):
        if not source.get("enabled", True):
            continue
        enabled_sources += 1
        sid = source["id"]
        try:
            n_items, h_items, new_src_state = check_telegram_channel(
                source, state["telegram_channels"].get(sid), timeout=timeout
            )
            state["telegram_channels"][sid] = new_src_state
            notify_items.extend(n_items)
            history_additions.extend(h_items)
            print(f"[telegram] {source['name']}: +{len(n_items)} new, +{len(h_items)} recorded")
        except Exception as exc:
            msg = f"[telegram][error] {source['name']}: {exc}"
            print(msg)
            failed_sources.append({"id": sid, "name": source["name"], "error": str(exc)[:160]})

    # 6. Official web page pricing / policy diff watches
    for source in config.get("web_watches", []):
        if not source.get("enabled", True):
            continue
        enabled_sources += 1
        sid = source["id"]
        try:
            n_items, h_items, new_src_state = check_web_watch(
                source, state["web_watches"].get(sid), timeout=timeout
            )
            state["web_watches"][sid] = new_src_state
            notify_items.extend(n_items)
            history_additions.extend(h_items)
            print(f"[web] {source['name']}: +{len(n_items)} changed")
        except Exception as exc:
            msg = f"[web][error] {source['name']}: {exc}"
            print(msg)
            failed_sources.append({"id": sid, "name": source["name"], "error": str(exc)[:160]})

    # 7. Private RSS feeds from Secret (never published to public dashboard/RSS/state URLs)
    for idx, psrc in enumerate(_load_private_rss_feeds()):
        raw_id = str(psrc.get("id") or f"private-{idx}")
        hashed_key = hashlib.sha256(raw_id.encode("utf-8")).hexdigest()[:16]
        psrc_norm = {
            "id": f"priv-{hashed_key}",
            "name": psrc.get("name", "Private Feed"),
            "category": psrc.get("category", "Official Social"),
            "origin": "first-party",
            "url": psrc["url"],
            "max_entries": int(psrc.get("max_entries", 10)),
            "include_keywords": psrc.get("include_keywords") or [],
            "exclude_keywords": psrc.get("exclude_keywords") or [],
        }
        try:
            prev_hashes = state["private_rss_hashes"].get(hashed_key, [])
            n_items, _, new_src_state = check_rss_feed(
                psrc_norm, {"seen_ids": prev_hashes} if prev_hashes else None, timeout=timeout
            )
            # Store hashed entry IDs so private feed URLs/IDs never leak into gh-pages state.json.
            hashed_seen = [
                hashlib.sha256(str(eid).encode("utf-8")).hexdigest()[:16]
                for eid in new_src_state.get("seen_ids", [])
            ]
            state["private_rss_hashes"][hashed_key] = hashed_seen[:200]
            # Only push private feed items to webhooks; never publish to public history/HTML.
            notify_items.extend(n_items)
            print(f"[private-rss] {psrc_norm['name']}: +{len(n_items)} new (notify only)")
        except Exception as exc:
            print(f"[private-rss][error] {psrc_norm['name']}: {exc}")

    active_source_ids = {
        s["id"]
        for sec in (
            "free_models_apis",
            "appstore_watches",
            "github_repos",
            "rss_feeds",
            "telegram_channels",
            "web_watches",
        )
        for s in config.get(sec, [])
        if s.get("enabled", True)
    }
    pruned_history = [item for item in history if item.get("source_id") in active_source_ids]
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    merged_history = _merge_history(history_additions, pruned_history, max_items=max_history)
    if not live_free_models and prev_free_models:
        live_free_models = prev_free_models

    health = {
        "total_sources": enabled_sources,
        "ok_sources": enabled_sources - len(failed_sources),
        "failed_count": len(failed_sources),
        "failed_sources": failed_sources,
        "checked_at": now_iso,
    }

    state_changed = json.dumps(state, ensure_ascii=False, sort_keys=True) != prev_state_serialized
    history_changed = (
        json.dumps(merged_history, ensure_ascii=False, sort_keys=True) != prev_history_serialized
    )
    free_models_changed = (
        json.dumps(live_free_models, ensure_ascii=False, sort_keys=True)
        != prev_free_models_serialized
    )

    if dry_run:
        print(
            f"[dry-run] notify_items={len(notify_items)}, total_history={len(merged_history)}, "
            f"live_free_models={len(live_free_models)}, ok={health['ok_sources']}/{health['total_sources']}"
        )
        return 0

    if state_changed or not state_path.exists():
        _save_json(state_path, state)

    need_render = (
        force_render
        or history_changed
        or free_models_changed
        or not history_path.exists()
        or not free_models_path.exists()
        or not health_path.exists()
        or not feed_path.exists()
        or not html_path.exists()
    )
    if need_render:
        _save_json(history_path, merged_history)
        _save_json(free_models_path, live_free_models)
        _save_json(health_path, health)
        write_rss_feed(feed_path, merged_history)
        write_html_dashboard(
            html_path,
            merged_history,
            updated_at=now_iso,
            source_count=enabled_sources,
            free_models=live_free_models,
            health=health,
        )
        update_readme(readme_path, merged_history, updated_at=now_iso)
    else:
        print("[summary] No new deals, free models, or state changes; skipping output rewrite.")

    if notify_items and not no_notify:
        dispatch_notifications(notify_items, max_items=max_notify)
    else:
        print(f"[notify] Nothing to push (new={len(notify_items)}, no_notify={no_notify}).")

    if failed_sources:
        print(
            f"[summary] Completed with {len(failed_sources)} source error(s) "
            f"({health['ok_sources']}/{health['total_sources']} OK)."
        )
    else:
        print(f"[summary] All {enabled_sources} sources checked cleanly.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="deals-monitor",
        description="100% first-party open-source radar for free LLM APIs, cloud free tiers, App Store prices, and official pricing diffs.",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=DEFAULT_CONFIG_PATH,
        help="Path to sources JSON config file",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=ROOT_DIR,
        help="Directory where state, JSON API, RSS feed, and HTML dashboard are written",
    )
    parser.add_argument("--dry-run", action="store_true", help="Fetch without writing files or pushing notifications")
    parser.add_argument("--no-notify", action="store_true", help="Write outputs without sending notifications")
    parser.add_argument("--test-notify", action="store_true", help="Send a test alert to configured channels")
    parser.add_argument("--force-render", action="store_true", help="Always regenerate HTML dashboard and RSS feed")
    args = parser.parse_args()
    return run_monitor(
        config_path=args.config,
        output_dir=args.output_dir,
        dry_run=args.dry_run,
        no_notify=args.no_notify,
        test_notify=args.test_notify,
        force_render=args.force_render,
    )


if __name__ == "__main__":
    sys.exit(main())
