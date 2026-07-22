"""Walmart checker — parses the __NEXT_DATA__ JSON embedded in the product page.

Walmart has aggressive bot protection (PerimeterX/HUMAN). Polite polling may be
blocked, especially from datacenter IPs; a block returns UNKNOWN. There is no
public availability API without an approved partner key, so we read the same
JSON the page itself renders from.
"""
from __future__ import annotations

import json
import re
from typing import Any, Optional

from ..models import Availability, StockStatus, Watch
from .base import BLOCK_STATUSES, BaseChecker

NEXT_DATA_RE = re.compile(
    r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>',
    re.DOTALL,
)

IN_STOCK = {"IN_STOCK"}
OOS = {"OUT_OF_STOCK", "RETAIL_ONLY", "UNAVAILABLE"}


def _find_first(obj: Any, key: str) -> Optional[Any]:
    if isinstance(obj, dict):
        if key in obj:
            return obj[key]
        for v in obj.values():
            r = _find_first(v, key)
            if r is not None:
                return r
    elif isinstance(obj, list):
        for it in obj:
            r = _find_first(it, key)
            if r is not None:
                return r
    return None


def parse(html: str, url: str) -> StockStatus:
    m = NEXT_DATA_RE.search(html)
    if not m:
        return StockStatus.unknown(url, note="no __NEXT_DATA__ block (page shape changed or blocked)")
    try:
        data = json.loads(m.group(1))
    except ValueError:
        return StockStatus.unknown(url, note="could not parse __NEXT_DATA__ JSON")

    status_str = _find_first(data, "availabilityStatus")
    if not isinstance(status_str, str):
        return StockStatus.unknown(url, note="no availabilityStatus field")

    price = None
    price_info = _find_first(data, "priceInfo")
    if isinstance(price_info, dict):
        cur = price_info.get("currentPrice")
        if isinstance(cur, dict):
            price = cur.get("priceString") or (
                f"${cur.get('price')}" if cur.get("price") is not None else None
            )

    s = status_str.upper()
    if s in IN_STOCK:
        av = Availability.IN_STOCK
    elif s in OOS:
        av = Availability.OUT_OF_STOCK
    else:
        av = Availability.UNKNOWN
    return StockStatus(av, url=url, price=price, note=f"availabilityStatus={status_str}")


class WalmartChecker(BaseChecker):
    retailer = "walmart"

    def _url(self, item_id: str) -> str:
        return f"https://www.walmart.com/ip/{item_id}"

    def check(self, watch: Watch) -> StockStatus:
        url = self._url(watch.id)
        try:
            resp = self._get(url, allow_redirects=True)
        except Exception as e:
            return StockStatus.unknown(url, note=f"request error: {e}")

        if resp.status_code in BLOCK_STATUSES:
            return self._blocked_status(url, resp)
        # Walmart bounces bots through a 3xx to a challenge page.
        if resp.status_code != 200:
            return StockStatus.unknown(url, note=f"HTTP {resp.status_code} (possible challenge redirect)")

        return parse(resp.text, str(resp.url))
