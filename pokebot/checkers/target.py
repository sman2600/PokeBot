"""Target checker — uses the public RedSky product aggregation API (by tcin).

RedSky is the JSON API target.com's own frontend calls. It requires a `key`
query param; Target rotates the public web key periodically, so it is
configurable via the TARGET_API_KEY env var. If Target changes the response
shape or blocks the request, the checker returns UNKNOWN (never a false alert).
"""
from __future__ import annotations

import os
from typing import Any, Optional

from ..models import Availability, StockStatus, Watch
from .base import BLOCK_STATUSES, BaseChecker

# Public web key used by target.com's frontend. Rotates occasionally — override
# with the TARGET_API_KEY env var if requests start returning 401/403.
DEFAULT_KEY = "9f36aeafbe60771e321a7cc95a78140772ab3e96"

REDSKY = "https://redsky.target.com/redsky_aggregations/v1/web/pdp_fulfillment_v1"

IN_STOCK_STATUSES = {"IN_STOCK", "PRE_ORDER_SELLABLE", "LIMITED_STOCK"}
OOS_STATUSES = {"OUT_OF_STOCK", "PRE_ORDER_UNSELLABLE", "UNAVAILABLE", "SOLD_OUT"}


def _find_first(obj: Any, key: str) -> Optional[Any]:
    """Depth-first search for the first value under `key` anywhere in a dict/list."""
    if isinstance(obj, dict):
        if key in obj:
            return obj[key]
        for v in obj.values():
            found = _find_first(v, key)
            if found is not None:
                return found
    elif isinstance(obj, list):
        for item in obj:
            found = _find_first(item, key)
            if found is not None:
                return found
    return None


def parse(payload: dict, url: str) -> StockStatus:
    """Turn a RedSky payload into a StockStatus. Pure function → unit-testable."""
    status_str = _find_first(payload, "availability_status")
    atp = _find_first(payload, "available_to_promise_quantity")

    price = None
    formatted = _find_first(payload, "formatted_current_price")
    if isinstance(formatted, str):
        price = formatted

    if status_str is None and atp is None:
        return StockStatus.unknown(url, note="No availability field in RedSky payload")

    availability = Availability.UNKNOWN
    if isinstance(status_str, str):
        s = status_str.upper()
        if s in IN_STOCK_STATUSES:
            availability = Availability.IN_STOCK
        elif s in OOS_STATUSES:
            availability = Availability.OUT_OF_STOCK
    if availability is Availability.UNKNOWN and isinstance(atp, (int, float)):
        availability = Availability.IN_STOCK if atp > 0 else Availability.OUT_OF_STOCK

    return StockStatus(
        availability=availability,
        url=url,
        price=price,
        note=f"availability_status={status_str} atp={atp}",
    )


class TargetChecker(BaseChecker):
    retailer = "target"

    def _url(self, tcin: str) -> str:
        return f"https://www.target.com/p/-/A-{tcin}"

    def check(self, watch: Watch) -> StockStatus:
        tcin = watch.id
        product_url = self._url(tcin)
        key = os.environ.get("TARGET_API_KEY", DEFAULT_KEY)
        store = os.environ.get("TARGET_STORE_ID", "1771")
        params = {
            "key": key,
            "tcin": tcin,
            "is_bot": "false",
            "store_id": store,
            "pricing_store_id": store,
            "has_pricing_store_id": "true",
        }
        try:
            resp = self._get(REDSKY, params=params)
        except Exception as e:  # network error
            return StockStatus.unknown(product_url, note=f"request error: {e}")

        if resp.status_code in BLOCK_STATUSES:
            return self._blocked_status(product_url, resp)
        if resp.status_code != 200:
            return StockStatus.unknown(product_url, note=f"HTTP {resp.status_code}")

        try:
            payload = resp.json()
        except ValueError:
            return StockStatus.unknown(product_url, note="non-JSON response")

        return parse(payload, product_url)
