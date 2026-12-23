"""First-party Apple App Store official iTunes Lookup API price watcher."""

from __future__ import annotations

import urllib.parse
from datetime import datetime, timezone
from typing import Any

from src.http_utils import fetch_json


def parse_itunes_lookup(payload: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Map string trackId -> normalized price info from Apple's official lookup response."""
    results = payload.get("results") if isinstance(payload, dict) else []
    if not isinstance(results, list):
        return {}

    mapped: dict[str, dict[str, Any]] = {}
    for item in results:
        tid = str(item.get("trackId") or "").strip()
        if not tid:
            continue
        price = item.get("price")
        if not isinstance(price, (int, float)):
            continue
        mapped[tid] = {
            "app_id": tid,
            "name": str(item.get("trackName") or f"App {tid}").strip(),
            "price": round(float(price), 2),
            "formatted_price": str(item.get("formattedPrice") or f"{price}"),
            "currency": str(item.get("currency") or "USD"),
            "url": str(item.get("trackViewUrl") or f"https://apps.apple.com/app/id{tid}"),
        }
    return mapped


def check_appstore_watch(
    source: dict[str, Any],
    prev_state: dict[str, Any] | None,
    timeout: int = 20,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """Directly query Apple's iTunes Lookup API and alert on price drops or freebies."""
    country = str(source.get("country", "us")).lower()
    app_ids = [str(a).strip() for a in source.get("app_ids", []) if str(a).strip()]
    if not app_ids:
        return [], [], prev_state or {}

    query = urllib.parse.urlencode({"id": ",".join(app_ids), "country": country})
    url = f"https://itunes.apple.com/lookup?{query}"
    payload = fetch_json(url, timeout=timeout)
    current = parse_itunes_lookup(payload)

    prev_prices: dict[str, dict[str, Any]] = dict((prev_state or {}).get("prices", {}))
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    notify_on_increase = bool(source.get("notify_on_increase", False))

    notify_items: list[dict[str, Any]] = []
    updated_prices: dict[str, dict[str, Any]] = dict(prev_prices)

    for app_id, info in current.items():
        old = prev_prices.get(app_id)
        updated_prices[app_id] = {
            "name": info["name"],
            "price": info["price"],
            "formatted_price": info["formatted_price"],
            "currency": info["currency"],
        }
        if not old:
            continue

        old_price = float(old.get("price", info["price"]))
        new_price = float(info["price"])
        if new_price == old_price:
            continue
        if new_price > old_price and not notify_on_increase:
            continue

        old_fmt = old.get("formatted_price") or f"{old_price}"
        new_fmt = info["formatted_price"]
        tag = "FREE NOW" if new_price == 0.0 else ("Price Drop" if new_price < old_price else "Price Change")
        notify_items.append(
            {
                "id": f"{source['id']}:{app_id}:{new_price}:{now_iso[:10]}",
                "source_id": source["id"],
                "source_name": source["name"],
                "category": source.get("category", "App Store Discounts"),
                "origin": "first-party",
                "title": f"[{tag}] {info['name']}: {old_fmt} → {new_fmt}",
                "url": info["url"],
                "summary": f"Apple App Store ({country.upper()}) direct price update: {old_fmt} → {new_fmt}",
                "published_at": now_iso,
            }
        )

    new_state = {"country": country, "prices": updated_prices}
    return notify_items, notify_items, new_state
