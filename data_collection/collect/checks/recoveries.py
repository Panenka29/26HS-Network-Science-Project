"""Where the stolen tokens went after the trace (find_recoveries.py): every token transfer out of a seed or traced wallet
and every transfer into 0xd45e... or 0x690c..., who moved it (the holder, an approved spender, the token's issuer),
and what kind of move it was. The printed summary is in collect/reports/recoveries.py. Blockscout reads are kept in
<snapshot>/cache/recovery/ (RecoveryCaches); step 2's downloads in <snapshot>/cache/ are read as they are.

The check is made for the case binance: the two addresses (binance.COLLECTOR, binance.HOT_WALLET) are Binance's, and
the FBI's list it reads is binance.FBI_LIST. Another case is refused.

Reads the snapshot's run_info.json, transfers.csv and addresses.csv, the seed files of the case and the addresses.csv
of the other until_* snapshots; writes recoveries.csv and recoveries_info.json into the snapshot folder.
find_recoveries.py calls run(args, blockscout, folders).
"""
from __future__ import annotations

import argparse
import json
import time
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd

from collect import config, fields
from collect.api.blockscout import Blockscout
from collect.binance import COLLECTOR, FBI_LIST, HOT_WALLET, refuse_other_case
from collect.cache import Cache, GzipJsonFiles, JsonFiles, ListedCache
from collect.csv_files import write_csv
from collect.domain import SAFE_TAGS, now_iso, short
from collect.folders import Folders
from collect.labels import load_tokens, service_type
from collect.records.ethereum import meta_of, transfer_row
from collect.reports.recoveries import summary

ENDS = {COLLECTOR, HOT_WALLET}
ZERO = "0x" + "0" * 40
WELL_KNOWN = {"ETH", "WETH", "USDT", "USDC", "DAI", "WBTC", "BTC", "BNB"}
OWN = {"the holder itself", "the holder's contract"}
# a sender with one of these roles makes a transfer of kind "moved by a wallet of the trail": a seed, a traced wallet,
# an address on the FBI's list or in a seed file
TRAIL_SIDE_ROLES = {"seed", "traced", "FBI list", "seed file"}
SECOND_LEGS = {"minted", "returned after a take-back", "sent in from outside our trail"}


@dataclass(frozen=True, slots=True)
class RecoveryCaches:
    """The stores of find_recoveries.py. A damaged file stops the run."""
    trace: ListedCache      # step 2's downloads in <snapshot>/cache/ (read only): <address>_from, <address>_sent
    downloads: Cache        # recovery/: <address>_sent of traced wallets, <0xd45e...>_token_transfers
    transactions: Cache     # recovery/tx/<hash>: sender, called address, method and status of one transaction
    tokens: Cache           # recovery/token_<address>.json (plain json): name, symbol, holders, rate of a token

    @classmethod
    def in_snapshot(cls, snapshot: Path) -> RecoveryCaches:
        """The stores in <snapshot>/cache/, with the folder recovery/tx/ made."""
        folder = snapshot / "cache"
        (folder / "recovery" / "tx").mkdir(parents=True, exist_ok=True)
        return cls(GzipJsonFiles(folder), GzipJsonFiles(folder / "recovery"), GzipJsonFiles(folder / "recovery" / "tx"),
                   JsonFiles(folder / "recovery"))


class Finder:
    """The token transfers out of a snapshot's seeds and traced wallets, and who moved each one. It holds what the
    snapshot, the seed files and the other snapshots say about the addresses; candidates() makes the rows, resolve()
    looks up who sent each transaction within the call budget, classify() and refine() give each row its kind."""

    def __init__(self, folders: Folders, case: str, snapshot: Path, max_calls: int, pages: int, refresh: bool,
                 blockscout: Blockscout, caches: RecoveryCaches) -> None:
        self.case, self.snapshot, self.max_calls, self.pages, self.refresh = case, snapshot, max_calls, pages, refresh
        self.case_folder = folders.case(case)
        self.blockscout = blockscout
        self.caches = caches
        info = json.loads((snapshot / "run_info.json").read_text())
        self.start, self.end = info["start"], info["end"]
        self.cache_key = [info["settings"]["MAX_PAGES"], self.start, self.end]
        self.transfers = pd.read_csv(snapshot / "transfers.csv", dtype={"idx": str, "token": str},
                                     keep_default_na=False)
        addresses = pd.read_csv(snapshot / "addresses.csv", low_memory=False)
        addresses["address"] = addresses["address"].str.lower()
        self.addresses = addresses.set_index("address")
        self.holders = set(addresses.address[addresses.role.isin(["seed", "traced"])])
        is_contract = addresses.is_contract.astype(str).str.lower() == "true"
        self.safes = set(addresses.address[is_contract & addresses.name.isin(config.WALLET_CONTRACT_NAMES)])
        self.contract_holders = set(addresses.address[is_contract]) - self.safes
        self.tokens = load_tokens(folders.tokens)
        self.listed_symbols = {symbol.upper() for symbol, _ in self.tokens.values()}
        self.fbi = set(pd.read_csv(folders.seeds / FBI_LIST)["address"].str.lower())
        public_reports = pd.read_csv(folders.seeds / f"{case}_public_reports.csv")
        self.public_reports = dict(zip(public_reports["address"].str.lower(), public_reports["role"]))
        self.other_snapshots = {}
        for path in sorted(self.case_folder.glob("until_*/addresses.csv")):
            if path.parent == snapshot:
                continue
            other = pd.read_csv(path, usecols=["address", "role"])
            self.other_snapshots[path.parent.name] = dict(zip(other.address.str.lower(), other.role))
        self.calls_at_start = blockscout.calls
        self.calls_by = defaultdict(int)
        self.extra_meta = {}

    # ---------- reads (cached) ----------
    def calls_left(self) -> int:
        """The Blockscout calls that --max-calls still allows in this run."""
        return self.max_calls - (self.blockscout.calls - self.calls_at_start)

    def counted(self, purpose: str, read: Callable[..., Any], *args: Any, **options: Any) -> Any:
        """read(*args, **options), with its Blockscout calls counted under `purpose`."""
        calls_before = self.blockscout.calls
        answer = read(*args, **options)
        self.calls_by[purpose] += self.blockscout.calls - calls_before
        return answer

    def seed_sent(self) -> dict[str, dict]:
        """Hash -> {from, to, method} of the seeds' own transactions in step 2's cache."""
        sent = {}
        for name in self.caches.trace.keys():
            if not name.endswith("_sent"):
                continue
            seed = name.split("_")[0]
            for tx_hash, (to, method) in self.caches.trace.get(name)["txs"].items():
                sent[tx_hash] = {"from": seed, "to": to, "method": method}
        return sent

    def traced_sent(self, wallet: str) -> dict | None:
        """The transactions that `wallet` sent inside the window, as in Tracer.sent_transactions of step 2."""
        name = f"{wallet}_sent"
        if self.caches.downloads.contains(name):
            stored = self.caches.downloads.get(name)
            if stored.get("key") == self.cache_key:
                return stored
        if self.calls_left() <= 0:
            return None
        try:
            items, complete = self.counted("own transactions of traced wallets", self.blockscout.get_items,
                                           f"addresses/{wallet}/transactions", {"filter": "from"},
                                           since=self.start, max_pages=self.cache_key[0])
        except RuntimeError as error:
            print(f"  ! transactions of {short(wallet)} not read: {error}", flush=True)
            return None
        transactions = {item["hash"].lower(): [((item.get("to") or {}).get("hash") or "").lower(),
                                               item.get("method") or ""]
                        for item in items if self.start <= (item.get("timestamp") or "") < self.end}
        stored = {"key": self.cache_key, "complete": complete, "txs": transactions}
        self.caches.downloads.set(name, stored)
        return stored

    def transaction(self, tx_hash: str) -> dict | None:
        """Sender, called address (with name, contract flag and tags), method and status of one transaction."""
        if self.caches.transactions.contains(tx_hash):
            return self.caches.transactions.get(tx_hash)
        if self.calls_left() <= 0:
            return None
        try:
            answer = self.counted("single transactions", self.blockscout.get, f"transactions/{tx_hash}")
        except RuntimeError as error:
            print(f"  ! transaction {tx_hash[:12]} not read: {error}", flush=True)
            return None
        if not answer:
            return None
        sender, receiver = answer.get("from") or {}, answer.get("to") or {}
        sender_meta = meta_of(sender) if sender else {"name": "", "tags": ""}
        receiver_meta = meta_of(receiver) if receiver else {"is_contract": False, "name": "", "tags": ""}
        slim = {"from": (sender.get("hash") or "").lower(), "from_name": sender_meta["name"],
                "from_tags": sender_meta["tags"], "to": (receiver.get("hash") or "").lower(),
                "to_name": receiver_meta["name"], "to_is_contract": receiver_meta["is_contract"],
                "to_tags": receiver_meta["tags"], "to_proxy_type": receiver.get("proxy_type"),
                "method": answer.get("method") or "", "status": answer.get("status"),
                "timestamp": answer.get("timestamp")}
        self.caches.transactions.set(tx_hash, slim)
        return slim

    def token_info(self, token: str) -> dict | None:
        """Name, symbol, type, holders and exchange rate of a token from Blockscout (cached)."""
        name = f"token_{token}"
        if self.caches.tokens.contains(name):
            return self.caches.tokens.get(name)
        if self.calls_left() <= 0:
            return None
        answer = self.counted("token data", self.blockscout.get, f"tokens/{token}") or {}
        slim = {"name": answer.get("name"), "symbol": answer.get("symbol"), "type": answer.get("type"),
                "holders": answer.get("holders_count") or answer.get("holders"),
                "exchange_rate": answer.get("exchange_rate"), "reputation": answer.get("reputation"),
                "read_at": now_iso()}
        self.caches.tokens.set(name, slim)
        return slim

    def collector_items(self) -> dict[str, Any]:
        """ERC-20 transfers of 0xd45e... in and out, newest first, back to the window start (cached; --refresh reads
        them again)."""
        name = f"{COLLECTOR}_token_transfers"
        if self.caches.downloads.contains(name) and not self.refresh:
            return self.caches.downloads.get(name)
        items, params = [], {"type": "ERC-20"}
        complete = False
        for _ in range(self.pages):
            answer = self.counted("pages of 0xd45e's token transfers", self.blockscout.get,
                                  f"addresses/{COLLECTOR}/token-transfers", params) or {}
            page = answer.get("items") or []
            items += page
            next_page = answer.get("next_page_params")
            if not next_page or not page or (page[-1].get("timestamp") or "") < self.start:
                complete = True
                break
            params = {"type": "ERC-20", **next_page}
        data = {"items": items, "complete": complete, "fetched_at": now_iso()}
        self.caches.downloads.set(name, data)
        return data

    # ---------- tags ----------
    def role(self, address: str) -> str:
        """The role of an address as the rows name it: its role (and exit type) in the snapshot, else on the FBI list,
        in a seed file, or outside our data."""
        address = (address or "").lower()
        if address == ZERO:
            return "zero address"
        if address in self.addresses.index:
            role, exit_type = self.addresses.at[address, "role"], self.addresses.at[address, "exit_type"]
            named = role + (f" {exit_type}" if isinstance(exit_type, str) and exit_type else "")
        elif address in self.fbi:
            named = "FBI list"
        elif address in self.public_reports:
            named = "seed file"
        else:
            named = "outside our data"
        if address in self.fbi and not named.startswith("FBI"):
            named += "; FBI list"
        return named

    def other_roles(self, address: str) -> str:
        """The roles of an address in the other until_* snapshots of the case."""
        return "; ".join(f"{snapshot}: {roles[address]}" for snapshot, roles in self.other_snapshots.items()
                         if address in roles)

    def token_note(self, token: str, symbol: str | None) -> str:
        """Whether the token is listed in tokens.csv; an unlisted one with the symbol of a well-known or listed token
        is a look-alike."""
        if token in self.tokens or token == "":
            return "listed"
        text = str(symbol or "")
        plain = "".join(character for character in text if character.isascii() and character.isalnum()).upper()
        if not text.isascii() or plain in WELL_KNOWN or plain in self.listed_symbols:
            return "NOT LISTED, look-alike symbol"
        return "NOT LISTED"

    def usd(self, token: str, amount: float) -> float | None:
        """USD at the fixed prices: ETH, or a listed token; None for any other token."""
        if token == "":
            return round(amount * config.ETH_PRICE_USD, 2)
        if token in self.tokens:
            return round(amount * self.tokens[token][1], 2)
        return None

    # ---------- the candidates ----------
    def candidates(self) -> list[dict]:
        """The token transfers to classify: out of seeds and traced wallets and into the two ends in transfers.csv, the
        unlisted tokens out of them in step 2's cache, and 0xd45e...'s token transfers since the window start."""
        rows = {}

        def add(row: dict, source: str) -> None:
            """One row per transfer (its hash and position); the first source that names a transfer is kept."""
            key = (row["tx_hash"].lower(), str(row["idx"]))
            if key not in rows:
                rows[key] = {"tx_hash": row["tx_hash"].lower(), "idx": str(row["idx"]), "timestamp": row["timestamp"],
                             "kind_of_transfer": row.get("kind", "token"), "token": (row.get("token") or "").lower(),
                             "symbol": row.get("symbol"), "amount": float(row["amount"]), "src": row["src"].lower(),
                             "dst": row["dst"].lower(), "source": source}

        transfers = self.transfers
        for row in transfers[(transfers.kind == "token") & transfers.src.isin(self.holders)].to_dict("records"):
            add(row, "transfers.csv")
        for row in transfers[transfers.dst.isin(ENDS)].to_dict("records"):
            add(row, "transfers.csv")
        from_transfers = len(rows)
        for holder in sorted(self.holders):
            name = f"{holder}_from"
            if not self.caches.trace.contains(name):
                continue
            for row in self.caches.trace.get(name)["rows"]:
                if row["kind"] == "token" and row["src"] == holder and row["token"] not in self.tokens:
                    add(row, "cache, not listed")
        from_cache = len(rows) - from_transfers
        collector = self.collector_items()
        since_start = 0
        for item in collector["items"]:
            row = transfer_row(item, "token")
            if row and row["timestamp"] >= self.start:
                since_start += 1
                for party in (item.get("from") or {}, item.get("to") or {}):
                    if party.get("hash"):
                        self.extra_meta.setdefault(party["hash"].lower(),
                                                   meta_of(party) | {"raw_name": party.get("name")})
                add(row, "0xd45e (Blockscout)")
        from_collector = len(rows) - from_transfers - from_cache
        self.counts = {"transfers.csv": from_transfers, "cache, not listed": from_cache,
                       "0xd45e (Blockscout), new": from_collector,
                       "0xd45e (Blockscout), items since the window start": since_start,
                       "0xd45e pages complete back to the window start": collector["complete"],
                       "0xd45e pages fetched_at": collector["fetched_at"]}
        return list(rows.values())

    # ---------- who moved each transfer ----------
    def resolve(self, rows: list[dict]) -> list[dict]:
        """Who sent the transaction of each row: from the own transactions of the seeds (step 2's cache) and of the
        traced wallets, else from the transaction read alone, while the call budget lasts (the rows to the two ends
        first). Adds it to each row as _tx (None if it was not looked up)."""
        sent = self.seed_sent()
        to_read = sorted({row["src"] for row in rows if row["src"] in self.holders
                          and row["src"] not in self.contract_holders and row["src"] not in self.safes
                          and self.addresses.at[row["src"], "role"] == "traced"})
        print(f"own transactions: {len(sent)} from the seeds' cache; reading the lists of {len(to_read)} traced "
              f"wallets", flush=True)
        complete_lists = 0
        for wallet in to_read:
            listed = self.traced_sent(wallet)
            if listed is None:
                continue
            complete_lists += bool(listed["complete"])
            for tx_hash, (to, method) in listed["txs"].items():
                sent.setdefault(tx_hash, {"from": wallet, "to": to, "method": method})
        self.counts["traced wallets' own lists read"] = f"{len(to_read)} ({complete_lists} complete)"

        def priority(row: dict) -> tuple:
            """The order of the lookups, so that --max-calls is spent on these rows first: into one of the two ends,
            out of 0xd45e... or minted; then by source: transfers.csv, 0xd45e's pages, step 2's cache; then the rows of
            tokens noted NOT LISTED; then the earliest."""
            to_end = row["dst"] in ENDS or row["src"] == COLLECTOR or row["src"] == ZERO
            return (not to_end, row["source"] != "transfers.csv", row["source"] != "0xd45e (Blockscout)",
                    self.token_note(row["token"], row["symbol"]) != "NOT LISTED", row["timestamp"])

        looked, skipped = 0, 0
        for row in sorted(rows, key=priority):
            tx_hash, holder = row["tx_hash"], row["src"]
            own = sent.get(tx_hash)
            info = None
            if own and (own["from"] == holder or own["to"] == holder):
                info = {"from": own["from"], "to": own["to"], "method": own["method"], "status": "", "to_name": "",
                        "to_is_contract": None, "to_tags": ""}
            else:
                info = self.transaction(tx_hash)
                looked += info is not None
            if info is None:
                skipped += 1
            row["_tx"] = info
        self.counts["transactions not looked up (call budget)"] = len({row["tx_hash"] for row in rows
                                                                       if row["_tx"] is None})
        return rows

    def classify(self, row: dict) -> dict:
        """Fills in who moved the transfer of a row (mover) and what kind of move it was (kind), with the roles, tags
        and USD value; returns the row."""
        holder, info = row["src"], row["_tx"]
        sender = (info or {}).get("from", "")
        called = (info or {}).get("to", "")
        if holder == ZERO:
            mover = "mint"
        elif info is None:
            mover = "not looked up"
        elif sender == holder:
            mover = "the holder itself"
        elif called == holder:
            mover = "the holder's contract"
        else:
            meta = self.extra_meta.get(holder, {})
            is_contract = holder in self.contract_holders or (holder not in self.addresses.index
                                                              and meta.get("is_contract")
                                                              and meta.get("name") not in config.WALLET_CONTRACT_NAMES)
            mover = "not judged" if is_contract else "another party"
        on_trail = holder in self.holders
        row["token_note"] = self.token_note(row["token"], row["symbol"])
        row["dst_role"] = self.role(row["dst"])
        if mover == "mint":
            kind = "minted"
        elif mover in ("not looked up", "not judged"):
            kind = mover
        elif mover in OWN:
            kind = "own transfer" if on_trail else ("sent in from outside our trail" if row["dst"] in ENDS
                                                    else "own transfer, outside our trail")
        else:
            sender_role = self.role(sender)
            name, tags = info.get("to_name") or "", info.get("to_tags") or ""
            safe = name in config.WALLET_CONTRACT_NAMES or any(tag.lower() in SAFE_TAGS
                                                               for tag in tags.split("|") if tag)
            to_exit = row["dst_role"].startswith("exit") and "burn" not in row["dst_role"]
            if row["token_note"] == "NOT LISTED, look-alike symbol":
                kind = "address poisoning (fake token)"
            elif any(role in sender_role for role in TRAIL_SIDE_ROLES):
                kind = "moved by a wallet of the trail"
            elif called == row["token"] or safe:
                kind = "taken back"
            elif service_type(name, tags) or to_exit:
                kind = "moved through a service"
            else:
                kind = "other party, other"
        row["mover"], row["kind"] = mover, kind
        row["tx_sender"], row["called"] = sender, called
        row["tx_sender_role"] = self.role(sender) if sender else ""
        row["called_name"] = (info or {}).get("to_name") or ""
        row["called_tags"] = (info or {}).get("to_tags") or ""
        row["method"] = (info or {}).get("method") or ""
        row["tx_status"] = (info or {}).get("status") or ""
        row["listed"] = row["token"] in self.tokens or row["token"] == ""
        row["usd"] = self.usd(row["token"], row["amount"])
        row["src_role"] = self.role(holder)
        row["src_tags"] = self.tags_of(holder)
        row["src_other_snapshots"] = self.other_roles(holder) if kind != "own transfer" else ""
        row["in_window"] = self.start <= row["timestamp"] < self.end
        return row

    def tags_of(self, address: str) -> str:
        """The name and public tags of an address, from the snapshot or from the token transfers of 0xd45e..."""
        if address in self.addresses.index:
            parts = [self.addresses.at[address, "name"], self.addresses.at[address, "tags"]]
        else:
            meta = self.extra_meta.get(address, {})
            parts = [meta.get("name"), meta.get("tags")]
        return "|".join(dict.fromkeys(tag for text in parts if isinstance(text, str) for tag in text.split("|") if tag))

    def refine(self, recoveries: pd.DataFrame) -> pd.DataFrame:
        """Passes over all rows: poisoning by the same sender or contract, the service rule per transaction, the
        second leg of a take-back, and Blockscout's token data for unlisted tokens."""
        other = recoveries.mover == "another party"
        fake = recoveries.kind == "address poisoning (fake token)"
        senders, called = set(recoveries.loc[fake, "tx_sender"]) - {""}, set(recoveries.loc[fake, "called"]) - {""}
        recoveries.loc[other & ~recoveries.listed
                       & (recoveries.tx_sender.isin(senders) | recoveries.called.isin(called)), "kind"] = \
            "address poisoning (fake token)"
        service_txs = set(recoveries.loc[recoveries.kind == "moved through a service", "tx_hash"])
        recoveries.loc[(recoveries.kind == "other party, other") & recoveries.tx_hash.isin(service_txs), "kind"] = \
            "moved through a service"
        taken_back = recoveries[recoveries.kind == "taken back"]
        first = {}
        for row in taken_back.itertuples():
            key = (row.dst, row.token)
            first[key] = min(first.get(key, row.timestamp), row.timestamp)
        later = pd.Series([key in first and timestamp > first[key]
                           for key, timestamp in zip(zip(recoveries.src, recoveries.token), recoveries.timestamp)],
                          index=recoveries.index)
        recoveries.loc[recoveries.mover.isin(OWN) & later & recoveries.dst.isin(ENDS) & (recoveries.src != COLLECTOR),
                       "kind"] = "returned after a take-back"
        recoveries["usd_blockscout_now"] = None
        recoveries["tinfo"] = None
        want = (~recoveries.listed & (recoveries.token_note == "NOT LISTED")
                & recoveries.kind.isin(["taken back", "not judged"] + sorted(SECOND_LEGS))
                & (recoveries.src.isin(self.holders) | recoveries.dst.isin(ENDS)))
        fill = want | (~recoveries.listed & (recoveries.src.isin(ENDS) | recoveries.dst.isin(ENDS))
                       & (recoveries.token_note == "NOT LISTED"))
        for token in sorted(set(recoveries.loc[want, "token"])):
            info = self.token_info(token)
            if not info:
                continue
            of_token = recoveries.index[(recoveries.token == token) & fill]
            recoveries.loc[of_token, "tinfo"] = pd.Series([info] * len(of_token), index=of_token)
            if info.get("exchange_rate"):
                recoveries.loc[of_token, "usd_blockscout_now"] = (recoveries.loc[of_token, "amount"]
                                                                  * float(info["exchange_rate"])).round(2)
        return recoveries

    def stolen_into_trail(self) -> dict[str, float]:
        """{token: amount} that left the victims for seeds or traced wallets inside the window (step 2's cache of the
        victims' outgoing transfers, every token)."""
        stolen = defaultdict(float)
        for victim in self.addresses.index[self.addresses.role == "victim"]:
            name = f"{victim}_from"
            if not self.caches.trace.contains(name):
                continue
            for row in self.caches.trace.get(name)["rows"]:
                if row["src"] == victim and row["dst"] in self.holders:
                    stolen[row["token"]] += row["amount"]
        return stolen


def run(args: argparse.Namespace, blockscout: Blockscout, folders: Folders) -> None:
    """find_recoveries.py with its parsed options."""
    refuse_other_case(args.case, "find_recoveries.py")
    started = time.time()
    snapshot = folders.case(args.case) / args.snapshot
    finder = Finder(folders, args.case, snapshot, args.max_calls, args.pages, args.refresh, blockscout,
                    RecoveryCaches.in_snapshot(snapshot))
    print(f"snapshot {snapshot.name}: window {finder.start[:16]} to {finder.end[:16]} UTC; {len(finder.holders)} seeds "
          f"and traced wallets")
    rows = finder.candidates()
    print(f"candidates: {json.dumps(finder.counts)}", flush=True)
    rows = finder.resolve(rows)
    rows = [finder.classify(row) for row in rows]
    recoveries = pd.DataFrame(rows).drop(columns=["_tx"])
    recoveries = recoveries.sort_values(["timestamp", "tx_hash", "idx"]).reset_index(drop=True)
    recoveries = finder.refine(recoveries)
    write_csv(snapshot / "recoveries.csv", recoveries.astype(object).where(recoveries.notna(), "").to_dict("records"),
              fields.RECOVERIES)
    totals = summary(finder, recoveries)

    out_of_trail = recoveries[recoveries.in_window & recoveries.src.isin(finder.holders)]
    by_kind = {kind: {"transfers": int(len(group)), "transactions": int(group.tx_hash.nunique()),
                      "transfers_listed": int(group.listed.sum()), "usd_listed": round(float(group.usd.sum()), 2),
                      "usd_unlisted_blockscout_now": round(float(pd.to_numeric(group.usd_blockscout_now).sum()), 2)}
               for kind, group in recoveries.groupby("kind")}
    previous = snapshot / "recoveries_info.json"
    runs = json.loads(previous.read_text()).get("runs", []) if previous.exists() else []
    runs.append({"finished_at": now_iso(), "api_calls": blockscout.calls,
                 "api_calls_by_purpose": dict(finder.calls_by), "api_retries": blockscout.retries})
    info = {"case": args.case, "snapshot": snapshot.name, "window": [finder.start, finder.end],
            "candidates": finder.counts,
            "rows": int(len(recoveries)), "transactions": int(recoveries.tx_hash.nunique()),
            "out_of_trail_in_window": {"transfers": int(len(out_of_trail)), "wallets": int(out_of_trail.src.nunique())},
            "by_kind": by_kind,
            "by_mover": {mover: int(count) for mover, count in recoveries.mover.value_counts().items()},
            "comparison": totals, "max_calls": args.max_calls, "api_calls": blockscout.calls,
            "api_calls_by_purpose": dict(finder.calls_by), "api_retries": blockscout.retries,
            "seconds": round(time.time() - started), "finished_at": now_iso(),
            "runs": runs, "api_calls_all_runs": sum(each["api_calls"] for each in runs)}
    (snapshot / "recoveries_info.json").write_text(json.dumps(info, indent=2, default=str))
    print(f"\nwrote {snapshot / 'recoveries.csv'} ({len(recoveries)} rows) and recoveries_info.json; "
          f"Blockscout calls {blockscout.calls} ({dict(finder.calls_by)}), retries {blockscout.retries}")
