"""Downloads from free Bitcoin APIs in Esplora format (https://github.com/Blockstream/esplora/blob/master/API.md),
no key needed: the first API (by default config.BITCOIN_API), and the fallback (config.BITCOIN_API_FALLBACK) when the
first refuses or does not answer, or, in an address history, when a page after the first is missing.

Every request goes through BitcoinApis.get(). It waits DELAY seconds between calls, tries again after failures, rate
limits and server errors (RETRIES; the pages of an address history with two APIs follow the rules of
BitcoinApis.address_history), and counts calls and the answers of each API.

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
LATER_PAGE_ATTEMPTS = 3     # rounds for a page after the first of an address history, on the API of its scan


def wait_after_round(attempt: int, refusals: list[Response]) -> float:
    """After a round in which no API answered: the longest retry-after that a refusing API named, else 15 s doubling
    with each round; at most 10 minutes."""
    retry_after = 0
    for response in refusals:
        retry_after = max(retry_after, int(response.headers.get("retry-after") or 0))
    return min(retry_after or 15 * 2 ** attempt, 600)


RETRIES = Retries(ATTEMPTS, wait_after_round, message="    no Bitcoin API answered, waiting {wait} s")


def scan_retries(attempts: int, refusals: list[Response]) -> Retries:
    """`attempts` rounds of calls for one page of a scan on one API, with the waits of RETRIES after a round (0 s when
    `attempts` is 1); the refusing answers are added to `refusals`."""
    def wait(attempt: int, answers: list[Response]) -> float:
        refusals.extend(answers)
        return wait_after_round(attempt, answers) if attempts > 1 else 0
    return Retries(attempts, wait, message="    the API of this address history did not answer, waiting {wait} s")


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

    def get(self, path: str, apis: list[str] | None = None, retries: Retries = RETRIES) -> Any:
        """JSON of <API>/<path>: asks the first API, and the fallback in the same round when the first refuses (429),
        fails (5xx) or does not answer; with `apis`, only those. Returns None for 400 and 404. With the default
        `retries` (RETRIES) it waits after a round in which no API answered (retry-after seconds, else 15 s doubling up
        to 600 s) and raises RuntimeError after ATTEMPTS rounds; with other `retries`, after their rounds."""
        api_of = {f"{base}/{path}": base for base in (self.apis if apis is None else apis)}
        found = self.transport.first_answer("GET", list(api_of), retries, timeout=TIMEOUT)
        if found is None:
            raise RuntimeError(f"no answer after {retries.attempts} rounds: {path}")
        url, response = found
        base = api_of[url]
        self.answers_by_api[base] = self.answers_by_api.get(base, 0) + 1
        if response.status_code in (400, 404):
            return None
        response.raise_for_status()
        return response.json()

    def address_history(self, address: str, since: int, max_pages: int) -> tuple[list[dict], bool]:
        """Confirmed transactions of an address, newest first, back to block time `since` (Unix seconds; the last page
        read can hold older ones), each transaction once. All pages of a scan come from one API; the API returns 25
        per page. Returns (transactions, complete); complete is False when max_pages was reached first.

        With one API, each page is asked with RETRIES, and a missing page after the first (400, 404) raises
        RuntimeError at once. With two, a scan asks its first page in one round and each later page in up to
        LATER_PAGE_ATTEMPTS rounds, with the waits of RETRIES; when the API does not answer a page, or a page after the
        first is missing, the scan starts again on the next API. After a round over both APIs it waits as get does and
        starts again, and raises RuntimeError after ATTEMPTS such rounds. When every call of a round was answered (a
        later page was missing on each API), it raises that RuntimeError at once."""
        if len(self.apis) == 1:
            return self.history_from(self.apis[0], address, since, max_pages, RETRIES, RETRIES)
        for attempt in range(ATTEMPTS):
            refusals: list[Response] = []
            failed_calls = self.retries
            for base in self.apis:
                try:
                    return self.history_from(base, address, since, max_pages, scan_retries(1, refusals),
                                             scan_retries(LATER_PAGE_ATTEMPTS, refusals))
                except RuntimeError as error:
                    last_error = error
            if self.retries == failed_calls:
                raise last_error
            wait = wait_after_round(attempt, refusals)
            if wait > 30:
                print(RETRIES.message.format(wait=wait), flush=True)
            self.pause(wait)
        raise RuntimeError(f"no answer after {ATTEMPTS} rounds: address/{address}/txs/chain")

    def history_from(self, base: str, address: str, since: int, max_pages: int, first: Retries,
                     later: Retries) -> tuple[list[dict], bool]:
        """address_history from the API `base` alone, its first page asked with `first`, each later page with `later`:
        each next page starts after the last transaction of the page before; a transaction listed again is left out.
        A missing page after the first (400, 404) raises RuntimeError."""
        transactions, seen, path = [], set(), f"address/{address}/txs/chain"
        for page_number in range(max_pages):
            page = self.get(path, [base], later if page_number else first)
            if page is None and page_number > 0:
                raise RuntimeError(f"no page (400 or 404): {base}/{path}")
            page = page or []
            for transaction in page:
                if transaction["txid"] not in seen:
                    seen.add(transaction["txid"])
                    transactions.append(transaction)
            if len(page) < 25 or page[-1]["status"].get("block_time", 0) < since:
                return transactions, True
            path = f"address/{address}/txs/chain/{page[-1]['txid']}"
        return transactions, False

    def pause(self, seconds: float) -> None:
        """Wait before the next request, in addition to the pause between calls."""
        self.transport.sleep(seconds)
