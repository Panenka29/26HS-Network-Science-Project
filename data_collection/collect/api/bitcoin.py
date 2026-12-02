"""Downloads from free Bitcoin APIs in Esplora format (https://github.com/Blockstream/esplora/blob/master/API.md),
no key needed: the first API (by default config.BITCOIN_API), and the fallback (config.BITCOIN_API_FALLBACK) when the
first refuses or does not answer.

Every request goes through BitcoinApis.get(). It waits DELAY seconds between calls, tries again after failures, rate
limits and server errors (RETRIES), and counts calls and the answers of each API.

No file is read or written here. The scripts that read Bitcoin (step2_trace_bitcoin.py, the THORChain linkers,
watch_holdings.py) make one BitcoinApis per run and pass it to the code that needs it.
"""
from __future__ import annotations

from typing import Any

from collect import config
from collect.api.transport import Response, Retries, Transport

DELAY = 0.5         # seconds between two calls
TIMEOUT = 30
ATTEMPTS = 10


def wait_after_round(attempt: int, refusals: list[Response]) -> float:
    """After a round in which no API answered: the longest retry-after that a refusing API named, else 15 s doubling
    with each round; at most 10 minutes."""
    retry_after = 0
    for response in refusals:
        retry_after = max(retry_after, int(response.headers.get("retry-after") or 0))
    return min(retry_after or 15 * 2 ** attempt, 600)


RETRIES = Retries(ATTEMPTS, wait_after_round, message="    no Bitcoin API answered, waiting {wait} s")


class BitcoinApis:
    """Two Bitcoin APIs, asked in their order, and how many answers each one gave."""

    def __init__(self, transport: Transport | None = None, first: str = config.BITCOIN_API,
                 fallback: str = config.BITCOIN_API_FALLBACK) -> None:
        self.transport = transport or Transport(DELAY)
        # base URLs; no fallback if it is '' or the same as the first
        self.apis = [first] + [api for api in [fallback] if api and api != first]
        self.answers_by_api: dict[str, int] = {}    # base URL -> answers that were not refused

    @property
    def calls(self) -> int:
        return self.transport.calls

    @property
    def retries(self) -> int:
        return self.transport.retries

    def get(self, path: str) -> Any:
        """JSON of <API>/<path>: asks the first API, and the fallback in the same round when the first refuses (429),
        fails (5xx) or does not answer. Returns None for 400 and 404. When no API answered in a round it waits
        retry-after seconds, else 15 s doubling up to 600 s, and raises RuntimeError after ATTEMPTS rounds."""
        api_of = {f"{base}/{path}": base for base in self.apis}
        found = self.transport.first_answer("GET", list(api_of), RETRIES, timeout=TIMEOUT)
        if found is None:
            raise RuntimeError(f"no answer after {ATTEMPTS} rounds: {path}")
        url, response = found
        base = api_of[url]
        self.answers_by_api[base] = self.answers_by_api.get(base, 0) + 1
        if response.status_code in (400, 404):
            return None
        response.raise_for_status()
        return response.json()

    def address_history(self, address: str, since: int, max_pages: int) -> tuple[list[dict], bool]:
        """Confirmed transactions of an address, newest first, back to block time `since` (Unix seconds).
        The API returns 25 per page. Returns (transactions, complete); complete is False when max_pages was reached
        first."""
        transactions, path = [], f"address/{address}/txs/chain"
        for _ in range(max_pages):
            page = self.get(path) or []
            transactions += page
            if len(page) < 25 or page[-1]["status"].get("block_time", 0) < since:
                return transactions, True
            path = f"address/{address}/txs/chain/{page[-1]['txid']}"
        return transactions, False

    def pause(self, seconds: float) -> None:
        """Wait before the next request, in addition to the pause between calls."""
        self.transport.sleep(seconds)
