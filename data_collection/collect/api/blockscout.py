"""Downloads from the free Blockscout API for Ethereum (https://eth.blockscout.com, no key needed).

Every request goes through Blockscout.get(). It waits DELAY seconds between calls (the free limit is about 180 calls
a minute), tries again after failures, rate limits and server errors (RETRIES), and counts calls. Optional: a personal
key for a higher limit, by default from the environment variable BLOCKSCOUT_API_KEY. Messages and errors show *** in
place of its value.

No file is read or written here; the rows and labels of the answers are made in collect/records/ethereum.py. The
scripts that read Ethereum make one Blockscout per run and pass it to the code that needs it.
"""
from __future__ import annotations

import os
from typing import Any

from collect.api.transport import HTTPError, Response, Retries, Transport
from collect.domain import iso_of, unix
from collect.records.ethereum import meta_of, transfer_row

BASE = "https://eth.blockscout.com"
DELAY = 0.4         # seconds between two calls (the free limit is 180 per minute)
TIMEOUT = 120       # some endpoints (internal transfers of older data) need tens of seconds
ATTEMPTS = 5


def wait_before_next_attempt(attempt: int, refusals: list[Response]) -> float:
    """5, 10, 15, 20 or 25 s after a failed call. After a refusal the time until Blockscout's limit resets (header
    x-ratelimit-reset, in milliseconds), but at least as long and at most 16 minutes."""
    if not refusals:
        return 5 * (attempt + 1)
    reset_s = int(refusals[-1].headers.get("x-ratelimit-reset") or 0) / 1000
    return min(max(reset_s, 5 * (attempt + 1)), 960)


RETRIES = Retries(ATTEMPTS, wait_before_next_attempt, message="    rate limit reached, waiting {wait:.0f} s")
KEY_VARIABLE = "BLOCKSCOUT_API_KEY"     # the environment variable that holds a personal key


ENDPOINTS = [("native", "transactions", {}),
             ("internal", "internal-transactions", {}),
             ("token", "token-transfers", {"type": "ERC-20"})]


class Blockscout:
    """Blockscout's v2 API and its Etherscan-style endpoint, with the numbers of blocks it has looked up."""

    def __init__(self, transport: Transport | None = None, api_key: str | None = None) -> None:
        """api_key: a personal key, sent with every request; None takes the value of the environment variable
        BLOCKSCOUT_API_KEY, and no key is sent if that is not set or empty."""
        self.transport = transport or Transport(DELAY)
        self.api_key = os.environ.get(KEY_VARIABLE) if api_key is None else api_key
        self.blocks: dict[tuple[str, str], int] = {}       # (ISO time, 'before' or 'after') -> block number

    @property
    def calls(self) -> int:
        return self.transport.calls

    @property
    def retries(self) -> int:
        return self.transport.retries

    def without_key(self, text: str) -> str:
        """`text` with the value of the personal key replaced by ***."""
        return text.replace(self.api_key, "***") if self.api_key else text

    def get(self, path: str, params: dict[str, Any] | None = None, etherscan_style: bool = False) -> Any:
        """JSON of BASE/api/v2/<path>, or of the Etherscan-style BASE/api?... endpoint.
        Returns None for 404, raises HTTPError for another error status and RuntimeError after five failed attempts.
        A True or False among the params is sent as true or false."""
        url = f"{BASE}/api" if etherscan_style else f"{BASE}/api/v2/{path}"
        params = {key: str(value).lower() if isinstance(value, bool) else value
                  for key, value in (params or {}).items()}
        if self.api_key:
            params["apikey"] = self.api_key
        response = self.transport.answer("GET", url, RETRIES, params=params, timeout=TIMEOUT)
        if response is None:
            raise RuntimeError(self.without_key(f"no answer after {ATTEMPTS} attempts: {url} {params}"))
        if response.status_code == 404:
            return None
        try:
            response.raise_for_status()
        except HTTPError as error:                # its text names the URL, with the key among the parameters
            raise HTTPError(self.without_key(str(error)), response=response) from None
        return response.json()

    def get_items(self, path: str, params: dict[str, Any], since: str, max_pages: int) -> tuple[list[dict], bool]:
        """Items of a paged list endpoint (newest first), until they are older than `since`.
        Returns (items, complete); complete is False when max_pages was reached first."""
        items, params = [], dict(params)
        for _ in range(max_pages):
            answer = self.get(path, params)
            if answer is None:
                return items, True
            page = answer.get("items") or []
            items += page
            next_page = answer.get("next_page_params")
            if not next_page or not page or (page[-1].get("timestamp") or "") < since:
                return items, True
            params.update(next_page)
        return items, False

    def block_at(self, timestamp: str, closest: str) -> int:
        """Number of the block at an ISO time (Etherscan-style getblocknobytime; closest is 'before' or 'after';
        cached)."""
        key = (timestamp, closest)
        if key not in self.blocks:
            seconds = unix(timestamp)
            answer = self.get("", {"module": "block", "action": "getblocknobytime", "timestamp": seconds,
                                   "closest": closest}, etherscan_style=True) or {}
            result = answer.get("result")
            self.blocks[key] = int(result["blockNumber"] if isinstance(result, dict) else result)
        return self.blocks[key]

    def internal_fallback(self, address: str, direction: str, start: str,
                          end: str) -> tuple[list[dict], dict[str, dict], bool]:
        """Internal ETH transfers of `address` from the Etherscan-style txlistinternal over the window's block range,
        for when the v2 endpoint does not answer (it waits for blocks Blockscout has not indexed yet). Rows as from
        transfer_row(); the meta of each counterparty from addresses/{a}, because this endpoint gives no contract
        flags."""
        answer = self.get("", {"module": "account", "action": "txlistinternal", "address": address,
                               "startblock": self.block_at(start, "after"), "endblock": self.block_at(end, "before"),
                               "sort": "asc"}, etherscan_style=True) or {}
        results = answer.get("result")
        if not isinstance(results, list) or not results:
            return [], {}, "No internal transactions found" in str(answer.get("message"))
        rows, meta = [], {}
        for item in results:
            src, dst = (item.get("from") or "").lower(), (item.get("to") or "").lower()
            timestamp = iso_of(int(item["timeStamp"]))
            amount = int(item.get("value") or 0) / 1e18
            mine = src == address if direction == "from" else dst == address
            if item.get("isError") == "1" or not mine or not dst or amount <= 0 or not (start <= timestamp < end):
                continue
            rows.append({"tx_hash": (item.get("transactionHash") or item.get("hash") or "").lower(),
                         "idx": item.get("index", ""), "kind": "internal", "timestamp": timestamp,
                         "block": int(item["blockNumber"]), "src": src, "dst": dst, "token": "", "symbol": "ETH",
                         "amount": amount})
            other = dst if direction == "from" else src
            if other not in meta:
                info = self.get(f"addresses/{other}") or {}
                meta[other] = (meta_of(info) if info else
                               {"is_contract": False, "delegated": False, "name": "", "tags": ""})
        meta.setdefault(address, {"is_contract": False, "delegated": False, "name": "", "tags": ""})
        return rows, meta, len(results) < 10000

    def transfers(self, address: str, direction: str, start: str, end: str,
                  max_pages: int) -> tuple[list[dict], dict[str, dict], bool]:
        """All ETH and ERC-20 transfers out of (direction='from') or into (direction='to') `address`
        with start <= timestamp < end. Returns (rows, meta of every address seen, complete)."""
        rows, meta, complete = [], {}, True
        for kind, endpoint, extra in ENDPOINTS:
            try:
                items, ok = self.get_items(f"addresses/{address}/{endpoint}", {"filter": direction, **extra},
                                           since=start, max_pages=max_pages)
            except RuntimeError as error:        # one endpoint that never answers must not stop the whole run
                if kind == "internal":
                    print(f"    ! {endpoint} of {address} did not answer; reading the Etherscan-style endpoint",
                          flush=True)
                    try:
                        more, more_meta, ok = self.internal_fallback(address, direction, start, end)
                    except RuntimeError as fallback_error:
                        print(f"    ! skipped {endpoint} of {address}: {fallback_error}", flush=True)
                        more, more_meta, ok = [], {}, False
                    rows += more
                    for other, other_meta in more_meta.items():
                        meta.setdefault(other, other_meta)
                    complete &= ok
                    continue
                print(f"    ! skipped {endpoint} of {address}: {error}", flush=True)
                items, ok = [], False
            complete &= ok
            for item in items:
                row = transfer_row(item, kind)
                if row and start <= row["timestamp"] < end:
                    rows.append(row)
                    for party in (item["from"], item["to"]):
                        meta.setdefault(party["hash"].lower(), meta_of(party))
        return rows, meta, complete

    def transfers_in_transaction(self, tx_hash: str) -> tuple[list[dict], dict[str, dict]]:
        """All ETH (internal) and ERC-20 transfers inside one transaction, plus address meta."""
        rows, meta = [], {}
        for kind, endpoint, extra in ENDPOINTS[1:]:
            items, _ = self.get_items(f"transactions/{tx_hash}/{endpoint}", extra, since="", max_pages=5)
            for item in items:
                row = transfer_row(item, kind)
                if row:
                    rows.append(row)
                    for party in (item["from"], item["to"]):
                        meta.setdefault(party["hash"].lower(), meta_of(party))
        return rows, meta

    def address_info(self, address: str) -> dict[str, Any]:
        """Contract flag, name, labels and transaction count of one address."""
        answer = self.get(f"addresses/{address}") or {}
        counters = self.get(f"addresses/{address}/counters") or {}
        info = meta_of(answer) if answer else {"is_contract": False, "delegated": False, "name": "", "tags": ""}
        info["n_transactions"] = int(counters.get("transactions_count") or 0)
        info["n_token_transfers"] = int(counters.get("token_transfers_count") or 0)
        # Blockscout's counters are sometimes not computed yet (0), so look at the other activity flags too.
        info["active"] = bool(info["n_transactions"] or info["n_token_transfers"] or answer.get("has_token_transfers")
                              or answer.get("has_logs") or int(answer.get("coin_balance") or 0) > 0)
        return info

    def logs(self, contract: str, topic0: str, from_block: int, to_block: int | str = "latest") -> list[dict]:
        """Event logs of one contract and event type between two blocks (Etherscan-style endpoint).
        This endpoint allows only about 10 calls per 15 minutes without a key, so it is used sparingly."""
        found, block = [], from_block
        while True:
            answer = self.get("", {"module": "logs", "action": "getLogs", "address": contract, "topic0": topic0,
                                   "fromBlock": block, "toBlock": to_block}, etherscan_style=True) or {}
            results = answer.get("result")
            if not isinstance(results, list) or not results:
                return found
            found += results
            if len(results) < 1000:         # the endpoint returns at most 1,000 logs per call
                return found
            block = int(results[-1]["blockNumber"], 16) + 1
