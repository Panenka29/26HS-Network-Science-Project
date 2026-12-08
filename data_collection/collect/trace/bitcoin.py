"""Step 2 on Bitcoin (step2_trace_bitcoin.py): the stolen outputs followed from transaction to transaction, the share
of stolen value in every output, and the files it writes. Downloads from the Bitcoin APIs are kept in
<snapshot>/cache/ (BitcoinCaches). The rules of what is an exit, a CoinJoin and change are in collect/rules.py; a sender
of the start outputs is a bridge exit by BitcoinTracer.exit_of.

Reads the Bitcoin rows of seeds.csv, or the start outputs of --start-from (and the payouts that a THORChain linker
stored next to that list); writes transfers.csv, outputs.csv, addresses.csv, clusters.csv, bridge_memos.csv and
run_info.json into bitcoin_until_<end>[_<tag>]/. step2_trace_bitcoin.py calls run(args, bitcoin, folders).
"""
from __future__ import annotations

import argparse
import heapq
import json
import time
from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from collect import config, fields
from collect.api.bitcoin import BitcoinApis
from collect.cache import Cache, GzipJsonFiles, JsonMapping
from collect.csv_files import read_csv, write_csv
from collect.domain import SAT, iso, iso_of, now_iso
from collect.folders import Folders
from collect.records.bitcoin import in_address, memo_of, when
from collect.rules import bitcoin_exit_type, change_flag, is_coinjoin
from collect.snapshots import Seeds, read_seeds, seed_files_used, window_until_now
from collect.thorchain.memos import DEPOSIT_MEMO

NEVER = 1 << 62


@dataclass(frozen=True, slots=True)
class BitcoinCaches:
    """The stores of the Bitcoin tracer. A damaged file stops the run."""
    transactions: Cache     # tx/<txid>: a confirmed transaction
    outspends: Cache        # outspends/<txid>: how the outputs of a transaction were spent, and when that was asked
    histories: Cache        # history/<address>: a seed's transactions inside the window, and when they were asked
    address_info: Cache     # address_info.json, <address>: its number of transactions, and when that was asked
    linker_payouts: Cache | None = None     # full payouts stored by a THORChain linker next to the start list (read)

    @classmethod
    def in_snapshot(cls, snapshot: Path, start_from: Path | None = None) -> BitcoinCaches:
        """The stores in <snapshot>/cache/, with their folders made and address_info.json read. With a start list,
        also the payouts in <folder of the list>/cache/thorchain/btc_tx/, if that folder exists."""
        folder = snapshot / "cache"
        for name in ("tx", "outspends", "history"):
            (folder / name).mkdir(parents=True, exist_ok=True)
        payouts = start_from.parent / "cache" / "thorchain" / "btc_tx" if start_from else None
        return cls(GzipJsonFiles(folder / "tx"), GzipJsonFiles(folder / "outspends"), GzipJsonFiles(folder / "history"),
                   JsonMapping(folder / "address_info.json"),
                   GzipJsonFiles(payouts) if payouts and payouts.exists() else None)


class BitcoinTracer:
    """The Bitcoin walk of one snapshot. It keeps the transactions it has read, how their outputs were spent and the
    outputs it started from. run() follows the spending transactions round by round; the rows of the files (transfers,
    outputs, addresses, clusters, memos) are made from what it read, with the stolen share of every output."""

    def __init__(self, start: datetime, end: datetime, snapshot: Path, bitcoin: BitcoinApis, caches: BitcoinCaches,
                 seeds: Seeds, start_from: Path | None = None, start_rows: Sequence[dict[str, str]] = ()) -> None:
        """start_from: a csv of start outputs (txid, vout, optional source_label) to start from instead of the seeds;
        start_rows: its rows."""
        self.start, self.end = iso(start), iso(end)
        self.bitcoin = bitcoin
        self.start_s, self.end_s = int(start.timestamp()), int(end.timestamp())
        self.snapshot = snapshot
        self.caches = caches
        self.roles, self.seed_source = seeds.roles, seeds.sources
        self.min_expand = config.MIN_USD_TO_EXPAND / config.BTC_PRICE_USD * SAT     # in satoshi
        self.min_edge = config.MIN_USD_EDGE / config.BTC_PRICE_USD * SAT            # in satoshi
        self.transactions, self.spends = {}, {}
        self.start_outputs, self.followed, self.cut = set(), set(), set()
        self.incomplete_seeds = set()
        self.start_from, self.start_rows, self.start_sources = start_from, list(start_rows), {}
        self.started = time.time()

    # ---------- downloads (cached) ----------
    def fetch_tx(self, txid: str) -> dict[str, Any]:
        """One transaction with its inputs (and the outputs they spend) and outputs. Confirmed ones never change."""
        transaction = self.caches.transactions.get(txid)
        if transaction is None and self.caches.linker_payouts is not None:
            transaction = self.caches.linker_payouts.get(txid)
            if transaction is not None:
                self.caches.transactions.set(txid, transaction)
        if transaction is None:
            transaction = self.bitcoin.get(f"tx/{txid}")
            if transaction is None:
                raise RuntimeError(f"transaction not found: {txid}")
            if transaction["status"].get("confirmed"):
                self.caches.transactions.set(txid, transaction)
        self.transactions[txid] = transaction
        return transaction

    def outspends(self, txid: str) -> list[dict]:
        """For each output of a transaction: spent or not, by which transaction and when.
        A cached answer is reused if every output was spent and confirmed, or if it was fetched after the window end."""
        if txid not in self.spends:
            stored = self.caches.outspends.get(txid)
            final = stored is not None and (stored["fetched_at"] >= self.end or all(
                spend.get("spent") and (spend.get("status") or {}).get("confirmed") for spend in stored["spends"]))
            if not final:
                stored = {"fetched_at": now_iso(), "spends": self.bitcoin.get(f"tx/{txid}/outspends") or []}
                self.caches.outspends.set(txid, stored)
            self.spends[txid] = stored["spends"]
        return self.spends[txid]

    def address_info(self, address: str) -> dict[str, Any]:
        """Number of transactions of an address in its whole history (cached, one API call)."""
        if not self.caches.address_info.contains(address):
            answer = self.bitcoin.get(f"address/{address}") or {}
            self.caches.address_info.set(address, {"n_tx": int((answer.get("chain_stats") or {}).get("tx_count") or 0),
                                                   "fetched_at": now_iso()})
        return self.caches.address_info.get(address)

    def transaction_count(self, address: str) -> int:
        """Number of transactions of an address in its whole history (address_info)."""
        return self.address_info(address)["n_tx"]

    def history(self, address: str) -> list[dict]:
        """Confirmed transactions of a seed inside the window. Refetched if the cached copy is older than the window end."""
        stored = self.caches.histories.get(address)
        if stored is None or stored["fetched_at"] < self.end:
            transactions, complete = self.bitcoin.address_history(address, self.start_s, config.MAX_PAGES)
            stored = {"fetched_at": now_iso(), "complete": complete,
                      "txs": [transaction for transaction in transactions
                              if self.start_s <= transaction["status"].get("block_time", 0) < self.end_s]}
            self.caches.histories.set(address, stored)
        if not stored["complete"]:
            self.incomplete_seeds.add(address)
        return stored["txs"]

    # ---------- the stolen share ----------
    def time_order(self) -> list[str]:
        """The downloaded transactions so that every transaction comes after those whose outputs it spends."""
        parents = {txid: {tx_input["txid"] for tx_input in self.transactions[txid]["vin"]} & self.transactions.keys()
                   for txid in self.transactions}
        children = defaultdict(list)
        for txid, parent_ids in parents.items():
            for parent in parent_ids:
                children[parent].append(txid)
        order_key = {txid: (self.transactions[txid]["status"].get("block_height") or NEVER, txid)
                     for txid in self.transactions}
        waiting = {txid: len(parent_ids) for txid, parent_ids in parents.items()}
        heap = [order_key[txid] for txid in self.transactions if waiting[txid] == 0]
        heapq.heapify(heap)
        order = []
        while heap:
            _, txid = heapq.heappop(heap)
            order.append(txid)
            for child in children[txid]:
                waiting[child] -= 1
                if waiting[child] == 0:
                    heapq.heappush(heap, order_key[child])
        return order

    def propagate(self) -> tuple[dict[tuple[str, int], float], dict[str, int], dict[str, float]]:
        """Stolen value in satoshi of every output, the hop of every transaction and its stolen input value."""
        stolen, hop, stolen_in = {}, {}, {}
        for txid in self.time_order():
            transaction = self.transactions[txid]
            total = sum(tx_input["prevout"]["value"] for tx_input in transaction["vin"])
            parts = [(stolen.get((tx_input["txid"], tx_input["vout"]), 0), tx_input["txid"])
                     for tx_input in transaction["vin"]]
            stolen_in[txid] = sum(share for share, _ in parts)
            parent_hops = [hop[parent] for share, parent in parts if share > 0]
            hop[txid] = 1 + min(parent_hops) if parent_hops else 0
            stop = stolen_in[txid] > 0 and is_coinjoin(transaction)
            for i, output in enumerate(transaction["vout"]):
                if (txid, i) in self.start_outputs:
                    stolen[(txid, i)] = output["value"]
                elif stolen_in[txid] > 0 and not stop and total:
                    stolen[(txid, i)] = output["value"] * stolen_in[txid] / total
        return stolen, hop, stolen_in

    # ---------- what is an exit ----------
    def exit_of(self, address: str, transaction: dict[str, Any]) -> str:
        """Exit type of an address that received stolen coins in `transaction` ('' if it is followed): bridge in every
        transaction for a sender of the start outputs (start_sources, the THORChain vaults that paid them) without a
        role in the seed files; else rules.bitcoin_exit_type, which reads the address's number of transactions only
        when its rule needs it."""
        if address in self.start_sources and address not in self.roles:
            return "bridge"
        return bitcoin_exit_type(address, transaction, self.roles, self.transaction_count)

    def spent_in_window(self, txid: str, i: int) -> tuple[str, int | None]:
        """(the transaction that spent output i of `txid`, its block time) if that happened inside the window and is
        confirmed, else ('', None)."""
        spend = self.spends.get(txid, [])[i] if i < len(self.spends.get(txid, [])) else {}
        status = spend.get("status") or {}
        if spend.get("spent") and status.get("confirmed") and status.get("block_time", NEVER) < self.end_s:
            return spend["txid"], status["block_time"]
        return "", None

    # ---------- the walk ----------
    def run(self) -> None:
        """The start outputs, then rounds: the stolen value of every output, and the spending transactions to follow
        next, up to BTC_MAX_TXS followed in all; until no transaction is left to follow or the cap is reached."""
        if self.start_from:
            self.read_start_outputs()
        else:
            self.seed_outputs()
        round_number = 0
        while True:
            spenders = self.next_spenders()
            if not spenders:
                break
            spenders = self.within_cap(spenders)
            for spender in spenders:
                self.fetch_tx(spender)
                self.followed.add(spender)
            round_number += 1
            print(f"  round {round_number}: followed {len(spenders)} spending transactions ({len(self.followed)} in "
                  f"total), {self.bitcoin.calls} API calls, {time.time() - self.started:.0f} s", flush=True)
            if self.cut:
                print(f"  ! BTC_MAX_TXS = {config.BTC_MAX_TXS} reached: {len(self.cut)} spending transactions not followed")
                break
        self.stolen, self.hop, self.stolen_in = self.propagate()

    def read_start_outputs(self) -> None:
        """The outputs of the --start-from file that were paid inside the window and hold at least min_edge; the
        senders of their transactions get the file's source label (start_sources)."""
        for n, row in enumerate(self.start_rows, 1):
            transaction = self.fetch_tx(row["txid"])
            output = transaction["vout"][int(row["vout"])]
            if (self.start_s <= transaction["status"].get("block_time", 0) < self.end_s
                    and output["value"] >= self.min_edge):
                self.start_outputs.add((row["txid"], int(row["vout"])))
                for tx_input in transaction["vin"]:
                    self.start_sources[in_address(tx_input)] = row.get("source_label") or "paid a start output"
            if n % 1000 == 0:
                print(f"  start outputs: {n}/{len(self.start_rows)} read, {self.bitcoin.calls} API calls, "
                      f"{time.time() - self.started:.0f} s", flush=True)
        print(f"  {len(self.start_outputs)} start outputs from {self.start_from.name} in "
              f"{len(self.transactions)} transactions inside the window", flush=True)

    def seed_outputs(self) -> None:
        """The outputs of at least min_edge that the Bitcoin seeds received inside the window (their histories)."""
        seeds = sorted(address for address, role in self.roles.items() if role == "seed")
        for seed in seeds:
            for transaction in self.history(seed):
                self.transactions[transaction["txid"]] = transaction
                for i, output in enumerate(transaction["vout"]):
                    if output.get("scriptpubkey_address") == seed and output["value"] >= self.min_edge:
                        self.start_outputs.add((transaction["txid"], i))
        print(f"  {len(seeds)} Bitcoin seeds received {len(self.start_outputs)} outputs in "
              f"{len(self.transactions)} transactions inside the window", flush=True)

    def next_spenders(self) -> list[str]:
        """The transactions not read yet that spend, inside the window, an output worth following: one with at least
        min_expand of stolen value whose address is not an exit. The most stolen value first. Reads the spends of
        every transaction with such an output (outspends)."""
        stolen, hop, _ = self.propagate()
        with_big_outputs = sorted({txid for (txid, i), share in stolen.items() if share >= self.min_expand})
        for txid in with_big_outputs:
            self.outspends(txid)
        to_follow = defaultdict(float)
        for (txid, i), share in sorted(stolen.items()):
            address = self.transactions[txid]["vout"][i].get("scriptpubkey_address")
            if share < self.min_expand or not address or self.exit_of(address, self.transactions[txid]):
                continue
            spender, _ = self.spent_in_window(txid, i)
            if spender and spender not in self.transactions:
                to_follow[spender] += share
        return sorted(to_follow, key=lambda spender: (-to_follow[spender], spender))

    def within_cap(self, spenders: list[str]) -> list[str]:
        """The first transactions of `spenders`, as many as BTC_MAX_TXS still allows to follow; the others go to
        self.cut."""
        room = config.BTC_MAX_TXS - len(self.followed)
        if len(spenders) > room:
            self.cut.update(spenders[room:])
            spenders = spenders[:room]
        return spenders

    # ---------- results ----------
    def transfers(self) -> list[dict[str, Any]]:
        """The rows of transfers.csv: in each transaction with stolen inputs, every input address pays every output its
        share of the stolen value (in a CoinJoin-like transaction: the address coinjoin:<txid>)."""
        rows = []
        for txid, transaction in self.transactions.items():
            total = sum(tx_input["prevout"]["value"] for tx_input in transaction["vin"])
            sources = defaultdict(float)
            if self.stolen_in[txid] > 0:
                for tx_input in transaction["vin"]:
                    share = self.stolen.get((tx_input["txid"], tx_input["vout"]), 0)
                    if share:
                        sources[in_address(tx_input)] += share
            elif any((txid, i) in self.start_outputs for i in range(len(transaction["vout"]))):
                for tx_input in transaction["vin"]:
                    sources[in_address(tx_input)] += tx_input["prevout"]["value"]
            else:
                continue
            base = {"tx_hash": txid, "kind": "btc", "timestamp": when(transaction),
                    "block": transaction["status"].get("block_height"), "token": "", "symbol": "BTC",
                    "hop": self.hop[txid], "via": "", "chain": "bitcoin", "memo": memo_of(transaction)}
            if self.stolen_in[txid] > 0 and is_coinjoin(transaction):
                for source, share in sources.items():
                    rows.append({**base, "idx": "", "src": source, "dst": f"coinjoin:{txid}", "amount": share / SAT,
                                 "usd": round(share / SAT * config.BTC_PRICE_USD, 2), "change": ""})
                continue
            in_addresses = {in_address(tx_input) for tx_input in transaction["vin"]}
            for i, output in enumerate(transaction["vout"]):
                receiver = output.get("scriptpubkey_address")
                if not receiver or (self.stolen_in[txid] == 0 and (txid, i) not in self.start_outputs):
                    continue
                for source, share in sources.items():
                    amount = output["value"] * share / total
                    if source == receiver or amount < self.min_edge:
                        continue
                    rows.append({**base, "idx": i, "src": source, "dst": receiver, "amount": amount / SAT,
                                 "usd": round(amount / SAT * config.BTC_PRICE_USD, 2),
                                 "change": change_flag(transaction, i, in_addresses)})
        return sorted(rows, key=lambda row: (row["timestamp"], row["tx_hash"], str(row["idx"]), row["src"]))

    def outputs(self) -> list[dict[str, Any]]:
        """The rows of outputs.csv: every output with at least min_edge of stolen value, and what became of it."""
        rows = []
        for (txid, i), share in self.stolen.items():
            if share < self.min_edge:
                continue
            transaction, output = self.transactions[txid], self.transactions[txid]["vout"][i]
            address = output.get("scriptpubkey_address") or output.get("scriptpubkey_type", "")
            spender, spent_at = self.spent_in_window(txid, i)
            if share < self.min_expand:
                state = "small"
            elif output.get("scriptpubkey_address") and self.exit_of(address, transaction):
                state = "exit"
            elif spender in self.followed or spender in self.transactions:
                state = "followed"
            elif spender in self.cut:
                state = "not_followed_cap"
            elif txid in self.spends and not spender:
                state = "held"
            else:
                state = "unknown"
            rows.append({"txid": txid, "vout": i, "address": address, "btc": output["value"] / SAT,
                         "stolen_btc": round(share / SAT, 8), "created_at": when(transaction),
                         "block": transaction["status"].get("block_height"), "hop": self.hop[txid],
                         "spent_by": spender,
                         "spent_at": iso_of(spent_at) if spent_at else "",
                         "state": state})
        return sorted(rows, key=lambda row: (row["created_at"], row["txid"], row["vout"]))

    def addresses(self, transfers: list[dict], outputs: list[dict]) -> list[dict[str, Any]]:
        """The rows of addresses.csv: every sender and receiver of a transfer and every seed, with its role. An address
        with a role in the seed files keeps it, with no exit type. Any other address with exit outputs takes the exit
        type bridge if one of them gives bridge, else that of its last one (label THORChain-style memo for bridge); a
        sender of the start outputs without exit outputs is a bridge exit with the label of its start outputs."""
        received, held = defaultdict(float), defaultdict(float)
        for row in outputs:
            received[row["address"]] += row["stolen_btc"]
            if row["state"] == "held":
                held[row["address"]] += row["stolen_btc"]
        first, hops, senders, receivers = {}, defaultdict(list), set(), set()
        for row in transfers:
            senders.add(row["src"])
            receivers.add(row["dst"])
            first[row["dst"]] = min(first.get(row["dst"], row["timestamp"]), row["timestamp"])
            hops[row["dst"]].append(row["hop"])
        exits = {}
        for row in outputs:
            if row["state"] == "exit" and exits.get(row["address"]) != "bridge":
                exits[row["address"]] = self.exit_of(row["address"], self.transactions[row["txid"]])
        followed_from = {row["address"] for row in outputs if row["state"] == "followed"}
        cut_from = {row["address"] for row in outputs if row["state"] == "not_followed_cap"}
        nodes = []
        for address in sorted(senders | receivers | {seed for seed, role in self.roles.items() if role == "seed"}):
            role, exit_type, label = self.roles.get(address, ""), "", ""
            known = self.caches.address_info.get(address) if self.caches.address_info.contains(address) else {}
            transaction_count = known.get("n_tx", "")
            if address.startswith("coinjoin:"):
                transaction = self.transactions[address.split(":", 1)[1]]
                role, exit_type = "exit", "coinjoin"
                label = f"CoinJoin-like: {len(transaction['vin'])} inputs, {len(transaction['vout'])} outputs"
            elif role in ("victim", "excluded", "attacker_contract"):
                pass
            elif role != "seed" and address in exits:
                role, exit_type = "exit", exits[address]
                label = (f"{transaction_count:,} transactions (exchange or service?)" if exit_type == "busy"
                         else "THORChain-style memo")
            elif role != "seed" and address in self.start_sources:
                role, exit_type, label = "exit", "bridge", self.start_sources[address]
            elif role != "seed" and address not in receivers:
                role = "funder"
            elif role != "seed":
                role = "traced"
            hop = 0 if role == "seed" else (-1 if role in ("funder", "victim") or not hops[address]
                                            else min(hops[address]))
            nodes.append({"address": address, "role": role, "exit_type": exit_type, "label": label, "hop": hop,
                          "first_seen": self.start if role == "seed" else first.get(address, ""),
                          "expanded": address in followed_from,
                          "complete": address not in cut_from and address not in self.incomplete_seeds,
                          "is_contract": False, "name": "", "tags": "",
                          "seed_source": self.seed_source.get(address, ""),
                          "n_tx": transaction_count, "received_btc": round(received.get(address, 0), 8),
                          "held_btc": round(held.get(address, 0), 8)})
        return nodes

    def clusters(self, node_set: set[str]) -> list[dict[str, Any]]:
        """Common-input rule: addresses spent together in one (non-CoinJoin) transaction with stolen inputs."""
        parent = {}

        def find(address: str) -> str:
            """The root of the group of an address (union-find, the path halved on the way); an address not seen
            before is a group of its own."""
            parent.setdefault(address, address)
            while parent[address] != address:
                parent[address] = parent[parent[address]]
                address = parent[address]
            return address

        for txid, transaction in self.transactions.items():
            if self.stolen_in[txid] > 0 and not is_coinjoin(transaction):
                inputs = sorted({in_address(tx_input) for tx_input in transaction["vin"]} - {""})
                for address in inputs:
                    find(address)
                for address in inputs[1:]:
                    first_root, root = find(inputs[0]), find(address)
                    if first_root != root:
                        parent[max(first_root, root)] = min(first_root, root)
        groups = defaultdict(list)
        for address in parent:
            groups[find(address)].append(address)
        rows = []
        for members in groups.values():
            cluster = min(members)
            for address in members:
                rows.append({"address": address, "cluster": cluster, "cluster_size": len(members),
                             "in_network": address in node_set})
        return sorted(rows, key=lambda row: (-row["cluster_size"], row["cluster"], row["address"]))

    def memos(self) -> list[dict[str, Any]]:
        """The rows of bridge_memos.csv: the transactions with stolen inputs whose memo is a THORChain deposit."""
        rows = []
        for txid, transaction in self.transactions.items():
            memo = memo_of(transaction)
            if self.stolen_in[txid] > 0 and DEPOSIT_MEMO.match(memo):
                inputs = {in_address(tx_input) for tx_input in transaction["vin"]}
                paid = [(i, output) for i, output in enumerate(transaction["vout"])
                        if output.get("scriptpubkey_address") and output["scriptpubkey_address"] not in inputs]
                parts = memo.split(":")
                rows.append({"txid": txid, "timestamp": when(transaction),
                             "block": transaction["status"].get("block_height"),
                             "from_addresses": "|".join(sorted(inputs)),
                             "to_addresses": "|".join(output["scriptpubkey_address"] for _, output in paid),
                             "stolen_btc": round(sum(self.stolen.get((txid, i), 0) for i, _ in paid) / SAT, 8),
                             "memo": memo, "asset": parts[1] if len(parts) > 1 else "",
                             "destination": parts[2] if len(parts) > 2 else ""})
        return sorted(rows, key=lambda row: (row["timestamp"], row["txid"]))

    def save(self) -> tuple[list[dict], list[dict], list[dict], list[dict], list[dict]]:
        """Writes the five files of the snapshot; returns their rows: transfers, outputs, addresses, clusters, memos."""
        transfers, outputs = self.transfers(), self.outputs()
        nodes = self.addresses(transfers, outputs)
        clusters = self.clusters({node["address"] for node in nodes})
        memos = self.memos()
        write_csv(self.snapshot / "transfers.csv", transfers, fields.BITCOIN_TRANSFERS)
        write_csv(self.snapshot / "outputs.csv", outputs, fields.BITCOIN_OUTPUTS)
        write_csv(self.snapshot / "addresses.csv", sorted(nodes, key=lambda node: (node["hop"], node["address"])),
                  fields.BITCOIN_ADDRESSES)
        write_csv(self.snapshot / "clusters.csv", clusters, fields.BITCOIN_CLUSTERS)
        write_csv(self.snapshot / "bridge_memos.csv", memos, fields.BITCOIN_BRIDGE_MEMOS)
        return transfers, outputs, nodes, clusters, memos


def stolen_btc_by_state(outputs: list[dict]) -> dict[str, float]:
    """The stolen BTC of the outputs (outputs.csv) summed by their state, in the order of the states' names."""
    by_state = defaultdict(float)
    for row in outputs:
        by_state[row["state"]] += row["stolen_btc"]
    return {state: round(btc, 4) for state, btc in sorted(by_state.items())}


def btc_into_exits(transfers: list[dict], nodes: list[dict]) -> dict[str, float]:
    """The BTC that the transfers from hop 1 on paid into exits, summed by exit type, in the order of the types."""
    exits = defaultdict(float)
    exit_type_of = {node["address"]: node["exit_type"] for node in nodes if node["role"] == "exit"}
    for row in transfers:
        if row["dst"] in exit_type_of and row["hop"] > 0:
            exits[exit_type_of[row["dst"]]] += row["amount"]
    return {exit_type: round(btc, 4) for exit_type, btc in sorted(exits.items())}


def run_record(args: argparse.Namespace, folders: Folders, tracer: BitcoinTracer, preview: bool, transfers: list[dict],
               outputs: list[dict], nodes: list[dict], clusters: list[dict], memos: list[dict]) -> dict:
    """run_info.json of a Bitcoin snapshot: how it was made (options, seeds, settings, API calls) and what the trace
    found."""
    roles = Counter(node["role"] for node in nodes)
    big_clusters = sorted({(cluster["cluster_size"], cluster["cluster"]) for cluster in clusters
                           if cluster["cluster_size"] > 1}, reverse=True)
    return {"case": args.case, "chain": "bitcoin", "start": tracer.start, "end": tracer.end, "preview": preview,
            "tag": args.tag, "seed_files": seed_files_used(folders.code, args.case),
            "bitcoin_seeds_by_role": dict(Counter(tracer.roles.values())),
            "start_from": args.start_from or "", "start_outputs": len(tracer.start_outputs),
            "finished_at": now_iso(), "seconds": round(time.time() - tracer.started),
            "api_calls": tracer.bitcoin.calls, "api_retries": tracer.bitcoin.retries,
            "api_answers_by_api": tracer.bitcoin.answers_by_api, "transactions": len(tracer.transactions),
            "followed_transactions": len(tracer.followed),
            "transfers": len(transfers), "addresses": len(nodes), "addresses_by_role": dict(roles),
            "stolen_btc_by_output_state": stolen_btc_by_state(outputs),
            "btc_into_exits_by_type": btc_into_exits(transfers, nodes),
            "clusters_with_2_or_more": len(big_clusters), "bridge_memos": len(memos),
            "incomplete": bool(tracer.cut or tracer.incomplete_seeds),
            "settings": {name: getattr(config, name) for name in ("MIN_USD_TO_EXPAND", "MIN_USD_EDGE",
                                                                  "BUSY_TRANSACTIONS", "MAX_PAGES", "BTC_PRICE_USD",
                                                                  "BTC_MAX_TXS", "BTC_COINJOIN_MIN_INPUTS",
                                                                  "BTC_COINJOIN_EQUAL_OUTPUTS", "BITCOIN_API",
                                                                  "BITCOIN_API_FALLBACK")}}


def run(args: argparse.Namespace, bitcoin: BitcoinApis, folders: Folders) -> None:
    """step2_trace_bitcoin.py with its parsed options."""
    start, end, preview = window_until_now(args.case, args.days, datetime.now(timezone.utc))
    case_folder = folders.case(args.case)
    snapshot = case_folder / (f"bitcoin_until_{end:%Y-%m-%dT%H}" + (f"_{args.tag}" if args.tag else ""))
    if not (case_folder / "seeds.csv").exists():
        raise SystemExit(f"run step 1 first: python step1_seeds_and_labels.py {args.case}")
    print(f"{config.CASES[args.case]['title']}, Bitcoin: {start:%Y-%m-%d %H:%M} to {end:%Y-%m-%d %H:%M} UTC "
          f"-> {snapshot}")
    if preview:
        print("PREVIEW: the window has not ended yet, so this snapshot will be incomplete and change on later runs")

    start_from = case_folder / args.start_from if args.start_from else None
    if start_from and not start_from.exists():
        raise SystemExit(f"not found: {start_from}")
    caches = BitcoinCaches.in_snapshot(snapshot, start_from)
    seeds = read_seeds(case_folder / "seeds.csv", "bitcoin")
    tracer = BitcoinTracer(start, end, snapshot, bitcoin, caches, seeds, start_from,
                           read_csv(start_from) if start_from else [])
    if not start_from and not any(role == "seed" for role in tracer.roles.values()):
        raise SystemExit(f"no Bitcoin attacker seeds in data/{args.case}/seeds.csv")
    tracer.run()
    transfers, outputs, nodes, clusters, memos = tracer.save()
    info = run_record(args, folders, tracer, preview, transfers, outputs, nodes, clusters, memos)
    (snapshot / "run_info.json").write_text(json.dumps(info, indent=2))
    print(json.dumps({key: info[key] for key in ("followed_transactions", "transfers", "addresses",
                                                 "addresses_by_role", "stolen_btc_by_output_state",
                                                 "btc_into_exits_by_type", "clusters_with_2_or_more",
                                                 "bridge_memos", "incomplete", "api_calls", "seconds")}, indent=1))
    print(f"next: python step3_build_network.py {args.case} --snapshot {snapshot.name}")
