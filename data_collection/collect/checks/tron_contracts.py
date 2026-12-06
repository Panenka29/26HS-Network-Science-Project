"""The contracts where the Tron trace stops (check_tron_contracts.py): what TronGrid says about each one, whom it paid
inside the window, and the addresses that many of them paid most of their money to (collectors). The reads of a
contract or a collector are kept as plain json files in <snapshot>/cache/contract_details/.

Reads the snapshot's run_info.json, addresses.csv and network_nodes.csv, Dune's list of Tron exchange wallets and, with
--blocklist, a list of addresses; writes contract_exits.csv and contract_exits_info.json into the snapshot folder.
check_tron_contracts.py calls run(args, trongrid, folders).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import time
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd

from collect import config, fields
from collect.api.trongrid import TronGrid
from collect.cache import Cache, JsonFiles
from collect.csv_files import write_csv
from collect.domain import TRON_USDT, now_iso, tron_address
from collect.folders import Folders
from collect.labels import load_tron_exchanges
from collect.snapshots import newest_snapshot


def as_base58(address: str | None) -> str | None:
    """A Tron address in its base58check form (T...); one given in hex is converted."""
    return tron_address(address) if address and not address.startswith("T") else address


def read_contract(trongrid: TronGrid, details: Cache, address: str, start_ms: int, end_ms: int) -> dict:
    """The four reads for one contract, as one dictionary (kept in `details` by address)."""
    if details.contains(address):
        return details.get(address)
    contract = trongrid.contract(address)
    account, account_complete = trongrid.pages(f"accounts/{address}", {})
    account = account[0] if account else {}
    params = {"min_timestamp": start_ms, "max_timestamp": end_ms - 1, "limit": 200}
    usdt, usdt_complete = trongrid.pages(f"accounts/{address}/transactions/trc20",
                                         {**params, "only_from": "true", "contract_address": TRON_USDT})
    internal, internal_complete = trongrid.pages(f"accounts/{address}/internal-transactions", params)
    paid = []
    for item in usdt:
        if item.get("type") == "Transfer" and item.get("from") == address:
            decimals = int((item.get("token_info") or {}).get("decimals") or 6)
            paid.append({"to": item.get("to") or "", "symbol": "USDT",
                         "amount": int(item.get("value") or 0) / 10 ** decimals,
                         "ms": item.get("block_timestamp") or 0})
    for item in internal:
        data = item.get("data") or {}
        sun = int(((data.get("call_value") or {}).get("_")) or 0)
        if (data.get("rejected") or sun <= 0 or not item.get("to_address")
                or as_base58(item.get("from_address")) != address):
            continue
        paid.append({"to": as_base58(item["to_address"]), "symbol": "TRX", "amount": sun / 1e6,
                     "ms": item.get("block_timestamp") or 0})
    usdt_now = 0
    for held in account.get("trc20") or []:
        if TRON_USDT in held:
            usdt_now = int(held[TRON_USDT]) / 1e6
    account_name = bytes.fromhex(account.get("account_name") or "").decode("utf-8", "replace")
    record = {"name": contract.get("name") or "", "creator": contract.get("origin_address") or "",
              "code_hash": contract.get("code_hash") or "", "creation_tx": contract.get("trx_hash") or "",
              "created_by_contract": account_name == "CreatedByContract",
              "trx_now": (account.get("balance") or 0) / 1e6, "usdt_now": usdt_now,
              "out": paid, "complete": bool(account_complete and usdt_complete and internal_complete)}
    details.set(address, record)
    return record


COLLECTOR_MIN_CONTRACTS = 5


def read_collector(trongrid: TronGrid, details: Cache, address: str, start_ms: int, end_ms: int) -> dict:
    """Account and USDT transfers of one collector inside the window (kept in `details` as collector_<address>)."""
    name = f"collector_{address}"
    if details.contains(name):
        return details.get(name)
    account, _ = trongrid.pages(f"accounts/{address}", {})
    account = account[0] if account else {}
    params = {"min_timestamp": start_ms, "max_timestamp": end_ms - 1, "limit": 200, "contract_address": TRON_USDT}
    rows = {}
    complete = True
    for only, direction, other in (("only_to", "in", "from"), ("only_from", "out", "to")):
        items, ok = trongrid.pages(f"accounts/{address}/transactions/trc20", {**params, only: "true"})
        complete = complete and ok
        rows[direction] = [{"other": item.get(other) or "", "usdt": int(item.get("value") or 0) / 1e6,
                            "ms": item.get("block_timestamp") or 0}
                           for item in items if item.get("type") == "Transfer"]
    usdt_now = sum(int(held[TRON_USDT]) for held in account.get("trc20") or [] if TRON_USDT in held) / 1e6
    record = {"type": account.get("type") or "plain account", "trx_now": (account.get("balance") or 0) / 1e6,
              "usdt_now": usdt_now, "in": rows["in"], "out": rows["out"], "complete": complete}
    details.set(name, record)
    return record


@dataclass(frozen=True, slots=True)
class ContractReads:
    """The TronGrid reads of the check inside the snapshot's window, kept in `details` (read, collector)."""
    trongrid: TronGrid
    details: Cache
    start_ms: int
    end_ms: int

    def contract(self, address: str) -> dict:
        """The stored or downloaded reads of one contract (read_contract)."""
        return read_contract(self.trongrid, self.details, address, self.start_ms, self.end_ms)

    def collector(self, address: str) -> dict:
        """The stored or downloaded reads of one collector (read_collector)."""
        return read_collector(self.trongrid, self.details, address, self.start_ms, self.end_ms)


def details_in(snapshot: Path) -> JsonFiles:
    """The store of the reads, <snapshot>/cache/contract_details/ (plain json files), with its folder made."""
    folder = snapshot / "cache" / "contract_details"
    folder.mkdir(parents=True, exist_ok=True)
    return JsonFiles(folder)


def read_blocklist(path: str | None) -> set[str] | None:
    """The addresses of --blocklist, one per line; None without the option."""
    if not path:
        return None
    return {line.strip() for line in Path(path).read_text().splitlines() if line.strip()}


def contract_exits(addresses: pd.DataFrame, limit: int | None) -> pd.DataFrame:
    """The exits of type contract of the snapshot by address; with --limit only the first of them."""
    targets = addresses[(addresses["role"] == "exit") & (addresses["exit_type"] == "contract")].sort_values("address")
    if limit:
        targets = targets.head(limit)
    return targets


def receiver_classes(roles: dict[str, str], exchanges: dict) -> Callable[[str], str]:
    """The class of a receiver, first match wins: its role in the snapshot; exchange (Dune's Tron list); else outside
    the snapshot."""
    def receiver_class(address: str) -> str:
        if address in roles:
            return roles[address]
        if address in exchanges:
            return "exchange"
        return "outside the snapshot"
    return receiver_class


def usd_of(payment: dict) -> float:
    """USD of a payment out at the fixed prices: TRX at TRX_PRICE_USD, USDT at 1."""
    return payment["amount"] * (config.TRX_PRICE_USD if payment["symbol"] == "TRX" else 1.0)


# ---------- the contracts ----------

def contract_row(contract: Any, reads: dict, nodes: pd.DataFrame, receiver_class: Callable[[str], str],
                 listed: set[str] | None) -> dict:
    """The row of contract_exits.csv of a contract (a row of addresses.csv) with its reads: what it is, what it holds
    now, what it paid out and to whom (the receiver it paid most, USD by class of receiver)."""
    usd = Counter()
    per_receiver = Counter()
    for payment in reads["out"]:
        value = usd_of(payment)
        usd[receiver_class(payment["to"])] += value
        per_receiver[payment["to"]] += value
    top = per_receiver.most_common(1)[0][0] if per_receiver else ""
    return {"address": contract.address, "hop": contract.hop,
            "usd_in": round(float(nodes["s_in"].get(contract.address, 0)), 2),
            "name": reads["name"], "creator": reads["creator"], "created_by_contract": reads["created_by_contract"],
            "code_hash": reads["code_hash"], "creation_tx": reads["creation_tx"],
            "trx_now": round(reads["trx_now"], 2), "usdt_now": round(reads["usdt_now"], 2),
            "usdt_out": round(sum(payment["amount"] for payment in reads["out"] if payment["symbol"] == "USDT"), 2),
            "trx_out": round(sum(payment["amount"] for payment in reads["out"] if payment["symbol"] == "TRX"), 2),
            "n_out": len(reads["out"]), "receivers": len(per_receiver), "top_receiver": top,
            "top_receiver_class": receiver_class(top) if top else "",
            "usd_out_by_class": "|".join(f"{name}:{value:.0f}" for name, value in usd.most_common()),
            "on_blocklist": "" if listed is None else contract.address in listed, "complete": reads["complete"]}


def contract_table(rows: list[dict]) -> pd.DataFrame:
    """The rows as a table, with the number of contracts of the same creator in this check."""
    table = pd.DataFrame(rows)
    per_creator = table[table["creator"] != ""].groupby("creator").size()
    table["creator_contracts"] = table["creator"].map(per_creator).fillna(0).astype(int)
    return table


def group_summary(group: pd.DataFrame, raw: dict[str, dict], receiver_class: Callable[[str], str]) -> dict:
    """The counts of a group of contracts: names, creators, code, what they paid out and to which class of receiver,
    what they hold now, incomplete reads."""
    usd_class = Counter()
    for reads in (raw[address] for address in group["address"]):
        for payment in reads["out"]:
            usd_class[receiver_class(payment["to"])] += usd_of(payment)
    return {"contracts": len(group), "with a name": int((group["name"] != "").sum()),
            "usd_in": round(float(group["usd_in"].sum())),
            "different creators": int(group.loc[group["creator"] != "", "creator"].nunique()),
            "contracts of the 3 busiest creators": [int(count) for count in group[group["creator"] != ""]
                                                    .groupby("creator").size().sort_values(ascending=False).head(3)],
            "different code": int(group.loc[group["code_hash"] != "", "code_hash"].nunique()),
            "contracts with the 3 most common codes": [int(count) for count in group[group["code_hash"] != ""]
                                                       .groupby("code_hash").size().sort_values(ascending=False)
                                                       .head(3)],
            "created by another contract": int(group["created_by_contract"].sum()),
            "different receivers of what they paid out": len({payment["to"] for address in group["address"]
                                                              for payment in raw[address]["out"]}),
            "paid something out in the window": int((group["n_out"] > 0).sum()),
            "usd_out_by_receiver_class": {name: round(value) for name, value in usd_class.most_common()},
            "hold now at least USD 1,000": int(((group["usdt_now"] + group["trx_now"] * config.TRX_PRICE_USD)
                                                >= 1000).sum()),
            "usdt_now": round(float(group["usdt_now"].sum())), "trx_now": round(float(group["trx_now"].sum())),
            "incomplete": int((~group["complete"]).sum())}


def print_counts(title: str, counts: dict) -> None:
    """A title line, then one line per count."""
    print(f"\n{title}:")
    for name, count in counts.items():
        print(f"  {name}: {count}")


def summarize_groups(table: pd.DataFrame, raw: dict[str, dict], receiver_class: Callable[[str], str],
                     listed: set[str] | None) -> dict[str, dict]:
    """The counts of all contracts, or with --blocklist of those on it and those not on it; printed and returned."""
    groups = {"all": table}
    if listed is not None:
        groups = {"on the blocklist": table[table["on_blocklist"] == True],
                  "not on it": table[table["on_blocklist"] == False]}
    summary = {}
    for label, group in groups.items():
        summary[label] = group_summary(group, raw, receiver_class)
        print_counts(label, summary[label])
    return summary


# ---------- the collectors ----------

def collector_summary(address: str, reads: dict, contracts: set[str], receiver_class: Callable[[str], str],
                      listed: set[str] | None) -> dict:
    """The counts of one collector from its reads: the USDT it received, from the contracts of this check among
    others, and what it paid out, by class of receiver; with --blocklist, its senders and receivers on the list."""
    received, paid = (pd.DataFrame(reads["in"], columns=["other", "usdt", "ms"]),
                      pd.DataFrame(reads["out"], columns=["other", "usdt", "ms"]))
    from_contracts = received["other"].isin(contracts)
    counts = {"contracts of this check that pay it": len(contracts), "account type": reads["type"],
              "usdt_now": round(reads["usdt_now"]), "trx_now": round(reads["trx_now"]),
              "usdt transfers in": len(received), "senders": int(received["other"].nunique()),
              "usdt in": round(float(received["usdt"].sum())),
              "usdt in from the contracts of this check": round(float(received.loc[from_contracts, "usdt"].sum())),
              "usdt transfers out": len(paid), "receivers": int(paid["other"].nunique()),
              "usdt out": round(float(paid["usdt"].sum())),
              "largest receiver's share of usdt out": round(float(paid.groupby("other")["usdt"].sum().max()
                                                                  / paid["usdt"].sum()), 3) if len(paid) else 0,
              "usdt out by receiver class": {name: round(usdt) for name, usdt in
                                             paid.groupby(paid["other"].map(receiver_class))["usdt"].sum().items()},
              "lists complete": reads["complete"], "on_blocklist": "" if listed is None else address in listed}
    if listed is not None:
        listed_senders, listed_receivers = received["other"].isin(listed), paid["other"].isin(listed)
        counts["senders on the blocklist"] = int(received.loc[listed_senders, "other"].nunique())
        counts["usdt in from senders on the blocklist"] = round(float(received.loc[listed_senders, "usdt"].sum()))
        counts["receivers on the blocklist"] = int(paid.loc[listed_receivers, "other"].nunique())
        counts["usdt out to receivers on the blocklist"] = round(float(paid.loc[listed_receivers, "usdt"].sum()))
    return counts


def check_collectors(reads: ContractReads, table: pd.DataFrame, receiver_class: Callable[[str], str],
                     listed: set[str] | None) -> dict[str, dict]:
    """Every address that at least COLLECTOR_MIN_CONTRACTS contracts paid most of their money to: its reads and its
    counts, printed; returned as {"collector <n>": counts}, in the order of the addresses."""
    collectors = {}
    paid_by = table[table["top_receiver"] != ""].groupby("top_receiver")["address"].apply(set)
    for n, (address, contracts) in enumerate(sorted(paid_by[paid_by.map(len) >= COLLECTOR_MIN_CONTRACTS].items()), 1):
        collectors[f"collector {n}"] = collector_summary(address, reads.collector(address), contracts, receiver_class,
                                                         listed)
        print_counts(f"collector {n}", collectors[f"collector {n}"])
    return collectors


def run(args: argparse.Namespace, trongrid: TronGrid, folders: Folders) -> None:
    """check_tron_contracts.py with its parsed options."""
    case_folder = folders.case(args.case)
    snapshot = case_folder / args.snapshot if args.snapshot else newest_snapshot(case_folder, "tron_until")
    info = json.loads((snapshot / "run_info.json").read_text())
    start_ms = int(pd.Timestamp(info["start"]).timestamp() * 1000)
    end_ms = int(pd.Timestamp(info["end"]).timestamp() * 1000)
    addresses = pd.read_csv(snapshot / "addresses.csv", low_memory=False)
    nodes = pd.read_csv(snapshot / "network_nodes.csv", low_memory=False).set_index("address")
    receiver_class = receiver_classes(addresses.set_index("address")["role"].to_dict(),
                                      load_tron_exchanges(folders.labels))
    listed = read_blocklist(args.blocklist)
    targets = contract_exits(addresses, args.limit)
    reads = ContractReads(trongrid, details_in(snapshot), start_ms, end_ms)
    started = time.time()

    rows, raw = [], {}
    for i, contract in enumerate(targets.itertuples(), 1):
        raw[contract.address] = reads.contract(contract.address)
        rows.append(contract_row(contract, raw[contract.address], nodes, receiver_class, listed))
        if i % 20 == 0 or i == len(targets):
            print(f"  {i}/{len(targets)} contracts read, {trongrid.calls} TronGrid calls, "
                  f"{time.time() - started:.0f} s", flush=True)
    table = contract_table(rows)
    summary = summarize_groups(table, raw, receiver_class, listed)
    if args.limit:
        print(table.drop(columns=["address", "creator", "top_receiver", "creation_tx"]).to_string())
        return
    collectors = check_collectors(reads, table, receiver_class, listed)
    write_csv(snapshot / "contract_exits.csv", table.to_dict("records"), fields.CONTRACT_EXITS)
    record = {"snapshot": snapshot.name, "window_start": info["start"], "window_end": info["end"],
              "finished_at": now_iso(), "seconds": round(time.time() - started),
              "trongrid_calls": trongrid.calls, "trongrid_retries": trongrid.retries,
              "blocklist": Path(args.blocklist).name if args.blocklist else "",
              "blocklist_sha256": (hashlib.sha256(Path(args.blocklist).read_bytes()).hexdigest() if args.blocklist
                                   else ""),
              "summary": summary, "collectors": collectors,
              "settings": {name: getattr(config, name) for name in ("TRON_API", "TRON_MAX_PAGES", "TRX_PRICE_USD")}}
    (snapshot / "contract_exits_info.json").write_text(json.dumps(record, indent=2))
    print(f"\nwrote contract_exits.csv ({len(table)} rows) and contract_exits_info.json in {snapshot}")
