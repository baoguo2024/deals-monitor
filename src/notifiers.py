"""Webhook notifiers for DingTalk (钉钉), Feishu (飞书), and WeCom (企业微信)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
import urllib.parse
from typing import Any

from src.http_utils import post_json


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
    repo_url: str = "https://github.com/baoguo2024/deals-monitor",
    max_items: int = 12,
) -> str:
    shown = items[:max_items]
    lines = [f"### 优惠与免费资源监控更新（新增 {len(items)} 条）", ""]
    for idx, item in enumerate(shown, 1):
        cat = item.get("category", "优惠")
        title = item.get("title", "新动态").replace("\n", " ")
        url = item.get("url", repo_url)
        summary = (item.get("summary") or "").replace("\n", " ")
        lines.append(f"{idx}. **[{cat}]** [{title}]({url})")
        if summary:
            lines.append(f"   > {summary[:140]}")
    if len(items) > max_items:
        lines.append(f"\n...其余 {len(items) - max_items} 条请查看 [完整榜单]({repo_url})")
    else:
        lines.append(f"\n查看完整记录：[deals-monitor]({repo_url})")
    return "\n".join(lines)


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
    # WeCom markdown limit is 4096 UTF-8 bytes.
    encoded = markdown_text.encode("utf-8")
    if len(encoded) > 3900:
        markdown_text = encoded[:3850].decode("utf-8", errors="ignore") + "\n\n...(内容过长已截断)"
    payload = {
        "msgtype": "markdown",
        "markdown": {"content": markdown_text},
    }
    status, body = post_json(webhook.strip(), payload)
    data = json.loads(body) if body.strip().startswith("{") else {}
    if status >= 400 or data.get("errcode", 0) != 0:
        raise RuntimeError(f"WeCom push failed (status={status}): {body}")


def dispatch_notifications(
    items: list[dict[str, Any]],
    max_items: int = 12,
    title: str | None = None,
) -> list[str]:
    """Send notifications to all configured DingTalk / Feishu / WeCom webhooks."""
    dingtalk_webhook = os.environ.get("DINGTALK_WEBHOOK", "").strip()
    dingtalk_secret = os.environ.get("DINGTALK_SECRET", "").strip()
    feishu_webhook = os.environ.get("FEISHU_WEBHOOK", "").strip()
    feishu_secret = os.environ.get("FEISHU_SECRET", "").strip()
    wecom_webhook = os.environ.get("WECOM_WEBHOOK", "").strip()

    sent_channels: list[str] = []
    if not any([dingtalk_webhook, feishu_webhook, wecom_webhook]):
        print("[notify] No webhook secrets configured; skipping push.")
        return sent_channels

    msg_title = title or f"优惠监控更新（{len(items)} 条新动态）"
    markdown_text = format_markdown_digest(items, max_items=max_items)

    if dingtalk_webhook:
        try:
            send_dingtalk(msg_title, markdown_text, dingtalk_webhook, dingtalk_secret)
            sent_channels.append("dingtalk")
            print("[notify] DingTalk sent successfully.")
        except Exception as exc:
            print(f"[notify][error] DingTalk: {exc}")

    if feishu_webhook:
        try:
            send_feishu(msg_title, markdown_text, feishu_webhook, feishu_secret)
            sent_channels.append("feishu")
            print("[notify] Feishu sent successfully.")
        except Exception as exc:
            print(f"[notify][error] Feishu: {exc}")

    if wecom_webhook:
        try:
            send_wecom(markdown_text, wecom_webhook)
            sent_channels.append("wecom")
            print("[notify] WeCom sent successfully.")
        except Exception as exc:
            print(f"[notify][error] WeCom: {exc}")

    return sent_channels
