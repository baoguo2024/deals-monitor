"""Main CLI & orchestrator for deals-monitor."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.fetchers.appstore_api import check_appstore_watch
from src.fetchers.free_models_api import check_free_models_api
from src.fetchers.github_repos import check_github_repo
from src.fetchers.rss_feeds import check_rss_feed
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
    max_history = int(settings.get("max_history_items", 100))
    max_notify = int(settings.get("max_items_per_notification", 12))

    data_dir = output_dir / "data"
    state_path = data_dir / "state.json"
    history_path = data_dir / "latest_deals.json"
    feed_path = output_dir / "feed.xml"
    html_path = output_dir / "index.html"
    readme_path = output_dir / "README.md"

    state = _load_json(
        state_path,
        {
            "free_models_apis": {},
            "appstore_watches": {},
            "github_repos": {},
            "rss_feeds": {},
            "web_watches": {},
        },
    )
    prev_state_serialized = json.dumps(state, ensure_ascii=False, sort_keys=True)
    history = _load_json(history_path, [])
    prev_history_serialized = json.dumps(history, ensure_ascii=False, sort_keys=True)

    notify_items: list[dict[str, Any]] = []
    history_additions: list[dict[str, Any]] = []
    errors: list[str] = []
    enabled_sources = 0

    for source in config.get("free_models_apis", []):
        if not source.get("enabled", True):
            continue
        enabled_sources += 1
        sid = source["id"]
        try:
            n_items, h_items, new_src_state = check_free_models_api(
                source, state.setdefault("free_models_apis", {}).get(sid), timeout=timeout
            )
            state["free_models_apis"][sid] = new_src_state
            notify_items.extend(n_items)
            history_additions.extend(h_items)
            print(
                f"[models-api] {source['name']}: free={new_src_state.get('free_count', 0)}, "
                f"+{len(n_items)} new, +{len(h_items)} recorded"
            )
        except Exception as exc:
            msg = f"[models-api][error] {source['name']}: {exc}"
            print(msg)
            errors.append(msg)

    for source in config.get("appstore_watches", []):
        if not source.get("enabled", True):
            continue
        enabled_sources += 1
        sid = source["id"]
        try:
            n_items, h_items, new_src_state = check_appstore_watch(
                source, state.setdefault("appstore_watches", {}).get(sid), timeout=timeout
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
            errors.append(msg)

    for source in config.get("github_repos", []):
        if not source.get("enabled", True):
            continue
        enabled_sources += 1
        sid = source["id"]
        try:
            n_items, h_items, new_src_state = check_github_repo(
                source, state.setdefault("github_repos", {}).get(sid), timeout=timeout
            )
            state["github_repos"][sid] = new_src_state
            notify_items.extend(n_items)
            history_additions.extend(h_items)
            print(f"[github] {source['name']}: +{len(n_items)} new, +{len(h_items)} recorded")
        except Exception as exc:
            msg = f"[github][error] {source['name']}: {exc}"
            print(msg)
            errors.append(msg)

    for source in config.get("rss_feeds", []):
        if not source.get("enabled", True):
            continue
        enabled_sources += 1
        sid = source["id"]
        try:
            n_items, h_items, new_src_state = check_rss_feed(
                source, state.setdefault("rss_feeds", {}).get(sid), timeout=timeout
            )
            state["rss_feeds"][sid] = new_src_state
            notify_items.extend(n_items)
            history_additions.extend(h_items)
            print(f"[rss] {source['name']}: +{len(n_items)} new, +{len(h_items)} recorded")
        except Exception as exc:
            msg = f"[rss][error] {source['name']}: {exc}"
            print(msg)
            errors.append(msg)

    for source in config.get("web_watches", []):
        if not source.get("enabled", True):
            continue
        enabled_sources += 1
        sid = source["id"]
        try:
            n_items, h_items, new_src_state = check_web_watch(
                source, state.setdefault("web_watches", {}).get(sid), timeout=timeout
            )
            state["web_watches"][sid] = new_src_state
            notify_items.extend(n_items)
            history_additions.extend(h_items)
            print(f"[web] {source['name']}: +{len(n_items)} changed")
        except Exception as exc:
            msg = f"[web][error] {source['name']}: {exc}"
            print(msg)
            errors.append(msg)

    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    merged_history = _merge_history(history_additions, history, max_items=max_history)
    state_changed = json.dumps(state, ensure_ascii=False, sort_keys=True) != prev_state_serialized
    history_changed = (
        json.dumps(merged_history, ensure_ascii=False, sort_keys=True) != prev_history_serialized
    )

    if dry_run:
        print(
            f"[dry-run] notify_items={len(notify_items)}, total_history={len(merged_history)}, "
            f"state_changed={state_changed}, history_changed={history_changed}, errors={len(errors)}"
        )
        return 0

    if state_changed or not state_path.exists():
        _save_json(state_path, state)

    need_render = (
        force_render
        or history_changed
        or not history_path.exists()
        or not feed_path.exists()
        or not html_path.exists()
    )
    if need_render:
        _save_json(history_path, merged_history)
        write_rss_feed(feed_path, merged_history)
        write_html_dashboard(
            html_path,
            merged_history,
            updated_at=now_iso,
            source_count=enabled_sources,
        )
        update_readme(readme_path, merged_history, updated_at=now_iso)
    else:
        print("[summary] No new deals or state changes; skipping output rewrite.")

    if notify_items and not no_notify:
        dispatch_notifications(notify_items, max_items=max_notify)
    else:
        print(f"[notify] Nothing to push (new={len(notify_items)}, no_notify={no_notify}).")

    if errors:
        print(f"[summary] Completed with {len(errors)} source error(s).")
    else:
        print("[summary] All sources checked cleanly.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="deals-monitor",
        description="Open-source radar for free LLM APIs, cloud free tiers, App Store discounts, and pricing diffs.",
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
