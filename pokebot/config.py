"""Load and validate configuration (watch list from YAML, secrets from .env)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

import yaml
from dotenv import load_dotenv

from .models import Watch

VALID_RETAILERS = {"target", "walmart", "pokemoncenter"}


class ConfigError(Exception):
    pass


@dataclass
class TelegramConfig:
    bot_token: str
    chat_id: str


@dataclass
class AppConfig:
    watches: List[Watch]
    telegram: Optional[TelegramConfig]


def load_telegram(require: bool = True) -> Optional[TelegramConfig]:
    """Read Telegram credentials from the environment (.env is auto-loaded)."""
    load_dotenv()
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        if require:
            raise ConfigError(
                "Missing TELEGRAM_BOT_TOKEN and/or TELEGRAM_CHAT_ID. "
                "Copy .env.example to .env and fill them in "
                "(see README; use `pokebot get-chat-id` for the chat id)."
            )
        return None
    return TelegramConfig(bot_token=token, chat_id=chat_id)


def _watch_from_dict(raw: dict, defaults: dict, index: int) -> Watch:
    retailer = str(raw.get("retailer", "")).strip().lower()
    if retailer not in VALID_RETAILERS:
        raise ConfigError(
            f"watches[{index}]: retailer must be one of {sorted(VALID_RETAILERS)}, got {retailer!r}"
        )
    pid = str(raw.get("id", "")).strip()
    if not pid:
        raise ConfigError(f"watches[{index}]: missing 'id'")
    label = str(raw.get("label") or f"{retailer}:{pid}")

    def pick(name, fallback):
        return raw[name] if name in raw else defaults.get(name, fallback)

    return Watch(
        retailer=retailer,
        id=pid,
        label=label,
        interval_s=int(pick("interval_s", 90)),
        jitter_s=int(pick("jitter_s", 20)),
        alert_on_restock=bool(pick("alert_on_restock", True)),
        alert_on_soldout=bool(pick("alert_on_soldout", False)),
    )


def load_config(path: str = "config.yaml", require_telegram: bool = True) -> AppConfig:
    cfg_path = Path(path)
    if not cfg_path.exists():
        raise ConfigError(
            f"Config file not found: {cfg_path}. "
            "Copy config.example.yaml to config.yaml and edit your watch list."
        )
    data = yaml.safe_load(cfg_path.read_text()) or {}
    defaults = data.get("defaults") or {}
    raw_watches = data.get("watches") or []
    if not raw_watches:
        raise ConfigError(f"No watches defined in {cfg_path}.")

    watches = [_watch_from_dict(w, defaults, i) for i, w in enumerate(raw_watches)]

    keys = [w.key for w in watches]
    dupes = {k for k in keys if keys.count(k) > 1}
    if dupes:
        raise ConfigError(f"Duplicate watches (same retailer+id): {sorted(dupes)}")

    return AppConfig(watches=watches, telegram=load_telegram(require=require_telegram))
