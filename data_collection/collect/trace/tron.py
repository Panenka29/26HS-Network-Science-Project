"""Step 2 on Tron (step2_trace_tron.py): the walk outward from the Tron seeds, hop by hop, with the TRX and USDT they
sent, and the files it writes. As on Ethereum, the walk starts at the addresses of hop 0 (seeds_at_hop_0) and goes as
far as its expansion policy says (rules.ExpansionPolicy: the hops, the cap per hop, what a plain wallet must receive in
one hop to be followed in the next). Downloads from TronGrid are kept in <snapshot>/cache/ (TronCaches).

Reads the Tron rows of seeds.csv, the THORChain vaults on Tron that the thorchain_into_eth.csv files of the case name,
and Dune's list of Tron exchange wallets; writes transfers.csv, addresses.csv and bridge_memos.csv into
tron_until_<end>[_<tag>]/ after every hop, and run_info.json at the end. step2_trace_tron.py calls
run(args, trongrid, folders).
"""
from __future__ import annotations

import argparse
import json
import time
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from collect import config, fields
from collect.api.trongrid import TronGrid
from collect.cache import Cache, GzipJsonFiles, JsonMapping
from collect.csv_files import write_csv
from collect.domain import TRON_USDT, iso, iso_ms, now_iso
from collect.folders import Folders
from collect.labels import load_tron_exchanges
from collect.records.tron import internal_trx_transfer, tron_vaults, trx_transfer, usdt_transfer
from collect.rules import ExpansionPolicy, worth_following
from collect.snapshots import Seeds, read_seeds, seed_files_used, window_until_now
from collect.thorchain.into_ethereum import stored_tron_deposits
from collect.thorchain.memos import SWAP_MEMO


@dataclass(frozen=True, slots=True)
class TronCaches:
    """The stores of the Tron tracer. A damaged file stops the run."""
    transfers: Cache    # <address>_from, <address>_to: its TRX and USDT transfers inside the window
    contracts: Cache    # contracts.json, <address>: [is a contract, its name]

    @classmethod
    def in_snapshot(cls, snapshot: Path) -> TronCaches:
        """The stores in <snapshot>/cache/, with contracts.json read."""
        folder = snapshot / "cache"
        return cls(GzipJsonFiles(folder), JsonMapping(folder / "contracts.json"))


@dataclass(frozen=True, slots=True)
class TronInputs:
    """What the Tron tracer knows before it downloads anything."""
    seeds: Seeds                                # the Tron seeds of the case
    vaults: set[str]                            # THORChain vaults on Tron, from the payouts into Ethereum
    exchanges: dict[str, tuple[str, str]]       # exchange wallets on Tron: address -> (exchange, wallet name)


def open_snapshot(folders: Folders, case: str, snapshot: Path) -> tuple[TronInputs, TronCaches]:
    """Makes the snapshot folder, then reads, in this order: the Tron seeds of the case, the THORChain vaults on Tron
    that the thorchain_into_eth.csv of each until_* snapshot of the case names (with the deposits stored next to it),
    the list of Tron exchange wallets (downloaded on first use) and the stores in <snapshot>/cache/."""
    (snapshot / "cache").mkdir(parents=True, exist_ok=True)     # the snapshot folder, made at the start of a run
    case_folder = folders.case(case)
    seeds = read_seeds(case_folder / "seeds.csv", "tron")
    vaults = set()
    for path in sorted(case_folder.glob("until_*/thorchain_into_eth.csv")):
        vaults |= tron_vaults(stored_tron_deposits(path.parent), pd.read_csv(path))
    exchanges = load_tron_exchanges(folders.labels)
    return TronInputs(seeds, vaults, exchanges), TronCaches.in_snapshot(snapshot)


class TronTracer:
    """The Tron walk of one snapshot. It keeps the TRX and USDT transfers it stores (edges), every address it has seen
    with its role (nodes) and the swap memos it met (memos, the rows of bridge_memos.csv). Hop 0 comes from
    seeds_at_hop_0; run(hop_0, policy) walks on from there."""

    def __init__(self, start: datetime, end: datetime, snapshot: Path, trongrid: TronGrid, caches: TronCaches,
                 inputs: TronInputs) -> None:
        self.start, self.end = iso(start), iso(end)
        self.trongrid = trongrid
        self.start_ms, self.end_ms = int(start.timestamp() * 1000), int(end.timestamp() * 1000)
        self.snapshot = snapshot
        self.cache_key = [self.start_ms, self.end_ms, trongrid.max_pages]     # the settings that change a download
        self.roles, self.seed_source = inputs.seeds.roles, inputs.seeds.sources
        self.vaults = set(inputs.vaults)
        self.vaults_known = len(self.vaults)
        self.exchanges = inputs.exchanges
        self.caches = caches
        self.nodes, self.edges, self.memos, self.seen = {}, [], [], set()
        self.started = time.time()

    # ---------- downloads (cached) ----------
    def transfers(self, address: str, direction: str) -> dict[str, Any]:
        """TRX and USDT transfers out of (direction 'from') or into ('to') `address` inside the window (cached); into
        an address also the TRX paid to it inside contract calls. The rows are made in records/tron.py."""
        key = f"{address}_{direction}"
        if self.caches.transfers.contains(key):
            stored = self.caches.transfers.get(key)
            if stored.get("key") == self.cache_key:
                return stored
        only = "only_from" if direction == "from" else "only_to"
        params = {only: "true", "min_timestamp": self.start_ms, "max_timestamp": self.end_ms - 1, "limit": 200}
        try:
            trx, trx_complete = self.trongrid.pages(f"accounts/{address}/transactions", params)
            usdt, usdt_complete = self.trongrid.pages(f"accounts/{address}/transactions/trc20",
                                                      {**params, "contract_address": TRON_USDT})
        except RuntimeError as error:
            print(f"    ! skipped {address} ({direction}): {error}", flush=True)
            return {"key": self.cache_key, "complete": False, "rows": []}
        rows = [trx_transfer(item) for item in trx] + [usdt_transfer(n, item) for n, item in enumerate(usdt)]
        internal_complete = True
        if direction == "to":
            try:
                internal, internal_complete = self.trongrid.pages(f"accounts/{address}/internal-transactions", params)
            except RuntimeError as error:
                print(f"    ! skipped the internal transfers into {address}: {error}", flush=True)
                internal, internal_complete = [], False
            rows += [internal_trx_transfer(item) for item in internal]
        stored = {"key": self.cache_key, "complete": trx_complete and usdt_complete and internal_complete,
                  "rows": [row for row in rows if row is not None]}
        self.caches.transfers.set(key, stored)
        return stored

    def contract(self, address: str) -> list:
        """(is a contract, its name) from wallet/getcontract (cached, one call)."""
        if not self.caches.contracts.contains(address):
            try:
                answer = self.trongrid.contract(address)
                found = [bool(answer.get("bytecode") or answer.get("contract_address")), answer.get("name") or ""]
            except RuntimeError:                # no answer after six attempts: counted as a plain wallet
                found = [False, ""]
            self.caches.contracts.set(address, found)
        return self.caches.contracts.get(address)

    # ---------- bookkeeping ----------
    def usd(self, row: dict[str, Any]) -> float:
        """Value in USD: TRX at TRX_PRICE_USD, USDT at USD 1."""
        return row["amount"] * (config.TRX_PRICE_USD if row["symbol"] == "TRX" else 1.0)

    def node(self, address: str, hop: int, timestamp: str) -> dict[str, Any]:
        """The row of `address` in addresses.csv, made when the address is first seen: its role from the seeds, else
        an exit if it is a THORChain vault or an exchange wallet, else traced; an address not followed yet keeps the
        earliest time it was seen."""
        if address not in self.nodes:
            role, exit_type, label = self.roles.get(address, "traced"), "", ""
            if role == "traced" and address in self.vaults:
                role, exit_type, label = "exit", "bridge", "THORChain vault"
            elif role == "traced" and address in self.exchanges:
                role, exit_type, label = "exit", "exchange", ": ".join(self.exchanges[address])
            self.nodes[address] = {"address": address, "role": role, "exit_type": exit_type, "label": label, "hop": hop,
                                   "first_seen": timestamp, "expanded": False, "complete": "", "is_contract": "",
                                   "name": "", "tags": "", "seed_source": self.seed_source.get(address, "")}
        elif not self.nodes[address]["expanded"] and timestamp < self.nodes[address]["first_seen"]:
            self.nodes[address]["first_seen"] = timestamp
        return self.nodes[address]

    def mark_vault(self, address: str) -> None:
        """A THORChain vault: an exit of type bridge, unless it was followed already."""
        self.vaults.add(address)
        node = self.nodes.get(address)
        if node and node["role"] == "traced" and not node["expanded"]:
            node["role"], node["exit_type"], node["label"] = "exit", "bridge", "THORChain vault"

    def keep(self, row: dict[str, Any], hop: int) -> float | None:
        """Stores a transfer unless it is dust or already stored. Returns its USD value or None."""
        usd = self.usd(row)
        key = (row["tx_hash"], row["kind"], str(row["idx"]), row["src"], row["dst"])
        if usd < config.MIN_USD_EDGE or key in self.seen:
            return None
        self.seen.add(key)
        self.edges.append({**{field: row[field] for field in ("tx_hash", "idx", "kind", "block", "src", "dst", "token",
                                                              "symbol", "amount", "memo")},
                           "timestamp": iso_ms(row["ms"]), "usd": round(usd, 2), "hop": hop, "via": "",
                           "chain": "tron"})
        if row["memo"] and SWAP_MEMO.match(row["memo"]):
            parts = row["memo"].split(":")
            self.memos.append({"tx_hash": row["tx_hash"], "timestamp": iso_ms(row["ms"]), "src": row["src"],
                               "dst": row["dst"], "amount": row["amount"], "symbol": row["symbol"],
                               "usd": round(usd, 2), "memo": row["memo"], "asset": parts[1] if len(parts) > 1 else "",
                               "destination": parts[2] if len(parts) > 2 else ""})
            self.mark_vault(row["dst"])
        return usd

    # ---------- hop 0: where the walk starts ----------
    def seeds_at_hop_0(self) -> list[str]:
        """The Tron seeds of the case, in address order, as addresses of hop 0, seen from the start of the window."""
        seeds = sorted(address for address, role in self.roles.items() if role == "seed")
        for seed in seeds:
            self.node(seed, 0, self.start)
        return seeds

    # ---------- the walk ----------
    def run(self, hop_0: list[str], policy: ExpansionPolicy) -> None:
        """The walk from `hop_0`, the addresses of hop 0, already among the nodes. Each hop follows the addresses of
        its frontier; the frontier of the next hop is chosen by `policy`: the traced wallets that received at least
        policy.min_usd in this hop and were not followed before, the most first, up to policy.cap of them that are
        not contracts. The files are written after every hop."""
        frontier = hop_0
        for h in range(policy.hops):
            received = self.expand_hop(frontier, h + 1)
            candidates = worth_following(received, self.nodes, policy.min_usd)
            frontier, contracts = self.next_frontier(candidates, policy.cap)
            last = h + 1 == policy.hops
            print(f"hop {h + 1} done: {len(received)} plain addresses received money and are not followed yet, "
                  f"{len(candidates)} of them at least USD {policy.min_usd:,}; {contracts} of those are contracts; "
                  + ("last hop, not followed further" if last else f"{len(frontier)} are followed next"), flush=True)
            self.save()
            if last or not frontier:
                break

    def expand_hop(self, frontier: list[str], hop: int) -> dict[str, float]:
        """Follows every address of the frontier (expand). A traced address whose transfers out fill more pages than
        TronGrid's page cap becomes a busy exit instead and is not followed. Returns the USD that each traced wallet
        not followed yet received in this hop."""
        received = defaultdict(float)
        for i, address in enumerate(frontier, 1):
            data = self.transfers(address, "from")
            followed = self.nodes[address]
            if not data["complete"] and followed["role"] == "traced":
                followed["role"], followed["exit_type"], followed["complete"] = "exit", "busy", False
                followed["label"] = f"more than {self.trongrid.max_pages} pages of transfers in the window (service?)"
                continue
            for wallet, usd in self.expand(address, hop, data):
                received[wallet] += usd
            if i % 25 == 0 or i == len(frontier):
                print(f"  hop {hop}: {i}/{len(frontier)} addresses expanded, {len(self.nodes)} addresses seen, "
                      f"{self.trongrid.calls} TronGrid calls, {time.time() - self.started:.0f} s", flush=True)
        return {wallet: usd for wallet, usd in received.items() if not self.nodes[wallet]["expanded"]}

    def expand(self, address: str, hop: int, data: dict) -> list[tuple[str, float]]:
        """Follows one address with its transfers out (`data`), in time order: stores those that left after the money
        arrived, and finds the funders of a seed in the first hop. Returns (wallet, USD) for each payment to a traced
        wallet not followed yet."""
        followed = self.nodes[address]
        paid = []
        for row in sorted(data["rows"], key=lambda row: (row["ms"], row["tx_hash"], str(row["idx"]))):
            timestamp = iso_ms(row["ms"])
            if row["src"] != address or row["dst"] == address or timestamp < followed["first_seen"]:
                continue
            usd = self.keep(row, hop)
            if usd is None:
                continue
            receiver = self.node(row["dst"], hop, timestamp)
            if receiver["role"] == "funder":
                receiver["role"], receiver["hop"] = "traced", hop
            if receiver["role"] == "traced" and not receiver["expanded"]:
                paid.append((receiver["address"], usd))
        followed["expanded"], followed["complete"] = True, data["complete"]
        if hop == 1 and followed["role"] == "seed":
            self.find_funders(address)
        return paid

    def find_funders(self, seed: str) -> None:
        """The addresses that paid `seed` (other seeds aside): their transfers into the seed are stored as hop 0. A
        plain address first seen here becomes a funder at hop -1, which is not followed; one that paid TRX inside a
        contract call is a contract and becomes an exit."""
        inflow = self.transfers(seed, "to")
        for row in inflow["rows"]:
            if row["dst"] == seed and self.roles.get(row["src"]) != "seed" and self.keep(row, 0) is not None:
                payer = self.node(row["src"], -1, iso_ms(row["ms"]))
                if payer["role"] == "traced" and payer["hop"] == -1 and row["kind"] == "trx_internal":
                    payer["role"], payer["exit_type"], payer["is_contract"] = "exit", "contract", True
                    payer["label"] = "contract (paid TRX inside a contract call)"
                elif payer["role"] == "traced" and payer["hop"] == -1:
                    payer["role"] = "funder"

    def next_frontier(self, candidates: list[str], cap: int) -> tuple[list[str], int]:
        """The addresses of the next hop: the first `cap` of the candidates that are not contracts (TronGrid's
        wallet/getcontract). A contract becomes an exit and does not take a place. Returns the frontier and the
        number of contracts."""
        frontier, contracts = [], 0
        for candidate in candidates:
            if len(frontier) >= cap:
                break
            is_contract, name = self.contract(candidate)
            node = self.nodes[candidate]
            node["is_contract"], node["name"] = is_contract, name
            if is_contract:
                node["role"], node["exit_type"], node["label"] = "exit", "contract", name
                contracts += 1
            else:
                frontier.append(candidate)
        return frontier, contracts

    def save(self) -> None:
        """Writes transfers.csv, addresses.csv and bridge_memos.csv of the snapshot as they are now."""
        write_csv(self.snapshot / "transfers.csv",
                  sorted(self.edges, key=lambda edge: (edge["timestamp"], edge["tx_hash"], str(edge["idx"]))),
                  fields.TRON_TRANSFERS)
        write_csv(self.snapshot / "addresses.csv",
                  sorted(self.nodes.values(), key=lambda node: (node["hop"], node["address"])), fields.ADDRESSES)
        write_csv(self.snapshot / "bridge_memos.csv",
                  sorted(self.memos, key=lambda memo: (memo["timestamp"], memo["tx_hash"])), fields.TRON_BRIDGE_MEMOS)


def run(args: argparse.Namespace, trongrid: TronGrid, folders: Folders) -> None:
    """step2_trace_tron.py with its parsed options."""
    start, end, preview = window_until_now(args.case, args.days, datetime.now(timezone.utc))
    case_folder = folders.case(args.case)
    snapshot = case_folder / (f"tron_until_{end:%Y-%m-%dT%H}" + (f"_{args.tag}" if args.tag else ""))
    if not (case_folder / "seeds.csv").exists():
        raise SystemExit(f"run step 1 first: python step1_seeds_and_labels.py {args.case}")
    print(f"{config.CASES[args.case]['title']}, Tron: {start:%Y-%m-%d %H:%M} to {end:%Y-%m-%d %H:%M} UTC, "
          f"{args.hops} hops -> {snapshot}", flush=True)
    if preview:
        print("PREVIEW: the window has not ended yet, so this snapshot will be incomplete and change on later runs")
    inputs, caches = open_snapshot(folders, args.case, snapshot)
    tracer = TronTracer(start, end, snapshot, trongrid, caches, inputs)
    if not any(role == "seed" for role in tracer.roles.values()):
        raise SystemExit(f"no Tron attacker seeds in data/{args.case}/seeds.csv")
    if args.cap and not args.tag:
        raise SystemExit("--cap needs a --tag, so that the snapshot made with the default cap is not overwritten")
    policy = ExpansionPolicy.of_settings(args.hops, args.cap)
    tracer.run(tracer.seeds_at_hop_0(), policy)
    roles = Counter(node["role"] for node in tracer.nodes.values())
    exits = Counter(node["exit_type"] for node in tracer.nodes.values() if node["role"] == "exit")
    info = {"case": args.case, "chain": "tron", "start": tracer.start, "end": iso(end), "preview": preview,
            "hops": args.hops, "tag": args.tag, "seed_files": seed_files_used(folders.code, args.case),
            "tron_seeds_by_role": dict(Counter(tracer.roles.values())),
            "finished_at": now_iso(), "seconds": round(time.time() - tracer.started),
            "trongrid_calls": tracer.trongrid.calls, "trongrid_retries": tracer.trongrid.retries,
            "transfers": len(tracer.edges), "addresses": len(tracer.nodes), "addresses_by_role": dict(roles),
            "exits_by_type": dict(exits), "bridge_memos": len(tracer.memos),
            "thorchain_vaults": {"known": tracer.vaults_known,
                                 "found_in_this_run": len(tracer.vaults) - tracer.vaults_known},
            "incomplete_addresses": sum(1 for node in tracer.nodes.values() if node["complete"] is False),
            "cap_per_hop": policy.cap,
            "settings": {name: getattr(config, name) for name in ("MAX_EXPAND_PER_HOP", "MIN_USD_TO_EXPAND",
                                                                  "MIN_USD_EDGE", "TRX_PRICE_USD", "TRON_API",
                                                                  "TRON_MAX_PAGES", "TRON_EXCHANGE_LIST_URL")}}
    (snapshot / "run_info.json").write_text(json.dumps(info, indent=2))
    print(json.dumps({key: info[key] for key in ("transfers", "addresses", "addresses_by_role", "exits_by_type",
                                                 "bridge_memos", "incomplete_addresses", "trongrid_calls",
                                                 "seconds")}, indent=1))
    print(f"next: python step3_build_network.py {args.case} --snapshot {snapshot.name}")
