"""Step 2 on Ethereum: the walk outward from hop 0, hop by hop, and the files it writes.

Tracer follows the transfers of ETH and of the tokens in tokens.csv with the rules of collect/config.py: dust below
MIN_USD_EDGE is dropped; exits (exchanges, bridges, services, busy addresses) are recorded and not followed. Where the
walk starts and how far it goes are the two inputs of Tracer.run: the addresses of hop 0, and the expansion policy
(rules.ExpansionPolicy: the hops, the cap per hop, what a plain wallet must receive in one hop to be followed in the
next, the largest first). step2_trace.py starts at the seeds and, with config.THEFT_RECIPIENTS, the theft recipients
(run); trace_from_addresses.py starts at a start list (start_list_at_hop_0). Every download from Blockscout is cached
in <snapshot>/cache/ (EthereumCaches).

Reads tokens.csv, Dune's list of exchange wallets, the Ethereum rows of seeds.csv and the THORChain vaults of every
snapshot (open_snapshot); writes transfers.csv, addresses.csv and skipped_tokens.csv into until_<end>[_<tag>]/ after
every hop, and run_info.json at the end. step2_trace.py calls run(args, blockscout, folders).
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

from collect import config, fields
from collect.api.blockscout import Blockscout
from collect.cache import Cache, GzipJsonFiles, JsonMapping
from collect.csv_files import write_csv
from collect.domain import BURN_ADDRESSES, iso, now_iso
from collect.folders import Folders
from collect.labels import load_exchanges, load_tokens
from collect.rules import ExpansionPolicy, classify, is_busy, worth_following
from collect.snapshots import Seeds, load_vaults, read_seeds, seed_files_used, window_until_now

# The settings of collect/config.py that the run_info.json of an Ethereum trace lists
SETTINGS = ("MAX_EXPAND_PER_HOP", "MIN_USD_TO_EXPAND", "MIN_USD_EDGE", "FOLLOW_THROUGH_CONTRACTS",
            "MIN_USD_THROUGH_CONTRACT", "MAX_TX_LOOKUPS_PER_ADDRESS", "MAX_PAGES", "BUSY_TRANSACTIONS",
            "BUSY_TOKEN_TRANSFERS", "ETH_PRICE_USD", "THORCHAIN_ROUTERS", "THEFT_RECIPIENTS")

@dataclass(frozen=True, slots=True)
class EthereumCaches:
    """The stores of the Ethereum tracer. A damaged file stops the run."""
    transfers: Cache        # <address>_from, <address>_to: its transfers; <address>_sent: its own transactions
    transactions: Cache     # tx/<hash>: the transfers inside one transaction
    activity: Cache         # activity.json, <address>: [transactions, token transfers] of its whole history

    @classmethod
    def in_snapshot(cls, snapshot: Path) -> EthereumCaches:
        """The stores in <snapshot>/cache/, with the folder tx/ made and activity.json read."""
        folder = snapshot / "cache"
        (folder / "tx").mkdir(parents=True, exist_ok=True)
        return cls(GzipJsonFiles(folder), GzipJsonFiles(folder / "tx"), JsonMapping(folder / "activity.json"))


@dataclass(frozen=True, slots=True)
class EthereumInputs:
    """What the Ethereum tracer knows before it downloads anything."""
    seeds: Seeds                                # the Ethereum seeds of the case
    tokens: dict[str, tuple[str, float]]        # followed tokens: contract -> (symbol, fixed price in USD)
    exchanges: dict[str, tuple[str, str]]       # exchange wallets: address -> (exchange, wallet name)
    vaults: set[str]                            # THORChain vaults that link_thorchain.py found in any snapshot


def open_snapshot(folders: Folders, case: str, snapshot: Path) -> tuple[EthereumInputs, EthereumCaches]:
    """Makes the snapshot folder, then reads, in this order: the followed tokens, the exchange list (downloaded on
    first use), the Ethereum seeds of the case, the stores in <snapshot>/cache/ and the THORChain vaults of all
    snapshots."""
    (snapshot / "cache").mkdir(parents=True, exist_ok=True)     # the snapshot folder, made at the start of a run
    tokens = load_tokens(folders.tokens)
    exchanges = load_exchanges(folders.labels)
    seeds = read_seeds(folders.case(case) / "seeds.csv", "ethereum")
    caches = EthereumCaches.in_snapshot(snapshot)
    return EthereumInputs(seeds, tokens, exchanges, load_vaults(folders.data)), caches


class Tracer:
    """The Ethereum walk of one snapshot. It keeps the transfers it stores (edges, the rows of transfers.csv), every
    address it has seen with its role (nodes, the rows of addresses.csv) and the tokens it skipped. Hop 0 comes from
    seeds_at_hop_0 and theft_recipients, or from start_list_at_hop_0; run(hop_0, policy) walks on from there."""

    def __init__(self, start: datetime, end: datetime, snapshot: Path, blockscout: Blockscout, caches: EthereumCaches,
                 inputs: EthereumInputs) -> None:
        self.start, self.end, self.snapshot = iso(start), iso(end), snapshot
        self.blockscout = blockscout
        self.tokens, self.exchanges = inputs.tokens, inputs.exchanges
        self.meta, self.nodes, self.edges, self.seen = {}, {}, [], set()
        self.skipped = defaultdict(lambda: {"symbol": "", "transfers": 0, "example_tx": ""})
        self.roles, self.seed_source = inputs.seeds.roles, inputs.seeds.sources
        self.cache_key = [config.MAX_PAGES, self.start, self.end]     # the settings that change a download
        self.caches = caches
        self.routers = {router.lower() for router in config.THORCHAIN_ROUTERS}
        self.vaults = set(inputs.vaults)
        self.vaults_known, self.vaults_followed = len(self.vaults), []
        self.started = time.time()

    # ---------- downloads (cached) ----------
    def activity(self, address: str) -> list[int]:
        """All-time numbers of transactions and token transfers of an address (cached, one API call).
        Bots, solvers and other services have tens of thousands; the seeds have far fewer."""
        if not self.caches.activity.contains(address):
            counters = self.blockscout.get(f"addresses/{address}/counters") or {}
            self.caches.activity.set(address, [int(counters.get("transactions_count") or 0),
                                               int(counters.get("token_transfers_count") or 0)])
        return self.caches.activity.get(address)

    def sent_transactions(self, address: str) -> dict[str, Any]:
        """Hash -> [receiver, method] of the transactions that `address` sent inside the window (cached)."""
        key = f"{address}_sent"
        if self.caches.transfers.contains(key):
            stored = self.caches.transfers.get(key)
            if stored.get("key") == self.cache_key:
                return stored
        try:
            items, complete = self.blockscout.get_items(f"addresses/{address}/transactions", {"filter": "from"},
                                                        since=self.start, max_pages=config.MAX_PAGES)
        except RuntimeError as error:
            print(f"    ! skipped the transactions of {address}: {error}", flush=True)
            return {"key": self.cache_key, "complete": False, "txs": {}}
        transactions = {item["hash"].lower(): [((item.get("to") or {}).get("hash") or "").lower(),
                                               item.get("method") or ""]
                        for item in items if self.start <= (item.get("timestamp") or "") < self.end}
        stored = {"key": self.cache_key, "complete": complete, "txs": transactions}
        self.caches.transfers.set(key, stored)
        return stored

    def fetch(self, address: str, direction: str) -> dict[str, Any]:
        """Transfers of one address in one direction ('from' or 'to'), downloaded once and cached."""
        key = f"{address}_{direction}"
        if self.caches.transfers.contains(key):
            data = self.caches.transfers.get(key)
            if data.get("key", [])[:3] == self.cache_key:
                return data
        rows, meta, complete = self.blockscout.transfers(address, direction, self.start, self.end, config.MAX_PAGES)
        data = {"key": self.cache_key, "rows": rows, "meta": meta, "complete": complete,
                "fetched_at": now_iso()}
        self.caches.transfers.set(key, data)
        return data

    def inside(self, tx_hash: str) -> dict[str, Any]:
        """All transfers inside one transaction (cached; a mined transaction never changes)."""
        if self.caches.transactions.contains(tx_hash):
            return self.caches.transactions.get(tx_hash)
        rows, meta = self.blockscout.transfers_in_transaction(tx_hash)
        data = {"rows": rows, "meta": meta}
        self.caches.transactions.set(tx_hash, data)
        return data

    def through_contracts(self, address: str, rows: list[dict],
                          meta: dict[str, dict]) -> tuple[list[dict], bool]:
        """Payments that leave a contract to a plain address in a transaction where `address` paid that
        contract (a swap paid out to another wallet, a batch payout). Returned as address -> recipient rows.
        Only payments of at least MIN_USD_THROUGH_CONTRACT are checked, the largest first."""
        paid_in, when = defaultdict(float), {}
        for row in rows:
            usd = self.usd(row)
            kind = classify(row["dst"], meta, self.exchanges, self.roles, self.vaults)[1]
            if meta.get(row["dst"], {}).get("is_contract") and kind not in ("exchange", "mixer", "bridge") and usd:
                paid_in[row["tx_hash"]] += usd
                when[row["tx_hash"]] = (row["timestamp"], row["block"])
        tx_hashes = sorted((tx_hash for tx_hash, usd in paid_in.items() if usd >= config.MIN_USD_THROUGH_CONTRACT),
                           key=lambda tx_hash: -paid_in[tx_hash])
        payments = []
        for tx_hash in tx_hashes[:config.MAX_TX_LOOKUPS_PER_ADDRESS]:
            inner = self.inside(tx_hash)
            inner_meta = inner["meta"]
            for other, other_meta in inner_meta.items():
                self.meta.setdefault(other, other_meta)
            for row in inner["rows"]:
                dst = row["dst"]
                if (dst != address and dst not in BURN_ADDRESSES and inner_meta.get(row["src"], {}).get("is_contract")
                        and not inner_meta.get(dst, {}).get("is_contract")):
                    payments.append({**row, "kind": "via_" + row["kind"], "via": row["src"], "src": address,
                                     "timestamp": when[tx_hash][0], "block": when[tx_hash][1]})
        return payments, len(tx_hashes) <= config.MAX_TX_LOOKUPS_PER_ADDRESS

    # ---------- bookkeeping ----------
    def usd(self, row: dict[str, Any]) -> float | None:
        """Value in USD at the fixed prices, or None if the token is not followed."""
        if row["token"] == "":
            return row["amount"] * config.ETH_PRICE_USD
        if row["token"] in self.tokens:
            return row["amount"] * self.tokens[row["token"]][1]
        return None

    def node(self, address: str, hop: int, timestamp: str) -> dict[str, Any]:
        """The row of `address` in addresses.csv, made with its role (rules.classify) when the address is first seen;
        an address not followed yet keeps the earliest time it was seen."""
        if address not in self.nodes:
            role, exit_type, label = classify(address, self.meta, self.exchanges, self.roles, self.vaults)
            address_meta = self.meta.get(address, {})
            self.nodes[address] = {"address": address, "role": role, "exit_type": exit_type, "label": label,
                                   "hop": hop, "first_seen": timestamp, "expanded": False, "complete": "",
                                   "is_contract": address_meta.get("is_contract", ""),
                                   "name": address_meta.get("name", ""), "tags": address_meta.get("tags", ""),
                                   "seed_source": self.seed_source.get(address, "")}
        elif not self.nodes[address]["expanded"] and timestamp < self.nodes[address]["first_seen"]:
            self.nodes[address]["first_seen"] = timestamp
        return self.nodes[address]

    def mark_vault(self, vault: str) -> None:
        """A THORChain vault named in a router deposit: an exit of type bridge, never followed."""
        if vault in self.vaults:
            return
        self.vaults.add(vault)
        node = self.nodes.get(vault)
        if node and node["role"] == "traced":
            if node["expanded"]:
                self.vaults_followed.append(vault)
                print(f"  ! THORChain vault {vault} was followed before a deposit named it", flush=True)
            else:
                node["role"], node["exit_type"], node["label"] = "exit", "bridge", "THORChain vault"

    def vault_counts(self) -> dict[str, Any]:
        """The THORChain vaults of the run record: known from the snapshots before the run, found in it, in this
        snapshot, and those followed before a deposit named them."""
        return {"known_from_snapshots": self.vaults_known, "found_in_this_run": len(self.vaults) - self.vaults_known,
                "in_this_snapshot": sum(1 for node in self.nodes.values() if node["label"] == "THORChain vault"),
                "followed_before_recognised": self.vaults_followed}

    def keep(self, row: dict[str, Any], hop: int) -> float | None:
        """Stores a transfer if its token is followed and it is not dust. Returns its USD value or None."""
        usd = self.usd(row)
        if usd is None:
            skipped = self.skipped[row["token"]]
            skipped["symbol"], skipped["transfers"] = row["symbol"], skipped["transfers"] + 1
            skipped["example_tx"] = skipped["example_tx"] or row["tx_hash"]
            return None
        key = (row["tx_hash"], row["kind"], str(row["idx"]), row["src"], row["dst"], row["token"])
        if usd < config.MIN_USD_EDGE or key in self.seen:
            return None
        self.seen.add(key)
        self.edges.append({**row, "usd": round(usd, 2), "hop": hop, "via": row.get("via", "")})
        return usd

    # ---------- hop 0: where the walk starts ----------
    def seeds_at_hop_0(self) -> list[str]:
        """The seeds of the case, in address order, as addresses of hop 0, seen from the start of the window."""
        seeds = sorted(address for address, role in self.roles.items() if role == "seed")
        for seed in seeds:
            self.node(seed, 0, self.start)
        return seeds

    def theft_recipients(self, seeds: list[str]) -> list[str]:
        """Plain wallets that received a victim's money in a transaction sent by an attacker seed. The transfers
        are stored as hop 0 (the theft), the wallets as traced at hop 0; step 2 follows them like seeds."""
        victims = sorted(address for address, role in self.roles.items() if role == "victim")
        if not victims:
            return []
        sent = set()
        for i, seed in enumerate(seeds, 1):
            sent.update(self.sent_transactions(seed)["txs"])
            if i % 100 == 0 or i == len(seeds):
                print(f"  theft: {i}/{len(seeds)} seeds' own transactions read, {self.blockscout.calls} API calls",
                      flush=True)
        found = []
        for victim in victims:
            data = self.fetch(victim, "from")
            for other, other_meta in data["meta"].items():
                self.meta.setdefault(other, other_meta)
            for row in data["rows"]:
                if row["src"] != victim or row["tx_hash"] not in sent or row["dst"] in self.roles:
                    continue
                if self.keep(row, 0) is None:
                    continue
                recipient = self.node(row["dst"], 0, row["timestamp"])
                if recipient["role"] == "traced" and recipient["address"] not in found:
                    recipient["label"] = (recipient["label"]
                                          or "theft recipient (paid by a victim in a seed-sent transaction)")
                    found.append(recipient["address"])
        print(f"  theft: {len(found)} plain wallets received victims' money in seed-sent transactions "
              f"(followed like seeds): {', '.join(found[:5])}", flush=True)
        return sorted(found)

    def start_list_at_hop_0(self, starts: dict[str, dict], min_usd: float) -> list[str]:
        """Hop 0 of a trace from a start list (trace_from_addresses.py) instead of the seeds: the start addresses, in
        address order, with their transfers from a THORChain router or vault (received_from). Fills in the row of each
        in `starts` (what THORChain paid it, its status, role and label) and returns those that are followed. The
        seeds are not at hop 0; one that the trail reaches keeps the role seed and is not followed."""
        thorchain = self.routers | self.vaults
        followed = []
        for i, address in enumerate(sorted(starts), 1):
            start = starts[address]
            got, times = self.received_from(address, thorchain)
            start.update(thorchain_transfers=len(times), thorchain_usd=round(got, 2),
                         first_thorchain=min(times, default=""), last_thorchain=max(times, default=""))
            start["status"] = self.start_status(address, got, min_usd)
            if start["status"] == "followed":
                followed.append(address)
            node = self.nodes.get(address)
            if node is not None:
                start.update(role=node["role"], exit_type=node["exit_type"], label=node["label"])
            if i % 10 == 0 or i == len(starts):
                print(f"  start: {i}/{len(starts)} addresses read, {len(followed)} followed, "
                      f"{self.blockscout.calls} API calls", flush=True)
        print("  start list by status: " + ", ".join(f"{status} {count}" for status, count in
                                                     Counter(start["status"] for start in starts.values()).items()),
              flush=True)
        return followed

    def received_from(self, address: str, payers: set[str]) -> tuple[float, list[str]]:
        """Stores the transfers into `address` from one of `payers` as hop 0; both ends become addresses of hop 0, seen
        from the earliest of these transfers. Returns the USD that `address` received that way and the times of the
        transfers."""
        data = self.fetch(address, "to")
        for other, other_meta in data["meta"].items():
            self.meta.setdefault(other, other_meta)
        got, times = 0.0, []
        for row in data["rows"]:
            if row["dst"] != address or row["src"] not in payers:
                continue
            usd = self.keep(row, 0)
            if usd is None:
                continue
            self.node(row["src"], 0, row["timestamp"])
            self.node(address, 0, row["timestamp"])
            got += usd
            times.append(row["timestamp"])
        return got, times

    def start_status(self, address: str, got: float, min_usd: float) -> str:
        """Whether start address `address`, which received `got` USD from THORChain, is followed: "followed" if it is
        a plain wallet (traced), received at least `min_usd` and is not busy; otherwise the reason. A busy one becomes
        an exit (mark_if_busy), a followed one is labelled as a THORChain payout."""
        node = self.nodes.get(address)
        if node is None:
            return "no_thorchain_transfer"
        if node["role"] != "traced":
            return "not_a_wallet"
        if got < min_usd:
            return "below_min_usd_to_expand"
        if self.mark_if_busy(address):
            return "busy"
        node["label"] = node["label"] or "THORChain payout of a swap from Tron"
        return "followed"

    # ---------- the walk ----------
    def run(self, hop_0: list[str], policy: ExpansionPolicy) -> None:
        """The walk from `hop_0`, the addresses of hop 0 that are followed, already among the nodes. Each hop follows
        the addresses of its frontier; the frontier of the next hop is chosen by `policy`: the traced wallets that
        received at least policy.min_usd in this hop and were not followed before, the most first, up to policy.cap
        of them that are not busy. The files are written after every hop."""
        frontier = hop_0
        for h in range(policy.hops):
            received = self.expand_hop(frontier, h + 1)
            candidates = worth_following(received, self.nodes, policy.min_usd)
            frontier, busy = self.next_frontier(candidates, policy.cap)
            last = h + 1 == policy.hops
            print(f"hop {h + 1} done: {len(received)} plain addresses received money and are not followed yet, "
                  f"{len(candidates)} of them at least USD {policy.min_usd:,}; {busy} of those are busy (bots or services); "
                  + ("last hop, not followed further" if last else f"{len(frontier)} are followed next"), flush=True)
            self.save()
            if last or not frontier:
                break

    def expand_hop(self, frontier: list[str], hop: int) -> dict[str, float]:
        """Follows every address of the frontier (expand). Returns the USD that each traced wallet not followed yet
        received from them in this hop."""
        received = defaultdict(float)
        for i, address in enumerate(frontier, 1):
            for wallet, usd in self.expand(address, hop):
                received[wallet] += usd
            if i % 25 == 0 or i == len(frontier):
                print(f"  hop {hop}: {i}/{len(frontier)} addresses expanded, {len(self.nodes)} addresses seen, "
                      f"{self.blockscout.calls} API calls, {time.time() - self.started:.0f} s", flush=True)
        return {wallet: usd for wallet, usd in received.items() if not self.nodes[wallet]["expanded"]}

    def expand(self, address: str, hop: int) -> list[tuple[str, float]]:
        """Follows one address: stores its transfers out that left after the money arrived (with the payments through
        contracts if config.FOLLOW_THROUGH_CONTRACTS), marks the vaults its router deposits name, and finds the
        funders of a seed in the first hop. Returns (wallet, USD) for each payment to a traced wallet not followed
        yet."""
        data = self.fetch(address, "from")
        for other, other_meta in data["meta"].items():
            self.meta.setdefault(other, other_meta)
        via, complete_via = [], True
        if config.FOLLOW_THROUGH_CONTRACTS:
            via, complete_via = self.through_contracts(address, data["rows"], data["meta"])
        followed = self.nodes[address]
        paid = []
        for row in data["rows"] + via:
            if row.get("vault") and row["dst"] in self.routers:
                self.mark_vault(row["vault"])
            if row["src"] != address or row["timestamp"] < followed["first_seen"]:   # only what left after it arrived
                continue
            usd = self.keep(row, hop)
            if usd is None:
                continue
            receiver = self.node(row["dst"], hop, row["timestamp"])
            if receiver["role"] == "funder":                # paid a seed earlier, now receives from us: follow it
                receiver["role"], receiver["hop"] = "traced", hop
            if receiver["role"] == "traced" and not receiver["expanded"]:
                paid.append((receiver["address"], usd))
        followed["expanded"], followed["complete"] = True, data["complete"] and complete_via
        if hop == 1 and followed["role"] == "seed":           # where the seeds' money came from
            self.find_funders(address)
        return paid

    def find_funders(self, seed: str) -> None:
        """The wallets that paid `seed` (other seeds aside): their transfers into the seed are stored as hop 0, and a
        plain wallet first seen here becomes a funder at hop -1, which is not followed."""
        inflow = self.fetch(seed, "to")
        for other, other_meta in inflow["meta"].items():
            self.meta.setdefault(other, other_meta)
        for row in inflow["rows"]:                  # seed-to-seed payments are already hop-1 transfers
            if row["dst"] == seed and self.roles.get(row["src"]) != "seed" and self.keep(row, 0) is not None:
                payer = self.node(row["src"], -1, row["timestamp"])
                if payer["role"] == "traced" and payer["hop"] == -1:
                    payer["role"] = "funder"         # sent money into a seed; not followed further

    def next_frontier(self, candidates: list[str], cap: int) -> tuple[list[str], int]:
        """The addresses of the next hop: the first `cap` of the candidates that are not busy. A busy one becomes an
        exit and does not take a place. Returns the frontier and the number of busy wallets."""
        frontier, busy = [], 0
        for candidate in candidates:
            if len(frontier) >= cap:
                break
            if self.mark_if_busy(candidate):
                busy += 1
            else:
                frontier.append(candidate)
        return frontier, busy

    def mark_if_busy(self, address: str) -> bool:
        """Whether `address` is busy by the rule rules.is_busy, applied to its activity. A busy address becomes an
        exit of type busy and is not followed."""
        transactions, token_transfers = self.activity(address)
        if is_busy(transactions, token_transfers):
            node = self.nodes[address]
            node["role"], node["exit_type"] = "exit", "busy"
            node["label"] = f"{transactions:,} transactions, {token_transfers:,} token transfers (bot or service?)"
            return True
        return False

    def save(self) -> None:
        """Writes transfers.csv, addresses.csv and skipped_tokens.csv of the snapshot as they are now."""
        write_csv(self.snapshot / "transfers.csv",
                  sorted(self.edges, key=lambda edge: (edge["timestamp"], edge["tx_hash"], str(edge["idx"]))),
                  fields.TRANSFERS)
        write_csv(self.snapshot / "addresses.csv",
                  sorted(self.nodes.values(), key=lambda node: (node["hop"], node["address"])), fields.ADDRESSES)
        skipped = [{"token": token, **counts} for token, counts in self.skipped.items()]
        write_csv(self.snapshot / "skipped_tokens.csv", sorted(skipped, key=lambda row: -row["transfers"]),
                  fields.SKIPPED_TOKENS)


def run(args: argparse.Namespace, blockscout: Blockscout, folders: Folders) -> None:
    """step2_trace.py with its parsed options."""
    start, end, preview = window_until_now(args.case, args.days, datetime.now(timezone.utc))
    case_folder = folders.case(args.case)
    snapshot = case_folder / (f"until_{end:%Y-%m-%dT%H}" + (f"_{args.tag}" if args.tag else ""))
    if not (case_folder / "seeds.csv").exists():
        raise SystemExit(f"run step 1 first: python step1_seeds_and_labels.py {args.case}")
    print(f"{config.CASES[args.case]['title']}: {start:%Y-%m-%d %H:%M} to {end:%Y-%m-%d %H:%M} UTC, "
          f"{args.hops} hops -> {snapshot}")
    if preview:
        print("PREVIEW: the window has not ended yet, so this snapshot will be incomplete and change on later runs")

    inputs, caches = open_snapshot(folders, args.case, snapshot)
    tracer = Tracer(start, end, snapshot, blockscout, caches, inputs)
    if args.cap and not args.tag:
        raise SystemExit("--cap needs a --tag, so that the snapshot made with the default cap is not overwritten")
    policy = ExpansionPolicy.of_settings(args.hops, args.cap)
    seeds = tracer.seeds_at_hop_0()
    theft = tracer.theft_recipients(seeds) if config.THEFT_RECIPIENTS else []
    tracer.run(seeds + theft, policy)
    roles = defaultdict(int)
    for node in tracer.nodes.values():
        roles[node["role"]] += 1
    info = {"case": args.case, "start": tracer.start, "end": tracer.end, "preview": preview, "hops": args.hops,
            "tag": args.tag, "seed_files": seed_files_used(folders.code, args.case),
            "ethereum_seeds_by_role": dict(Counter(tracer.roles.values())),
            "finished_at": now_iso(), "seconds": round(time.time() - tracer.started),
            "api_calls": tracer.blockscout.calls, "api_retries": tracer.blockscout.retries,
            "transfers": len(tracer.edges), "addresses": len(tracer.nodes), "addresses_by_role": dict(roles),
            "incomplete_addresses": sum(1 for node in tracer.nodes.values() if node["complete"] is False),
            "theft_recipients": theft,
            "cap_per_hop": policy.cap,
            "thorchain_vaults": tracer.vault_counts(),
            "settings": {name: getattr(config, name) for name in SETTINGS}}
    (snapshot / "run_info.json").write_text(json.dumps(info, indent=2))
    print(json.dumps({key: info[key] for key in ("transfers", "addresses", "addresses_by_role",
                                                 "incomplete_addresses", "api_calls", "seconds")}, indent=1))
    print(f"next: python step3_build_network.py {args.case}")
