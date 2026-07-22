"""Persisted last-known status per watch, and transition detection.

The whole point of the bot is to alert on *changes*, not on every poll. This
module records the last known availability for each watch and decides whether a
new reading is worth alerting about.
"""
from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import Dict, Optional

from .models import Availability, StockStatus, Watch


class State:
    def __init__(self, path: str = "state.json"):
        self.path = Path(path)
        self._data: Dict[str, str] = {}
        self._load()

    def _load(self) -> None:
        if self.path.exists():
            try:
                self._data = json.loads(self.path.read_text()) or {}
            except (json.JSONDecodeError, OSError):
                # Corrupt/unreadable state is non-fatal: start fresh rather than crash.
                self._data = {}

    def _save(self) -> None:
        # Atomic write so a crash mid-write can't corrupt the state file.
        tmp = tempfile.NamedTemporaryFile(
            "w", dir=str(self.path.parent or "."), prefix=".state-", suffix=".tmp", delete=False
        )
        try:
            json.dump(self._data, tmp, indent=2, sort_keys=True)
            tmp.flush()
            tmp.close()
            Path(tmp.name).replace(self.path)
        except BaseException:
            Path(tmp.name).unlink(missing_ok=True)
            raise

    def last(self, watch: Watch) -> Optional[Availability]:
        val = self._data.get(watch.key)
        return Availability(val) if val else None

    def should_alert(self, watch: Watch, status: StockStatus) -> bool:
        """Decide whether this reading is an alert-worthy transition.

        UNKNOWN readings never alert and never overwrite a known state — a block
        or timeout should not reset our memory of the last real reading.
        """
        if status.availability is Availability.UNKNOWN:
            return False

        previous = self.last(watch)
        alert = False
        if status.availability is Availability.IN_STOCK:
            # Alert when we newly see stock (previous was OOS, or first-ever known reading).
            if watch.alert_on_restock and previous is not Availability.IN_STOCK:
                alert = True
        elif status.availability is Availability.OUT_OF_STOCK:
            if watch.alert_on_soldout and previous is Availability.IN_STOCK:
                alert = True

        return alert

    def record(self, watch: Watch, status: StockStatus) -> None:
        """Persist a known reading. UNKNOWN is ignored (see should_alert)."""
        if status.availability is Availability.UNKNOWN:
            return
        self._data[watch.key] = status.availability.value
        self._save()
