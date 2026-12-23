"""Main orchestrator for deals-monitor."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.fetchers.github_repos import check_github_repo
from src.fetchers.rss_feeds import check_rss_feed
from src.fetchers.web_watch import check_web_watch
from src.notifiers import dispatch_notifications
from src.renderer import update_readme, write_rss_feed

ROOT_DIR = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT_DIR / "config" / "sources.json"
DATA_DIR = ROOT_DIR / "data"
STATE_PATH = DATA_DIR / "state.json"
HISTORY_PATH = DATA_DIR / "latest_deals.json"
README_PATH = ROOT_DIR / "README.md"
FEED_PATH = ROOT_DIR / "feed.xml"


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
    dry_run: bool = False,
    no_notify: bool = False,
    test_notify: bool = False,
) -> int:
    if test_notify:
        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        sample = [
            {
                "id": f"test:{now_iso}",
                "source_id": "test",
                "source_name": "deals-monitor 测试",
                "category": "系统测试",
                "title": "Webhook 推送通路测试成功",
                "url": "https://github.com/baoguo2024/deals-monitor",
                "summary": f"这是一条来自 GitHub Actions 的测试推送（UTC {now_iso}）。",
                "published_at": now_iso,
            }
        ]
        channels = dispatch_notifications(sample, title="deals-monitor 推送测试")
        if not channels:
            print("[test-notify] 未检测到任何已配置的 Webhook Secret（DINGTALK_WEBHOOK / FEISHU_WEBHOOK / WECOM_WEBHOOK）。")
            return 1
        print(f"[test-notify] 测试消息已发送到: {', '.join(channels)}")
        return 0

    config = _load_json(CONFIG_PATH, {})
    settings = config.get("settings", {})
    timeout = int(settings.get("request_timeout_sec", 20))
    max_history = int(settings.get("max_history_items", 100))
    max_notify = int(settings.get("max_items_per_notification", 12))

    state = _load_json(STATE_PATH, {"github_repos": {}, "rss_feeds": {}, "web_watches": {}})
    prev_state_serialized = json.dumps(state, ensure_ascii=False, sort_keys=True)
    history = _load_json(HISTORY_PATH, [])
    prev_history_serialized = json.dumps(history, ensure_ascii=False, sort_keys=True)

    notify_items: list[dict[str, Any]] = []
    history_additions: list[dict[str, Any]] = []
    errors: list[str] = []

    # 1. GitHub upstream repos
    for source in config.get("github_repos", []):
        if not source.get("enabled", True):
            continue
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

    # 2. RSS / Atom feeds
    for source in config.get("rss_feeds", []):
        if not source.get("enabled", True):
            continue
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

    # 3. Custom web page change watches
    for source in config.get("web_watches", []):
        if not source.get("enabled", True):
            continue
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

    if state_changed or not STATE_PATH.exists():
        _save_json(STATE_PATH, state)
    if history_changed or not HISTORY_PATH.exists():
        _save_json(HISTORY_PATH, merged_history)
        update_readme(README_PATH, merged_history, updated_at=now_iso)
        write_rss_feed(FEED_PATH, merged_history)
    elif not FEED_PATH.exists():
        write_rss_feed(FEED_PATH, merged_history)
    else:
        print("[summary] No new deals or state changes; skipping README/feed rewrite.")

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
    parser = argparse.ArgumentParser(description="Deals & Free Resources Monitor")
    parser.add_argument("--dry-run", action="store_true", help="Fetch without writing files or sending notifications")
    parser.add_argument("--no-notify", action="store_true", help="Update state/README/RSS without sending webhooks")
    parser.add_argument("--test-notify", action="store_true", help="Send a test notification to configured webhooks")
    args = parser.parse_args()
    return run_monitor(dry_run=args.dry_run, no_notify=args.no_notify, test_notify=args.test_notify)


if __name__ == "__main__":
    sys.exit(main())
