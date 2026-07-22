"""Core data types shared across PokeBot."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class Availability(str, Enum):
    """Result of a single stock check.

    UNKNOWN is deliberately distinct from OUT_OF_STOCK: a block, timeout, or
    parse failure must never be treated as either in- or out-of-stock, so we
    never fire a false alert on an anti-bot page.
    """

    IN_STOCK = "in_stock"
    OUT_OF_STOCK = "out_of_stock"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class Watch:
    """One product to monitor at one retailer."""

    retailer: str
    id: str
    label: str
    interval_s: int = 90
    jitter_s: int = 20
    alert_on_restock: bool = True
    alert_on_soldout: bool = False

    @property
    def key(self) -> str:
        """Stable identity used as the state-file key."""
        return f"{self.retailer}:{self.id}"


@dataclass
class StockStatus:
    """Outcome of checking a Watch."""

    availability: Availability
    url: str
    price: Optional[str] = None
    note: str = ""
    # When set, the monitor should wait at least this many seconds before the
    # next poll of this watch (e.g. after a 429/403 backoff signal).
    retry_after_s: Optional[int] = None

    @property
    def in_stock(self) -> bool:
        return self.availability is Availability.IN_STOCK

    @classmethod
    def unknown(cls, url: str, note: str = "", retry_after_s: Optional[int] = None) -> "StockStatus":
        return cls(Availability.UNKNOWN, url=url, note=note, retry_after_s=retry_after_s)
