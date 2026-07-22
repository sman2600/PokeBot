"""The polling loop: check each watch on its own schedule and alert on changes."""
from __future__ import annotations

import logging
import random
import threading
import time
from typing import Dict, List

from .checkers.base import BaseChecker
from .config import AppConfig
from .models import StockStatus, Watch
from .notifier import TelegramNotifier
from .state import State

log = logging.getLogger("pokebot.monitor")

# Ceiling for exponential backoff after repeated blocks (seconds).
MAX_BACKOFF_S = 1800


class Monitor:
    def __init__(
        self,
        config: AppConfig,
        checkers: Dict[str, BaseChecker],
        notifier: TelegramNotifier,
        state: State,
    ):
        self.config = config
        self.checkers = checkers
        self.notifier = notifier
        self.state = state
        self._stop = threading.Event()
        # Per-watch consecutive-block counter, for backoff.
        self._blocks: Dict[str, int] = {}

    def stop(self) -> None:
        self._stop.set()

    def check_once(self, watch: Watch) -> StockStatus:
        """Check a single watch and alert if it changed. Never raises."""
        checker = self.checkers.get(watch.retailer)
        if checker is None:
            return StockStatus.unknown("", note=f"no checker for {watch.retailer}")
        try:
            status = checker.check(watch)
        except Exception as e:  # defensive: one bad check must not kill the loop
            log.exception("check failed for %s", watch.key)
            return StockStatus.unknown("", note=f"unhandled error: {e}")

        log.info("%s -> %s (%s)", watch.label, status.availability.value, status.note)

        if self.state.should_alert(watch, status):
            try:
                self.notifier.notify_restock(watch, status)
                log.info("ALERT sent for %s", watch.label)
            except Exception:
                log.exception("failed to send alert for %s", watch.label)
        self.state.record(watch, status)
        return status

    def _next_delay(self, watch: Watch, status: StockStatus) -> float:
        base = max(5, watch.interval_s)
        jitter = random.uniform(-watch.jitter_s, watch.jitter_s) if watch.jitter_s else 0

        if status.availability.value == "unknown":
            n = self._blocks.get(watch.key, 0) + 1
            self._blocks[watch.key] = n
            backoff = min(base * (2 ** n), MAX_BACKOFF_S)
            floor = status.retry_after_s or 0
            return max(backoff, floor)
        # Healthy reading: reset backoff.
        self._blocks[watch.key] = 0
        return max(5, base + jitter)

    def run_forever(self) -> None:
        """Round-robin scheduler: each watch tracks its own next-due time."""
        due: Dict[str, float] = {w.key: 0.0 for w in self.config.watches}
        watches_by_key = {w.key: w for w in self.config.watches}
        log.info("Monitoring %d watch(es). Ctrl-C to stop.", len(self.config.watches))

        while not self._stop.is_set():
            now = time.monotonic()
            ready = [k for k, t in due.items() if t <= now]
            if not ready:
                # Sleep until the soonest due watch (cap so stop() stays responsive).
                soonest = min(due.values()) - now
                self._stop.wait(min(max(soonest, 0.2), 5.0))
                continue

            for key in ready:
                if self._stop.is_set():
                    break
                watch = watches_by_key[key]
                status = self.check_once(watch)
                due[key] = time.monotonic() + self._next_delay(watch, status)


def run(config: AppConfig, checkers: Dict[str, BaseChecker], state_path: str = "state.json") -> None:
    from .notifier import TelegramNotifier

    if config.telegram is None:
        raise RuntimeError("Telegram is not configured; cannot run the monitor.")
    monitor = Monitor(
        config=config,
        checkers=checkers,
        notifier=TelegramNotifier(config.telegram),
        state=State(state_path),
    )
    try:
        monitor.run_forever()
    except KeyboardInterrupt:
        log.info("Stopping (keyboard interrupt).")
        monitor.stop()
