"""Webhook & messaging notifiers for global and China channels.

Supported channels (configured via environment variables / GitHub Actions Secrets):
- Telegram: TELEGRAM_BOT_TOKEN + TELEGRAM_CHAT_ID
- Discord:  DISCORD_WEBHOOK
- ntfy:     NTFY_TOPIC (+ optional NTFY_SERVER, NTFY_TOKEN)
- DingTalk: DINGTALK_WEBHOOK (+ optional DINGTALK_SECRET)
- Feishu:   FEISHU_WEBHOOK (+ optional FEISHU_SECRET)
- WeCom:    WECOM_WEBHOOK
- Generic:  GENERIC_WEBHOOK (posts structured JSON payload)
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
import urllib.parse
import urllib.request
from typing import Any

from src.http_utils import USER_AGENT, post_json

DEFAULT_DASHBOARD_URL = "https://baoguo2024.github.io/deals-monitor/"
DEFAULT_REPO_URL = "https://github.com/baoguo2024/deals-monitor"


def _sign_dingtalk(secret: str, timestamp_ms: int) -> str:
    string_to_sign = f"{timestamp_ms}\n{secret}".encode("utf-8")
    digest = hmac.new(secret.encode("utf-8"), string_to_sign, digestmod=hashlib.sha256).digest()
    return urllib.parse.quote_plus(base64.b64encode(digest).decode("utf-8"))


def _sign_feishu(secret: str, timestamp_sec: int) -> str:
    string_to_sign = f"{timestamp_sec}\n{secret}".encode("utf-8")
    digest = hmac.new(string_to_sign, b"", digestmod=hashlib.sha256).digest()
    return base64.b64encode(digest).decode("utf-8")


def format_markdown_digest(
    items: list[dict[str, Any]],
    dashboard_url: str = DEFAULT_DASHBOARD_URL,
    max_items: int = 12,
) -> str:
    shown = items[:max_items]
    lines = [f"### Deals Monitor Update ({len(items)} new)", ""]
    for idx, item in enumerate(shown, 1):
        cat = item.get("category", "Deal")
        title = item.get("title", "New update").replace("\n", " ")
        url = item.get("url", dashboard_url)
        summary = (item.get("summary") or "").replace("\n", " ")
        lines.append(f"{idx}. **[{cat}]** [{title}]({url})")
        if summary:
            lines.append(f"   > {summary[:140]}")
    if len(items) > max_items:
        lines.append(f"\n...and {len(items) - max_items} more on [Live Dashboard]({dashboard_url})")
    else:
        lines.append(f"\nView all updates: [Live Dashboard]({dashboard_url})")
    return "\n".join(lines)


def format_plain_digest(
    items: list[dict[str, Any]],
    dashboard_url: str = DEFAULT_DASHBOARD_URL,
    max_items: int = 10,
) -> str:
    shown = items[:max_items]
    lines = []
    for idx, item in enumerate(shown, 1):
        cat = item.get("category", "Deal")
        title = item.get("title", "New update").replace("\n", " ")
        url = item.get("url", dashboard_url)
        summary = (item.get("summary") or "").replace("\n", " ")
        lines.append(f"{idx}. [{cat}] {title}")
        if summary:
            lines.append(f"   {summary[:120]}")
        lines.append(f"   {url}")
    if len(items) > max_items:
        lines.append(f"\n+{len(items) - max_items} more: {dashboard_url}")
    return "\n".join(lines)


def send_telegram(
    title: str,
    items: list[dict[str, Any]],
    bot_token: str,
    chat_id: str,
    max_items: int = 10,
) -> None:
    def esc(s: str) -> str:
        return (
            (s or "")
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
        )

    lines = [f"<b>{esc(title)}</b>", ""]
    for idx, item in enumerate(items[:max_items], 1):
        cat = esc(item.get("category", "Deal"))
        name = esc(item.get("title", "New update").replace("\n", " "))
        url = esc(item.get("url", DEFAULT_DASHBOARD_URL))
        summary = esc((item.get("summary") or "").replace("\n", " ")[:140])
        lines.append(f'{idx}. <b>[{cat}]</b> <a href="{url}">{name}</a>')
        if summary:
            lines.append(f"   {summary}")
    if len(items) > max_items:
        lines.append(f'\n...+{len(items) - max_items} more: <a href="{DEFAULT_DASHBOARD_URL}">Dashboard</a>')

    text = "\n".join(lines)[:4000]
    api_url = f"https://api.telegram.org/bot{bot_token.strip()}/sendMessage"
    payload = {
        "chat_id": chat_id.strip(),
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    status, body = post_json(api_url, payload)
    data = json.loads(body) if body.strip().startswith("{") else {}
    if status >= 400 or not data.get("ok", False):
        raise RuntimeError(f"Telegram push failed (status={status}): {body}")


def send_discord(title: str, items: list[dict[str, Any]], webhook: str, max_items: int = 10) -> None:
    desc_lines: list[str] = []
    for idx, item in enumerate(items[:max_items], 1):
        cat = item.get("category", "Deal")
        name = item.get("title", "New update").replace("\n", " ")
        url = item.get("url", DEFAULT_DASHBOARD_URL)
        summary = (item.get("summary") or "").replace("\n", " ")[:120]
        desc_lines.append(f"**{idx}. [{cat}]** [{name}]({url})")
        if summary:
            desc_lines.append(f"> {summary}")
    if len(items) > max_items:
        desc_lines.append(f"\n...+{len(items) - max_items} more on [Live Dashboard]({DEFAULT_DASHBOARD_URL})")

    payload = {
        "embeds": [
            {
                "title": title[:250],
                "url": DEFAULT_DASHBOARD_URL,
                "description": "\n".join(desc_lines)[:3900],
                "color": 0x2563EB,
            }
        ]
    }
    status, body = post_json(webhook.strip(), payload)
    if status >= 400:
        raise RuntimeError(f"Discord push failed (status={status}): {body}")


def send_ntfy(
    title: str,
    plain_text: str,
    topic: str,
    server: str = "https://ntfy.sh",
    token: str = "",
) -> None:
    base = (server.strip() or "https://ntfy.sh").rstrip("/")
    url = f"{base}/{urllib.parse.quote(topic.strip(), safe='')}"
    headers = {
        "User-Agent": USER_AGENT,
        "Title": title.encode("ascii", errors="ignore").decode("ascii") or "Deals Monitor Update",
        "Click": DEFAULT_DASHBOARD_URL,
        "Tags": "sparkles,money_with_wings",
    }
    if token.strip():
        headers["Authorization"] = f"Bearer {token.strip()}"
    req = urllib.request.Request(
        url,
        data=plain_text.encode("utf-8")[:3800],
        headers=headers,
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        if resp.status >= 400:
            raise RuntimeError(f"ntfy push failed (status={resp.status})")


def send_dingtalk(title: str, markdown_text: str, webhook: str, secret: str = "") -> None:
    url = webhook.strip()
    if secret.strip():
        ts = int(time.time() * 1000)
        sign = _sign_dingtalk(secret.strip(), ts)
        sep = "&" if "?" in url else "?"
        url = f"{url}{sep}timestamp={ts}&sign={sign}"
    payload = {
        "msgtype": "markdown",
        "markdown": {
            "title": title,
            "text": markdown_text,
        },
    }
    status, body = post_json(url, payload)
    data = json.loads(body) if body.strip().startswith("{") else {}
    if status >= 400 or data.get("errcode", 0) != 0:
        raise RuntimeError(f"DingTalk push failed (status={status}): {body}")


def send_feishu(title: str, markdown_text: str, webhook: str, secret: str = "") -> None:
    payload: dict[str, Any] = {
        "msg_type": "interactive",
        "card": {
            "header": {
                "title": {"tag": "plain_text", "content": title},
                "template": "blue",
            },
            "elements": [
                {
                    "tag": "markdown",
                    "content": markdown_text,
                }
            ],
        },
    }
    if secret.strip():
        ts = int(time.time())
        payload["timestamp"] = str(ts)
        payload["sign"] = _sign_feishu(secret.strip(), ts)

    status, body = post_json(webhook.strip(), payload)
    data = json.loads(body) if body.strip().startswith("{") else {}
    code = data.get("code", data.get("StatusCode", 0))
    if status >= 400 or code != 0:
        raise RuntimeError(f"Feishu push failed (status={status}): {body}")


def send_wecom(markdown_text: str, webhook: str) -> None:
    encoded = markdown_text.encode("utf-8")
    if len(encoded) > 3900:
        markdown_text = encoded[:3850].decode("utf-8", errors="ignore") + "\n\n...(truncated)"
    payload = {
        "msgtype": "markdown",
        "markdown": {"content": markdown_text},
    }
    status, body = post_json(webhook.strip(), payload)
    data = json.loads(body) if body.strip().startswith("{") else {}
    if status >= 400 or data.get("errcode", 0) != 0:
        raise RuntimeError(f"WeCom push failed (status={status}): {body}")


def send_generic_webhook(title: str, items: list[dict[str, Any]], webhook: str) -> None:
    payload = {
        "title": title,
        "count": len(items),
        "dashboard_url": DEFAULT_DASHBOARD_URL,
        "repo_url": DEFAULT_REPO_URL,
        "items": items,
    }
    status, body = post_json(webhook.strip(), payload)
    if status >= 400:
        raise RuntimeError(f"Generic webhook push failed (status={status}): {body}")


def dispatch_notifications(
    items: list[dict[str, Any]],
    max_items: int = 12,
    title: str | None = None,
) -> list[str]:
    """Send notifications to every configured channel via env secrets."""
    tg_token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    tg_chat = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    discord_webhook = os.environ.get("DISCORD_WEBHOOK", "").strip()
    ntfy_topic = os.environ.get("NTFY_TOPIC", "").strip()
    ntfy_server = os.environ.get("NTFY_SERVER", "https://ntfy.sh").strip()
    ntfy_token = os.environ.get("NTFY_TOKEN", "").strip()
    dingtalk_webhook = os.environ.get("DINGTALK_WEBHOOK", "").strip()
    dingtalk_secret = os.environ.get("DINGTALK_SECRET", "").strip()
    feishu_webhook = os.environ.get("FEISHU_WEBHOOK", "").strip()
    feishu_secret = os.environ.get("FEISHU_SECRET", "").strip()
    wecom_webhook = os.environ.get("WECOM_WEBHOOK", "").strip()
    generic_webhook = os.environ.get("GENERIC_WEBHOOK", "").strip()

    configured = any(
        [
            tg_token and tg_chat,
            discord_webhook,
            ntfy_topic,
            dingtalk_webhook,
            feishu_webhook,
            wecom_webhook,
            generic_webhook,
        ]
    )
    if not configured:
        print("[notify] No notification secrets configured; skipping push.")
        return []

    msg_title = title or f"Deals Monitor: {len(items)} new update(s)"
    markdown_text = format_markdown_digest(items, max_items=max_items)
    plain_text = format_plain_digest(items, max_items=max_items)
    sent_channels: list[str] = []

    jobs: list[tuple[str, Any]] = []
    if tg_token and tg_chat:
        jobs.append(("telegram", lambda: send_telegram(msg_title, items, tg_token, tg_chat, max_items)))
    if discord_webhook:
        jobs.append(("discord", lambda: send_discord(msg_title, items, discord_webhook, max_items)))
    if ntfy_topic:
        jobs.append(("ntfy", lambda: send_ntfy(msg_title, plain_text, ntfy_topic, ntfy_server, ntfy_token)))
    if dingtalk_webhook:
        jobs.append(("dingtalk", lambda: send_dingtalk(msg_title, markdown_text, dingtalk_webhook, dingtalk_secret)))
    if feishu_webhook:
        jobs.append(("feishu", lambda: send_feishu(msg_title, markdown_text, feishu_webhook, feishu_secret)))
    if wecom_webhook:
        jobs.append(("wecom", lambda: send_wecom(markdown_text, wecom_webhook)))
    if generic_webhook:
        jobs.append(("generic", lambda: send_generic_webhook(msg_title, items[:max_items], generic_webhook)))

    for channel, fn in jobs:
        try:
            fn()
            sent_channels.append(channel)
            print(f"[notify] {channel} sent successfully.")
        except Exception as exc:
            print(f"[notify][error] {channel}: {exc}")

    return sent_channels
