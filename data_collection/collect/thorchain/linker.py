"""The cached reads of the THORChain linkers (link_thorchain.py, link_tron_to_bitcoin.py): the memos of deposits on
Ethereum, the payout histories of Bitcoin addresses with the payouts in them, and the refunds on Ethereum.

Downloads are stored in <snapshot>/cache/thorchain/, so an interrupted run continues where it stopped (LinkerCaches).
The two linkers make one Linker for the window of their snapshot; it writes no other file.
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from collect import config
from collect.api.bitcoin import BitcoinApis
from collect.api.blockscout import Blockscout
from collect.cache import Cache, GzipJsonFiles
from collect.domain import now_iso
from collect.records.bitcoin import memo_of
from collect.records.ethereum import params_of, transfer_row
from collect.thorchain.memos import OUT_MEMO, memo_from_raw, text_memo

CACHE_VERSION = 2       # of the stored transactions of a sender (cache/thorchain/eth/); another version is read again


def deposit_record(item: dict[str, Any]) -> dict[str, str]:
    """Hash, receiver, time, memo, vault and asset of one transaction (an item of Blockscout's transaction lists)."""
    params = params_of(item.get("decoded_input"))
    raw = item.get("raw_input") or ""
    memo = params.get("memo")
    if memo is None:
        memo = memo_from_raw(raw) or text_memo(raw)
    return {"hash": item["hash"].lower(), "to": ((item.get("to") or {}).get("hash") or "").lower(),
            "timestamp": item.get("timestamp") or "", "memo": memo or "",
            "vault": str(params.get("vault") or "").lower(),
            "asset": str(params.get("asset") or "").lower(), "method": item.get("method") or ""}


def payouts_in(history: dict, address: str, deposits: set[str], prefix: str = "") -> list[tuple[str, dict]]:
    """The payouts in the Bitcoin history of a payout address (Linker.payout_history): each transaction with an output
    to the address whose memo is OUT:<hash of one of `deposits`>, as (that hash, the transaction with the address). The
    memo gives the hash in hex; `prefix` ("0x" on Ethereum) comes before it in `deposits`. A transaction that the
    history lists more than once is returned once."""
    found, seen = [], set()
    for transaction in history["txs"]:
        match = OUT_MEMO.match(transaction["memo"])
        if (match and prefix + match.group(1).lower() in deposits and transaction["outs"]
                and transaction["txid"] not in seen):
            seen.add(transaction["txid"])
            found.append((prefix + match.group(1).lower(), {**transaction, "address": address}))
    return found


def first_confirmed(payouts: list[dict]) -> int | None:
    """The block time (Unix seconds) of the first confirmed payout of a deposit, None while none is confirmed. The
    payouts are in time order, those not confirmed yet (no block time) first."""
    return next((payout["block_time"] for payout in payouts if payout["block_time"]), None)


@dataclass(frozen=True, slots=True)
class LinkerCaches:
    """The stores of the linkers. A damaged file counts as missing: its entry is downloaded again (btc_tx/ is only
    written here; the Bitcoin tracer reads it)."""
    sender_transactions: Cache  # eth/<sender>: the sender's transactions into a router or with a text memo
    deposits: Cache             # tx/<hash>: one deposit read alone
    payout_histories: Cache     # btc/<address>: short records of a payout address's Bitcoin transactions
    payouts: Cache              # btc_tx/<txid>: full Bitcoin payouts with an OUT: memo, read by the Bitcoin tracer
    refunds: Cache              # refunds/<sender>: transfers from a router back into the sender

    @classmethod
    def in_snapshot(cls, snapshot: Path) -> LinkerCaches:
        """The stores in <snapshot>/cache/thorchain/, with their folders made."""
        folders = [snapshot / "cache" / "thorchain" / name for name in ("eth", "tx", "btc", "btc_tx", "refunds")]
        for folder in folders:
            folder.mkdir(parents=True, exist_ok=True)
        return cls(*(GzipJsonFiles(folder, damaged_is_missing=True) for folder in folders))


class Linker:
    """The cached reads of the THORChain linkers inside one window (start, end): the memos of deposits on Ethereum
    (sender_txs, one_deposit, read_memos), the Bitcoin histories of payout addresses (payout_history) and the refunds
    from a router (refunds)."""

    def __init__(self, start: str, end: str, blockscout: Blockscout, bitcoin: BitcoinApis,
                 caches: LinkerCaches) -> None:
        self.start, self.end = start, end
        self.blockscout, self.bitcoin = blockscout, bitcoin
        self.caches = caches
        self.routers = {router.lower() for router in config.THORCHAIN_ROUTERS}
        self.started = time.time()

    def sender_txs(self, sender: str) -> dict[str, Any]:
        """The sender's own transactions into a router or with a text memo (50 per call; cached)."""
        stored = self.caches.sender_transactions.get(sender)
        if stored is None or stored.get("v") != CACHE_VERSION:
            try:
                items, complete = self.blockscout.get_items(f"addresses/{sender}/transactions", {"filter": "from"},
                                                            since=self.start, max_pages=config.MAX_PAGES)
            except RuntimeError as error:
                print(f"    ! skipped the transactions of {sender}: {error}", flush=True)
                return {"complete": False, "txs": []}
            records = [deposit_record(item) for item in items
                       if ((item.get("to") or {}).get("hash") or "").lower() in self.routers
                       or text_memo(item.get("raw_input") or "")]
            stored = {"v": CACHE_VERSION, "complete": complete, "txs": records}
            self.caches.sender_transactions.set(sender, stored)
        return stored

    def one_deposit(self, tx_hash: str) -> dict[str, str]:
        """Memo of one transaction read alone: its call data or input text, else the router's Deposit event (cached)."""
        record = self.caches.deposits.get(tx_hash)
        if record is None or "to" not in record:
            empty = {"hash": tx_hash, "to": "", "timestamp": "", "memo": "", "vault": "", "asset": "", "method": ""}
            try:
                transaction = self.blockscout.get(f"transactions/{tx_hash}") or {}
                record = deposit_record(transaction) if transaction.get("hash") else empty
                if not record["memo"]:
                    for log in (self.blockscout.get(f"transactions/{tx_hash}/logs") or {}).get("items") or []:
                        params = params_of(log.get("decoded"))
                        if (((log.get("address") or {}).get("hash") or "").lower() in self.routers
                                and params.get("memo")):
                            record.update(memo=params["memo"], asset=str(params.get("asset") or "").lower())
                            break
            except RuntimeError as error:
                print(f"    ! skipped transaction {tx_hash}: {error}", flush=True)
                return empty
            self.caches.deposits.set(tx_hash, record)
        return record

    def payout_history(self, address: str, since: int) -> dict[str, Any]:
        """Bitcoin transactions of a payout address back to `since` (Unix seconds), as short records (cached).
        Full transactions with an OUT: memo are also kept in cache/thorchain/btc_tx/ for the Bitcoin tracer."""
        stored = self.caches.payout_histories.get(address)
        if stored is None or stored["since"] > since:
            try:
                transactions, complete = self.bitcoin.address_history(address, since, config.MAX_PAGES)
            except RuntimeError as error:
                print(f"    ! skipped the history of {address}: {error}", flush=True)
                return {"since": since, "complete": False, "txs": []}
            rows = []
            for transaction in transactions:
                memo = memo_of(transaction)
                outs = [[i, output["value"]] for i, output in enumerate(transaction["vout"])
                        if output.get("scriptpubkey_address") == address]
                rows.append({"txid": transaction["txid"], "block_time": transaction["status"].get("block_time"),
                             "block": transaction["status"].get("block_height"), "memo": memo, "outs": outs})
                if OUT_MEMO.match(memo) and outs:
                    self.caches.payouts.set(transaction["txid"], transaction)
            stored = {"since": since, "complete": complete, "fetched_at": now_iso(), "txs": rows}
            self.caches.payout_histories.set(address, stored)
        return stored

    def refunds(self, sender: str, tokens_too: bool) -> dict[str, Any]:
        """Transfers from a router into the sender inside the window, each with the memo of its router call (cached)."""
        stored = self.caches.refunds.get(sender)
        if stored is None:
            found, complete = {}, True
            endpoints = [("internal", "internal-transactions", {})]
            if tokens_too:
                endpoints.append(("token", "token-transfers", {"type": "ERC-20"}))
            for kind, endpoint, extra in endpoints:
                try:
                    items, ok = self.blockscout.get_items(f"addresses/{sender}/{endpoint}", {"filter": "to", **extra},
                                                          since=self.start, max_pages=config.MAX_PAGES)
                except RuntimeError as error:
                    print(f"    ! skipped {endpoint} of {sender}: {error}", flush=True)
                    items, ok = [], False
                complete &= ok
                for item in items:
                    row = transfer_row(item, kind)
                    if (row and row["src"] in self.routers and row["dst"] == sender
                            and self.start <= row["timestamp"] < self.end):
                        refund = found.setdefault(row["tx_hash"], {"tx": row["tx_hash"], "timestamp": row["timestamp"],
                                                                   "symbol": row["symbol"], "amount": 0.0, "memo": ""})
                        refund["amount"] += row["amount"]
            for refund in found.values():
                try:
                    refund["memo"] = params_of((self.blockscout.get(f"transactions/{refund['tx']}") or {})
                                               .get("decoded_input")).get("memo") or ""
                except RuntimeError as error:
                    print(f"    ! skipped the memo of {refund['tx']}: {error}", flush=True)
                    complete = False
            stored = {"complete": complete, "items": list(found.values())}
            if complete:
                self.caches.refunds.set(sender, stored)
        return stored

    def read_memos(self, senders: list[str], records: dict[str, dict], label: str) -> None:
        """Adds the deposit records of the senders' own transactions to `records`, by transaction hash (the first
        record of a hash stays)."""
        for i, sender in enumerate(senders, 1):
            for record in self.sender_txs(sender)["txs"]:
                records.setdefault(record["hash"], record)
            if i % 50 == 0 or i == len(senders):
                print(f"  memos ({label}): {i}/{len(senders)} senders, {self.blockscout.calls} Blockscout calls, "
                      f"{time.time() - self.started:.0f} s", flush=True)
