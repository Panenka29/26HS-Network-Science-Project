"""Downloads from TronGrid (by default config.TRON_API), the API of the Tron blockchain, without a key.

Without a key TronGrid refuses quick bursts, so all requests of a run share one pause of DELAY seconds between calls.
Each kind of request keeps its own rule for trying again:
  a transaction by its hash (wallet/gettransactionbyid)    TRANSACTION_RETRIES: after a refusal TronGrid's
                                                           retry-after, else 10 s doubling, at most 10 minutes
  the pages of a v1 list (accounts/...)                    PAGE_RETRIES: the same waits; any error of a call counts
                                                           as a failed call
  a contract (wallet/getcontract) and a read-only contract call (wallet/triggerconstantcontract)
                                                           CALL_RETRIES: after a refusal 10 s doubling
After a failed call each waits 5, 10, 15, ... s. A list is read up to `max_pages` pages of answers (by default
config.TRON_MAX_PAGES).

No file is read or written here. The scripts that read Tron make one TronGrid per run and pass it to the code that
needs it.
"""
from __future__ import annotations

from typing import Any

from collect import config
from collect.api.transport import RequestError, Response, Retries, Transport
from collect.domain import TRON_USDT, tron_hex20

DELAY = 1.2         # seconds between two calls
TIMEOUT = 30
ATTEMPTS = 6


def wait_retry_after(attempt: int, refusals: list[Response]) -> float:
    """5, 10, 15, ... s after a failed call; after a refusal the retry-after TronGrid names, else 10 s doubling with
    each attempt, at most 10 minutes."""
    if not refusals:
        return 5 * (attempt + 1)
    return min(int(refusals[-1].headers.get("retry-after") or 0) or 10 * 2 ** attempt, 600)


def wait_doubling(attempt: int, refusals: list[Response]) -> float:
    """5, 10, 15, ... s after a failed call; after a refusal 10 s doubling with each attempt."""
    if not refusals:
        return 5 * (attempt + 1)
    return 10 * 2 ** attempt


TRANSACTION_RETRIES = Retries(ATTEMPTS, wait_retry_after, errors=(RequestError,),
                              message="    TronGrid refused, waiting {wait} s")
PAGE_RETRIES = Retries(ATTEMPTS, wait_retry_after, errors=(Exception,))
CALL_RETRIES = Retries(ATTEMPTS, wait_doubling, errors=(Exception,))


class TronGrid:
    """TronGrid's wallet/ endpoints and its paged v1 lists."""

    def __init__(self, transport: Transport | None = None, base: str = config.TRON_API,
                 max_pages: int = config.TRON_MAX_PAGES) -> None:
        self.transport = transport or Transport(DELAY)
        self.base = base                # TronGrid's address, without a final /
        self.max_pages = max_pages      # pages of a v1 list at most; a list cut there is incomplete

    @property
    def calls(self) -> int:
        return self.transport.calls

    @property
    def retries(self) -> int:
        return self.transport.retries

    @property
    def delay(self) -> float:
        return self.transport.delay

    def transaction(self, tx_hash: str) -> dict[str, Any]:
        """TronGrid's gettransactionbyid for one hash; {} if Tron does not know it. Raises RuntimeError after six
        attempts."""
        response = self.transport.answer("POST", f"{self.base}/wallet/gettransactionbyid", TRANSACTION_RETRIES,
                                         json={"value": tx_hash}, timeout=TIMEOUT)
        if response is None:
            raise RuntimeError(f"TronGrid did not answer for {tx_hash}")
        return response.json() or {}

    def pages(self, path: str, params: dict[str, Any]) -> tuple[list[dict], bool]:
        """Items of a paged TronGrid v1 list (follows meta.links.next, at most max_pages pages) and whether the
        list is complete. Raises RuntimeError if a page never answers."""
        items, url, page_params, pages_read = [], f"{self.base}/v1/{path}", dict(params), 0
        while url:
            if pages_read == self.max_pages:
                return items, False
            pages_read += 1
            response = self.transport.answer("GET", url, PAGE_RETRIES, params=page_params, timeout=TIMEOUT)
            if response is None:
                raise RuntimeError(f"TronGrid did not answer: {url}")
            answer = response.json()
            items += answer.get("data") or []
            url, page_params = ((answer.get("meta") or {}).get("links") or {}).get("next"), None
        return items, True

    def contract(self, address: str) -> dict[str, Any]:
        """The answer of wallet/getcontract for one address ({} if it is not a contract). Raises RuntimeError after
        six attempts."""
        response = self.transport.answer("POST", f"{self.base}/wallet/getcontract", CALL_RETRIES,
                                         json={"value": address, "visible": True}, timeout=TIMEOUT)
        if response is None:
            raise RuntimeError(f"TronGrid did not answer: getcontract {address}")
        return response.json() or {}

    def usdt_blacklist_answer(self, address: str) -> dict[str, Any]:
        """The answer of a read-only call of isBlackListed(address) on Tether's USDT contract on Tron
        (wallet/triggerconstantcontract). Raises RuntimeError after six attempts."""
        response = self.transport.answer("POST", f"{self.base}/wallet/triggerconstantcontract", CALL_RETRIES,
                                         json={"owner_address": address, "contract_address": TRON_USDT,
                                               "function_selector": "isBlackListed(address)",
                                               "parameter": tron_hex20(address).rjust(64, "0"), "visible": True},
                                         timeout=TIMEOUT)
        if response is None:
            raise RuntimeError(f"TronGrid did not answer: isBlackListed {address}")
        return response.json()
