"""First-party official model API watchers (OpenRouter & OpenCode Go free models)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from src.http_utils import fetch_json


def _is_zero_price(val: Any) -> bool:
    if val is None:
        return False
    try:
        return float(val) == 0.0
    except (TypeError, ValueError):
        return False


def parse_openrouter_free_models(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Extract all zero-cost models from OpenRouter's official /api/v1/models response."""
    models = payload.get("data") if isinstance(payload, dict) else []
    if not isinstance(models, list):
        return []

    free_models: list[dict[str, Any]] = []
    for m in models:
        pricing = m.get("pricing") or {}
        if _is_zero_price(pricing.get("prompt")) and _is_zero_price(pricing.get("completion")):
            mid = str(m.get("id") or "").strip()
            if not mid:
                continue
            name = str(m.get("name") or mid).strip()
            ctx = m.get("context_length")
            ctx_label = f"{int(ctx) // 1000}K" if isinstance(ctx, (int, float)) and ctx >= 1000 else ""
            created = m.get("created")
            published_at = ""
            if isinstance(created, (int, float)) and created > 0:
                published_at = datetime.fromtimestamp(created, tz=timezone.utc).strftime(
                    "%Y-%m-%dT%H:%M:%SZ"
                )
            free_models.append(
                {
                    "provider": "OpenRouter",
                    "model_id": mid,
                    "name": name,
                    "context": ctx_label,
                    "url": f"https://openrouter.ai/{mid.split(':', 1)[0]}",
                    "summary": " · ".join(
                        p
                        for p in [
                            f"Model ID: {mid}",
                            f"{ctx_label} context" if ctx_label else "",
                            "Prompt $0 / Completion $0",
                        ]
                        if p
                    ),
                    "published_at": published_at,
                }
            )
    free_models.sort(key=lambda x: x.get("published_at") or "", reverse=True)
    return free_models


def parse_opencode_go_free_models(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Extract all zero-cost models from OpenCode Go's official /inference/go/v1/models response."""
    models = payload.get("data") if isinstance(payload, dict) else payload
    if not isinstance(models, list):
        return []

    free_models: list[dict[str, Any]] = []
    for m in models:
        mid = str(m.get("id") or "").strip()
        if not mid:
            continue
        cost = m.get("cost") or {}
        text_cost = cost.get("text") if isinstance(cost, dict) else None
        is_free = False
        if isinstance(text_cost, dict):
            inp = (
                (text_cost.get("input") or {}).get("price")
                if isinstance(text_cost.get("input"), dict)
                else None
            )
            out = (
                (text_cost.get("output") or {}).get("price")
                if isinstance(text_cost.get("output"), dict)
                else None
            )
            is_free = _is_zero_price(inp) and _is_zero_price(out)
        elif "free" in mid.lower():
            is_free = True

        if not is_free:
            continue

        name = str(m.get("name") or mid).strip()
        desc = str(m.get("description") or "").strip()
        limit = m.get("limit") or {}
        ctx = limit.get("context") if isinstance(limit, dict) else None
        ctx_label = f"{int(ctx) // 1000}K" if isinstance(ctx, (int, float)) and ctx >= 1000 else ""
        created = m.get("created")
        published_at = ""
        if isinstance(created, (int, float)) and created > 0:
            published_at = datetime.fromtimestamp(created, tz=timezone.utc).strftime(
                "%Y-%m-%dT%H:%M:%SZ"
            )
        free_models.append(
            {
                "provider": "OpenCode Go",
                "model_id": f"opencode-go/{mid}",
                "name": name,
                "context": ctx_label,
                "url": "https://opencode.ai/docs/console/go/",
                "summary": (desc[:160] if desc else f"Free model on OpenCode Go: {mid}"),
                "published_at": published_at,
            }
        )
    free_models.sort(key=lambda x: x.get("published_at") or "", reverse=True)
    return free_models


def check_free_models_api(
    source: dict[str, Any],
    prev_state: dict[str, Any] | None,
    timeout: int = 20,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any], list[dict[str, Any]]]:
    """Return (notify_items, history_items, new_state, live_models) for a first-party free-models API."""
    provider = source.get("provider", "openrouter").lower()
    payload = fetch_json(source["url"], timeout=timeout)

    if provider == "openrouter":
        models = parse_openrouter_free_models(payload)
    elif provider == "opencode-go":
        models = parse_opencode_go_free_models(payload)
    else:
        raise ValueError(f"Unsupported free_models_api provider: {provider}")

    prev_ids = list((prev_state or {}).get("known_model_ids", []))
    prev_set = set(prev_ids)
    is_baseline = len(prev_ids) == 0
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    current_ids = [m["model_id"] for m in models]
    new_items: list[dict[str, Any]] = []
    for m in models:
        mid = m["model_id"]
        if mid in prev_set:
            continue
        new_items.append(
            {
                "id": f"{source['id']}:{mid}",
                "source_id": source["id"],
                "source_name": source["name"],
                "category": source.get("category", "Free AI APIs"),
                "origin": "first-party",
                "title": f"Free Model: {m['name']}",
                "url": m["url"],
                "summary": m["summary"],
                "published_at": m["published_at"] or now_iso,
            }
        )

    new_state = {
        "known_model_ids": sorted(set(current_ids)),
        "free_count": len(current_ids),
    }

    if is_baseline:
        seed_limit = int(source.get("seed_items", 3))
        return [], new_items[:seed_limit], new_state, models
    return new_items, new_items, new_state, models
