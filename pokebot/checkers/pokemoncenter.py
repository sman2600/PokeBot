"""Pokémon Center checker — reads schema.org JSON-LD from the product page.

The watch `id` for this retailer is the full product URL. We parse the
`application/ld+json` Product block, whose `offers.availability` is a standard
schema.org token (InStock / OutOfStock / SoldOut / PreOrder). If the page is
blocked or the block is absent, we return UNKNOWN.
"""
from __future__ import annotations

import json
import re
from typing import Any, List, Optional

from ..models import Availability, StockStatus, Watch
from .base import BLOCK_STATUSES, BaseChecker

LDJSON_RE = re.compile(
    r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>',
    re.DOTALL | re.IGNORECASE,
)

IN_TOKENS = {"instock", "onlineonly", "limitedavailability", "preorder", "presale"}
OOS_TOKENS = {"outofstock", "soldout", "discontinued"}


def _iter_ld_objects(html: str) -> List[dict]:
    objs: List[dict] = []
    for m in LDJSON_RE.finditer(html):
        raw = m.group(1).strip()
        try:
            parsed = json.loads(raw)
        except ValueError:
            continue
        if isinstance(parsed, list):
            objs.extend(x for x in parsed if isinstance(x, dict))
        elif isinstance(parsed, dict):
            objs.append(parsed)
            # @graph wrapper
            graph = parsed.get("@graph")
            if isinstance(graph, list):
                objs.extend(x for x in graph if isinstance(x, dict))
    return objs


def _availability_token(offers: Any) -> Optional[str]:
    if isinstance(offers, list):
        for o in offers:
            tok = _availability_token(o)
            if tok:
                return tok
        return None
    if isinstance(offers, dict):
        av = offers.get("availability")
        if isinstance(av, str):
            # e.g. "http://schema.org/InStock" -> "instock"
            return av.rstrip("/").split("/")[-1].split("#")[-1].lower()
    return None


def parse(html: str, url: str) -> StockStatus:
    products = [o for o in _iter_ld_objects(html) if str(o.get("@type", "")).lower() == "product"]
    if not products:
        return StockStatus.unknown(url, note="no Product JSON-LD (page shape changed or blocked)")

    product = products[0]
    token = _availability_token(product.get("offers"))
    price = None
    offers = product.get("offers")
    if isinstance(offers, dict):
        price = offers.get("price")
    elif isinstance(offers, list) and offers and isinstance(offers[0], dict):
        price = offers[0].get("price")
    if price is not None:
        price = f"${price}"

    if token is None:
        return StockStatus.unknown(url, note="no offers.availability in JSON-LD")
    if token in IN_TOKENS:
        av = Availability.IN_STOCK
    elif token in OOS_TOKENS:
        av = Availability.OUT_OF_STOCK
    else:
        av = Availability.UNKNOWN
    return StockStatus(av, url=url, price=price, note=f"availability={token}")


class PokemonCenterChecker(BaseChecker):
    retailer = "pokemoncenter"

    def check(self, watch: Watch) -> StockStatus:
        url = watch.id  # full product URL
        try:
            resp = self._get(url, allow_redirects=True)
        except Exception as e:
            return StockStatus.unknown(url, note=f"request error: {e}")

        if resp.status_code in BLOCK_STATUSES:
            return self._blocked_status(url, resp)
        if resp.status_code != 200:
            return StockStatus.unknown(url, note=f"HTTP {resp.status_code}")

        return parse(resp.text, str(resp.url))
