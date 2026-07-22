"""PokeBot command-line entrypoint."""
from __future__ import annotations

import argparse
import logging
import sys

from .checkers.registry import build_checkers
from .config import ConfigError, load_config, load_telegram
from .monitor import run as run_monitor
from .notifier import TelegramNotifier, get_chat_ids


def _setup_logging(verbose: bool) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )


def cmd_run(args) -> int:
    config = load_config(args.config, require_telegram=True)
    run_monitor(config, build_checkers(), state_path=args.state)
    return 0


def cmd_check(args) -> int:
    """One-shot: check every watch and print results. No alerts, no state writes."""
    config = load_config(args.config, require_telegram=False)
    checkers = build_checkers()
    for w in config.watches:
        checker = checkers.get(w.retailer)
        status = checker.check(w)
        flag = {"in_stock": "IN STOCK ✅", "out_of_stock": "out of stock", "unknown": "UNKNOWN ⚠️"}[
            status.availability.value
        ]
        price = f" | {status.price}" if status.price else ""
        print(f"[{w.retailer:13}] {w.label}\n    {flag}{price}  {status.url}\n    ({status.note})")
    return 0


def cmd_test_alert(args) -> int:
    tg = load_telegram(require=True)
    TelegramNotifier(tg).send("✅ PokeBot test alert — your Telegram setup works.")
    print("Sent. Check your Telegram.")
    return 0


def cmd_get_chat_id(args) -> int:
    tg = load_telegram(require=False)
    import os

    token = (tg.bot_token if tg else "") or os.environ.get("TELEGRAM_BOT_TOKEN", "")
    if not token:
        print("Set TELEGRAM_BOT_TOKEN in .env first.", file=sys.stderr)
        return 1
    chats = get_chat_ids(token)
    if not chats:
        print("No chats found. Send your bot a message first, then re-run this.")
        return 1
    print("Chats that have messaged your bot:")
    for c in chats:
        name = c.get("username") or c.get("title") or c.get("first_name") or "?"
        print(f"  chat_id={c['id']}  ({c.get('type')}, {name})")
    print("\nPut the right chat_id into .env as TELEGRAM_CHAT_ID.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="pokebot", description="Polite Pokémon restock monitor.")
    p.add_argument("-v", "--verbose", action="store_true", help="debug logging")
    p.add_argument("--config", default="config.yaml", help="path to config YAML")
    p.add_argument("--state", default="state.json", help="path to state file")
    sub = p.add_subparsers(dest="command", required=True)

    sub.add_parser("run", help="run the monitor loop").set_defaults(func=cmd_run)
    sub.add_parser("check", help="one-shot check of all watches (no alerts)").set_defaults(func=cmd_check)
    sub.add_parser("test-alert", help="send a Telegram test message").set_defaults(func=cmd_test_alert)
    sub.add_parser("get-chat-id", help="list chat ids that messaged your bot").set_defaults(
        func=cmd_get_chat_id
    )
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    _setup_logging(args.verbose)
    try:
        return args.func(args)
    except ConfigError as e:
        print(f"Config error: {e}", file=sys.stderr)
        return 2
    except Exception as e:  # noqa: BLE001
        print(f"Error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
