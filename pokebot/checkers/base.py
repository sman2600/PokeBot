"""Base class for retailer checkers.

Design principles (see README):
  * Poll only public availability signals; no evasion of anti-bot controls.
  * A block (403/429), timeout, or parse failure is reported as UNKNOWN so it
    never becomes a false alert.
  * Back off politely — return retry_after_s on rate-limit/block signals.
"""
from __future__ import annotations

import abc
import logging
from typing import Optional

import requests

from ..models import StockStatus, Watch

log = logging.getLogger("pokebot.checker")

# A realistic desktop UA. This is not spoofing an identity to defeat a control;
# it just avoids being rejected as an obviously non-browser default client.
DEFAULT_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)

BLOCK_STATUSES = {403, 429, 503}


class BaseChecker(abc.ABC):
    retailer: str = "base"

    def __init__(self, session: Optional[requests.Session] = None, timeout: int = 20):
        self.session = session or requests.Session()
        self.session.headers.setdefault("User-Agent", DEFAULT_UA)
        self.session.headers.setdefault("Accept-Language", "en-US,en;q=0.9")
        self.timeout = timeout

    @abc.abstractmethod
    def check(self, watch: Watch) -> StockStatus:
        """Return the current StockStatus for the given watch."""

    # -- helpers shared by subclasses -------------------------------------

    def _get(self, url: str, **kwargs) -> requests.Response:
        kwargs.setdefault("timeout", self.timeout)
        return self.session.get(url, **kwargs)

    def _blocked_status(self, url: str, resp: requests.Response) -> StockStatus:
        retry = None
        ra = resp.headers.get("Retry-After")
        if ra and ra.isdigit():
            retry = int(ra)
        note = (
            f"HTTP {resp.status_code} (likely anti-bot block). "
            "Reporting UNKNOWN; try running from a home network."
        )
        log.warning("%s: %s", url, note)
        return StockStatus.unknown(url, note=note, retry_after_s=retry)
