"""Telegram notifications via the Bot API."""
from __future__ import annotations

import logging
from typing import List

import requests

from .config import TelegramConfig
from .models import StockStatus, Watch

log = logging.getLogger("pokebot.notifier")

API_BASE = "https://api.telegram.org"


class TelegramNotifier:
    def __init__(self, cfg: TelegramConfig, timeout: int = 15):
        self.cfg = cfg
        self.timeout = timeout

    def _post(self, method: str, payload: dict) -> dict:
        url = f"{API_BASE}/bot{self.cfg.bot_token}/{method}"
        resp = requests.post(url, json=payload, timeout=self.timeout)
        data = resp.json()
        if not data.get("ok"):
            raise RuntimeError(f"Telegram {method} failed: {data.get('description', data)}")
        return data["result"]

    def send(self, text: str, disable_preview: bool = True) -> None:
        self._post(
            "sendMessage",
            {
                "chat_id": self.cfg.chat_id,
                "text": text,
                "parse_mode": "HTML",
                "disable_web_page_preview": disable_preview,
            },
        )

    def notify_restock(self, watch: Watch, status: StockStatus) -> None:
        price = f"\nPrice: {status.price}" if status.price else ""
        emoji = "🟢" if status.in_stock else "🔴"
        verb = "IN STOCK" if status.in_stock else "sold out"
        text = (
            f"{emoji} <b>{_esc(watch.label)}</b> — {verb}\n"
            f"Retailer: {watch.retailer}{price}\n"
            f'<a href="{status.url}">Open product page</a>'
        )
        self.send(text)


def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def get_chat_ids(bot_token: str, timeout: int = 15) -> List[dict]:
    """Return recent chats that have messaged the bot, via getUpdates.

    Message your bot first, then call this to discover your chat id.
    """
    url = f"{API_BASE}/bot{bot_token}/getUpdates"
    resp = requests.get(url, timeout=timeout)
    data = resp.json()
    if not data.get("ok"):
        raise RuntimeError(f"getUpdates failed: {data.get('description', data)}")

    seen = {}
    for upd in data.get("result", []):
        msg = upd.get("message") or upd.get("channel_post") or {}
        chat = msg.get("chat")
        if chat and chat.get("id") not in seen:
            seen[chat["id"]] = chat
    return list(seen.values())
