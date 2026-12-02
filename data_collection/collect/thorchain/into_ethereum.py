"""THORChain payouts into Ethereum linked to their deposits on Bitcoin or Tron (link_thorchain_into_eth.py).

THORChain pays a swap into ETH through its router with the memo OUT:<deposit hash>; the hash names the deposit on
Bitcoin or on Tron, so each link is an exact match. With --from-bitcoin the other way round: the swaps of a Bitcoin
snapshot to their payouts on Ethereum. The router call of a payout and the deposit it names are read once per hash and
kept in a store by hash (<snapshot>/cache/thorchain_into_eth/ or thorchain_to_eth/); a damaged file counts as missing
and is downloaded again.

Reads the router's payouts from a csv of the snapshot (--transfers), seeds.csv and the addresses.csv of the Bitcoin
snapshots (roles of the depositors); writes thorchain_into_eth.csv and thorchain_into_eth_info.json into the snapshot
folder (nothing with --limit). With --from-bitcoin it reads the Bitcoin snapshot's bridge_memos.csv and the newest
until_* snapshot's addresses.csv, and writes thorchain_to_eth.csv. link_thorchain_into_eth.py calls
run(args, blockscout, bitcoin, trongrid, folders).
"""
from __future__ import annotations

import argparse
import json
import time
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

from collect import config, fields
from collect.api.bitcoin import BitcoinApis
from collect.api.blockscout import Blockscout
from collect.api.trongrid import TronGrid
from collect.cache import Cache, GzipJsonFiles
from collect.csv_files import read_csv
from collect.domain import SAT, iso, iso_of, now_iso
from collect.folders import Folders
from collect.records.bitcoin import memo_of
from collect.records.tron import tron_summary
from collect.snapshots import newest_snapshot, window
from collect.thorchain.memos import OUT_MEMO, REFUND_MEMO


@dataclass(frozen=True, slots=True)
class IntoEthereumCaches:
    """The stores of the payouts into Ethereum, in <snapshot>/cache/thorchain_into_eth/. A damaged file counts as
    missing: its entry is downloaded again."""
    payout_calls: Cache         # tx/<hash>: sender (the vault), method and memo of a router payout
    bitcoin_deposits: Cache     # btc/<txid>: the Bitcoin deposit that a payout names, or that none was found
    tron_deposits: Cache        # tron/<hash>: the Tron deposit that a payout names, or that none was found

    @classmethod
    def in_snapshot(cls, snapshot: Path) -> IntoEthereumCaches:
        """The stores of a snapshot, with their folders made."""
        folder = snapshot / "cache" / "thorchain_into_eth"
        for name in ("tx", "btc", "tron"):
            (folder / name).mkdir(parents=True, exist_ok=True)
        return cls(*(GzipJsonFiles(folder / name, damaged_is_missing=True) for name in ("tx", "btc", "tron")))


def stored_tron_deposits(snapshot: Path) -> GzipJsonFiles:
    """The Tron deposits stored in a snapshot (IntoEthereumCaches.tron_deposits), to read as data; no folder is made.
    Nothing is downloaded here, so a damaged file stops the run."""
    return GzipJsonFiles(snapshot / "cache" / "thorchain_into_eth" / "tron")


@dataclass(frozen=True, slots=True)
class ToEthereumCaches:
    """The stores of the swaps from Bitcoin into Ethereum (--from-bitcoin), in <Bitcoin snapshot>/cache/
    thorchain_to_eth/. A damaged file counts as missing: its entry is downloaded again."""
    transfers_into: Cache       # <address>_to: the router transfers into an address that a swap memo names
    payout_calls: Cache         # tx/<hash>: sender, method and memo of a router payout

    @classmethod
    def in_snapshot(cls, snapshot: Path) -> ToEthereumCaches:
        """The stores of a Bitcoin snapshot, with their folders made."""
        folder = snapshot / "cache" / "thorchain_to_eth"
        (folder / "tx").mkdir(parents=True, exist_ok=True)
        return cls(GzipJsonFiles(folder, damaged_is_missing=True),
                   GzipJsonFiles(folder / "tx", damaged_is_missing=True))


def payout_call(blockscout: Blockscout, calls: Cache, tx_hash: str) -> dict:
    """Sender (the vault), method and memo of a router payout transaction (kept in `calls` by hash)."""
    call = calls.get(tx_hash)
    if call is None:
        try:
            transaction = blockscout.get(f"transactions/{tx_hash}") or {}
        except RuntimeError as error:
            print(f"    ! skipped transaction {tx_hash}: {error}", flush=True)
            return {"from": "", "method": "", "memo": ""}
        params = {parameter.get("name"): parameter.get("value")
                  for parameter in ((transaction.get("decoded_input") or {}).get("parameters") or [])}
        call = {"from": ((transaction.get("from") or {}).get("hash") or "").lower(),
                "method": transaction.get("method") or "", "memo": str(params.get("memo") or "")}
        calls.set(tx_hash, call)
    return call


def bitcoin_deposit(bitcoin: BitcoinApis, deposits: Cache, txid: str) -> dict | None:
    """The Bitcoin transaction with this hash, or None if the Bitcoin API does not know it (kept in `deposits` either
    way, a transaction only once it is confirmed)."""
    stored = deposits.get(txid)
    if stored is None:
        try:
            transaction = bitcoin.get(f"tx/{txid}")
        except RuntimeError as error:
            print(f"    ! skipped Bitcoin transaction {txid}: {error}", flush=True)
            return None
        stored = {"found": transaction is not None, "tx": transaction}
        if transaction is None or transaction["status"].get("confirmed"):
            deposits.set(txid, stored)
    return stored["tx"] if stored["found"] else None


def tron_deposit(trongrid: TronGrid, deposits: Cache, tx_hash: str) -> dict | None:
    """The Tron transaction with this hash, or None if Tron does not know it (kept in `deposits` either way)."""
    stored = deposits.get(tx_hash)
    if stored is None:
        try:
            transaction = trongrid.transaction(tx_hash)
        except RuntimeError as error:
            print(f"    ! skipped Tron transaction {tx_hash}: {error}", flush=True)
            return None
        stored = {"found": bool(transaction.get("raw_data")),
                  "tx": transaction if transaction.get("raw_data") else None}
        deposits.set(tx_hash, stored)
    return stored["tx"] if stored["found"] else None


def link_from_bitcoin(case: str, case_folder: Path, bitcoin_snapshot: str, blockscout: Blockscout,
                      caches: ToEthereumCaches) -> None:
    """Payouts on Ethereum of the swaps from Bitcoin in <bitcoin_snapshot>/bridge_memos.csv (OUT:<Bitcoin txid> in
    the router call)."""
    folder = case_folder / bitcoin_snapshot
    start, end = (iso(moment) for moment in window(case))
    routers = {router.lower() for router in config.THORCHAIN_ROUTERS}
    ethereum_snapshot = newest_snapshot(case_folder, "until")
    role_of = {row["address"]: row["role"] for row in read_csv(ethereum_snapshot / "addresses.csv")}
    memos = pd.read_csv(folder / "bridge_memos.csv")
    rows = []
    for memo in memos.itertuples():
        parts = str(memo.memo).split(":")
        asset = parts[1] if len(parts) > 1 else ""
        destination = (parts[2] if len(parts) > 2 else "").split("/")[0].lower()
        row = {"btc_txid": memo.txid, "btc_time": memo.timestamp, "stolen_btc": memo.stolen_btc, "memo": memo.memo,
               "eth_address": destination, "role_in_eth_snapshot": role_of.get(destination, ""), "eth_tx": "",
               "eth_amount": "", "usd": "", "eth_time": "", "delay_minutes": "", "status": "not_an_eth_swap"}
        if asset.lower() in ("e", "eth.eth") and destination.startswith("0x"):
            stored = caches.transfers_into.get(f"{destination}_to")
            if stored is None:
                received, meta, complete = blockscout.transfers(destination, "to", start, end, config.MAX_PAGES)
                stored = {"complete": complete, "rows": [transfer for transfer in received
                                                         if transfer["src"] in routers]}
                caches.transfers_into.set(f"{destination}_to", stored)
            row["status"] = "no_payout_found" if stored["complete"] else "eth_history_incomplete"
            for transfer in stored["rows"]:
                call = payout_call(blockscout, caches.payout_calls, transfer["tx_hash"])
                if call["memo"].upper() == f"OUT:{memo.txid}".upper():
                    deposited_s = datetime.fromisoformat(memo.timestamp.replace("Z", "+00:00")).timestamp()
                    paid_s = datetime.fromisoformat(transfer["timestamp"].replace("Z", "+00:00")).timestamp()
                    row.update(eth_tx=transfer["tx_hash"], eth_amount=transfer["amount"],
                               usd=round(transfer["amount"] * config.ETH_PRICE_USD, 2), eth_time=transfer["timestamp"],
                               delay_minutes=round((paid_s - deposited_s) / 60, 1), status="linked")
                    break
        rows.append(row)
    links = pd.DataFrame(rows)
    print(f"{bitcoin_snapshot}: {len(links)} swaps from Bitcoin; "
          + ", ".join(f"{status} {count}" for status, count in links.status.value_counts().items()))
    linked = links[links.status == "linked"]
    if len(linked):
        print(f"  linked: {linked.stolen_btc.sum():,.4f} BTC -> {pd.to_numeric(linked.eth_amount).sum():,.4f} ETH "
              f"(USD {pd.to_numeric(linked.usd).sum():,.0f}) to {linked.eth_address.nunique()} addresses; their role "
              f"in {ethereum_snapshot.name}: " + ", ".join(
                  f"{role or 'not in it'} {count}"
                  for role, count in linked.role_in_eth_snapshot.value_counts().items()))
    print(f"  API calls: Blockscout {blockscout.calls}")
    links.to_csv(folder / "thorchain_to_eth.csv", index=False)
    print(f"wrote thorchain_to_eth.csv in {folder}")


def router_payouts(path: Path, routers: set[str], limit: int | None) -> tuple[pd.DataFrame, str]:
    """The transfers out of a THORChain router in a table of transfers (`path`, the snapshot's --transfers), in time
    order, and the name of its receiver column (dst, or funder in a table of funders' inflows); --limit keeps the first
    ones."""
    payouts = pd.read_csv(path, dtype={"idx": str})
    receiver_column = "dst" if "dst" in payouts.columns else "funder"
    payouts = payouts[payouts.src.isin(routers)].sort_values(["timestamp", "tx_hash"])
    if limit:
        payouts = payouts.head(limit)
    return payouts, receiver_column


def bitcoin_snapshot_roles(case_folder: Path) -> dict[str, str]:
    """'<snapshot>: <role>' of each address in the Bitcoin snapshots of the case, from the first snapshot (by name)
    that holds it."""
    roles = {}
    for snapshot in sorted(case_folder.glob("bitcoin_until_*")):
        for row in read_csv(snapshot / "addresses.csv"):
            roles.setdefault(row["address"], f"{snapshot.name}: {row['role']}")
    return roles


def fbi_bitcoin_addresses(case_folder: Path) -> set[str]:
    """The Bitcoin addresses of seeds.csv that come from an FBI list."""
    return {seed["address"] for seed in read_csv(case_folder / "seeds.csv")
            if seed["chain"] == "bitcoin" and "fbi" in seed["source"]}


def bitcoin_deposit_columns(transaction: dict, paid: str, payout_s: float) -> dict:
    """The deposit columns of a payout whose deposit is the Bitcoin `transaction`: its senders (the input addresses),
    the BTC it paid to other addresses, its memo, and the delay to the payout (`payout_s`, Unix seconds). The status
    tells whether the memo names the address that was paid (`paid`)."""
    senders = sorted({(tx_input.get("prevout") or {}).get("scriptpubkey_address") or ""
                      for tx_input in transaction["vin"]} - {""})
    deposited = sum(output["value"] for output in transaction["vout"]
                    if output.get("scriptpubkey_address") and output["scriptpubkey_address"] not in senders)
    memo = memo_of(transaction)
    block_time = transaction["status"].get("block_time")
    return dict(status="from_bitcoin" if paid in memo.lower() else "from_bitcoin_other_address",
                deposit_chain="bitcoin", deposit_time=iso_of(block_time) if block_time else "",
                deposit_senders="|".join(senders), deposit_amount=round(deposited / SAT, 8), deposit_asset="BTC",
                deposit_memo=memo, delay_minutes=round((payout_s - block_time) / 60, 1) if block_time else "")


def tron_deposit_columns(transaction: dict, paid: str, payout_s: float) -> dict:
    """The deposit columns of a payout whose deposit is the Tron `transaction`: its sender, amount and asset, its
    memo, and the delay to the payout; the status as for a Bitcoin deposit."""
    sender, amount, asset, memo, when = tron_summary(transaction)
    signed = datetime.fromisoformat(when.replace("Z", "+00:00")).timestamp()
    return dict(status="from_tron" if paid in memo.lower() else "from_tron_other_address",
                deposit_chain="tron", deposit_time=when, deposit_senders=sender, deposit_amount=amount,
                deposit_asset=asset, deposit_memo=memo, delay_minutes=round((payout_s - signed) / 60, 1))


def payout_row(payout: Any, receiver_column: str, blockscout: Blockscout, bitcoin: BitcoinApis, trongrid: TronGrid,
               caches: IntoEthereumCaches) -> dict:
    """One row of thorchain_into_eth.csv for a router payout (a row of router_payouts): the memo of its router call,
    and the deposit that an OUT:<hash> memo names, looked up on Bitcoin first, then on Tron; REFUND:<hash> marks a
    refund."""
    call = payout_call(blockscout, caches.payout_calls, payout.tx_hash)
    row = {"eth_tx": payout.tx_hash, "timestamp": payout.timestamp, "recipient": getattr(payout, receiver_column),
           "amount": payout.amount, "usd": payout.usd, "vault": call["from"], "memo": call["memo"], "deposit_hash": "",
           "status": "no_memo"}
    out_memo, refund_memo = OUT_MEMO.match(call["memo"]), REFUND_MEMO.match(call["memo"])
    if refund_memo:
        row.update(deposit_hash=refund_memo.group(1).lower(), status="refund")
    elif out_memo:
        deposit_hash = out_memo.group(1).lower()
        bitcoin_tx = bitcoin_deposit(bitcoin, caches.bitcoin_deposits, deposit_hash)
        row["deposit_hash"] = deposit_hash
        paid = getattr(payout, receiver_column).lower()
        payout_s = datetime.fromisoformat(payout.timestamp.replace("Z", "+00:00")).timestamp()
        if bitcoin_tx is not None:
            row.update(bitcoin_deposit_columns(bitcoin_tx, paid, payout_s))
        elif (tron_tx := tron_deposit(trongrid, caches.tron_deposits, deposit_hash)) is not None:
            row.update(tron_deposit_columns(tron_tx, paid, payout_s))
        else:
            row["status"] = "deposit_not_found"
    return row


def print_deposits_on(links: pd.DataFrame, chain: str, bitcoin_roles: dict[str, str], fbi_bitcoin: set[str]) -> None:
    """The deposits on one chain that the payouts name: their amounts, senders, times and delays; on Bitcoin also
    how many senders are in a Bitcoin snapshot or on the FBI list."""
    deposits = links[links.deposit_chain == chain].drop_duplicates("deposit_hash")
    if not len(deposits):
        return
    senders = sorted({address for joined in deposits.deposit_senders for address in str(joined).split("|") if address})
    delays = pd.to_numeric(links.delay_minutes[links.deposit_chain == chain])
    amounts = ", ".join(f"{amount:,.2f} {asset}"
                        for asset, amount in deposits.groupby("deposit_asset").deposit_amount.sum().items())
    print(f"  {chain} deposits: {len(deposits)} ({amounts}), paid out USD "
          f"{links.usd[links.deposit_chain == chain].sum():,.0f}, from {len(senders)} sender addresses, "
          f"{deposits.deposit_time.min()[:16]} to {deposits.deposit_time.max()[:16]} UTC; delay to the payout min "
          f"{delays.min():.0f}, median {delays.median():.0f}, max {delays.max():.0f} minutes")
    top = Counter(address for joined in deposits.deposit_senders for address in str(joined).split("|")
                  if address).most_common(5)
    print("    senders with the most deposits: " + ", ".join(f"{address} ({count})" for address, count in top))
    if chain == "bitcoin":
        print(f"    senders in our Bitcoin snapshots: {sum(1 for address in senders if address in bitcoin_roles)}; "
              f"on the FBI list: {sum(1 for address in senders if address in fbi_bitcoin)}")


def run_record(args: argparse.Namespace, links: pd.DataFrame, blockscout: Blockscout, bitcoin: BitcoinApis,
               trongrid: TronGrid, started: float) -> dict:
    """thorchain_into_eth_info.json: the input, the settings and the API calls of the run, and the counts of the
    links."""
    return {"snapshot": args.snapshot, "transfers": args.transfers, "finished_at": now_iso(),
            "seconds": round(time.time() - started), "blockscout_calls": blockscout.calls,
            "bitcoin_api_calls": bitcoin.calls, "bitcoin_api_answers": bitcoin.answers_by_api,
            "trongrid_calls": trongrid.calls,
            "payouts": len(links), "usd": round(float(links.usd.sum()), 2),
            "by_status": {status: int(count) for status, count in links.status.value_counts().items()},
            "deposits_by_chain": {chain: int(count) for chain, count in
                                  links.drop_duplicates("deposit_hash").deposit_chain.value_counts().items()},
            "deposit_amounts": {f"{chain} {asset}": round(float(amount), 6) for (chain, asset), amount in
                                links.drop_duplicates("deposit_hash").groupby(["deposit_chain", "deposit_asset"])
                                .deposit_amount.sum().items()},
            "settings": {name: getattr(config, name) for name in ("THORCHAIN_ROUTERS", "BITCOIN_API",
                                                                  "BITCOIN_API_FALLBACK", "TRON_API",
                                                                  "ETH_PRICE_USD")}}


def run(args: argparse.Namespace, blockscout: Blockscout, bitcoin: BitcoinApis, trongrid: TronGrid,
        folders: Folders) -> None:
    """link_thorchain_into_eth.py with its parsed options: the payouts in the snapshot's --transfers linked to their
    deposits, or with --from-bitcoin the swaps of that Bitcoin snapshot linked to their payouts."""
    case_folder = folders.case(args.case)
    if args.from_bitcoin:
        link_from_bitcoin(args.case, case_folder, args.from_bitcoin, blockscout,
                          ToEthereumCaches.in_snapshot(case_folder / args.from_bitcoin))
        return

    snapshot = case_folder / args.snapshot
    caches = IntoEthereumCaches.in_snapshot(snapshot)
    payouts, receiver_column = router_payouts(snapshot / args.transfers,
                                              {router.lower() for router in config.THORCHAIN_ROUTERS}, args.limit)
    print(f"{args.snapshot}/{args.transfers}: {len(payouts)} payouts from THORChain routers to "
          f"{payouts[receiver_column].nunique()} addresses, USD {payouts.usd.sum():,.0f}"
          + ("  (TEST: writes nothing)" if args.limit else ""), flush=True)

    started, rows = time.time(), []
    bitcoin_roles, fbi_bitcoin = bitcoin_snapshot_roles(case_folder), fbi_bitcoin_addresses(case_folder)
    for i, payout in enumerate(payouts.itertuples(), 1):
        rows.append(payout_row(payout, receiver_column, blockscout, bitcoin, trongrid, caches))
        if i % 100 == 0 or i == len(payouts):
            print(f"  {i}/{len(payouts)} payouts, {blockscout.calls} Blockscout, {bitcoin.calls} Bitcoin API and "
                  f"{trongrid.calls} TronGrid calls, {time.time() - started:.0f} s", flush=True)

    links = pd.DataFrame(rows, columns=fields.THORCHAIN_INTO_ETH)
    print(f"\n{len(links)} payouts, USD {links.usd.sum():,.0f}:")
    for status, group in links.groupby("status"):
        print(f"  {status:28} {len(group):5d} payouts  USD {group.usd.sum():>14,.0f}  "
              f"to {group.recipient.nunique()} addresses")
    for chain in ("bitcoin", "tron"):
        print_deposits_on(links, chain, bitcoin_roles, fbi_bitcoin)
    print(f"  API calls: Blockscout {blockscout.calls}, Bitcoin API {bitcoin.calls} "
          f"({bitcoin.answers_by_api}), TronGrid {trongrid.calls}; {time.time() - started:.0f} s")
    if args.limit:
        print(links[["eth_tx", "usd", "status", "deposit_chain", "deposit_senders", "deposit_amount", "deposit_asset"]]
              .head(10).to_string(index=False, max_colwidth=46))
        print("TEST run: nothing written")
        return
    links.to_csv(snapshot / "thorchain_into_eth.csv", index=False)
    (snapshot / "thorchain_into_eth_info.json").write_text(
        json.dumps(run_record(args, links, blockscout, bitcoin, trongrid, started), indent=2))
    print(f"wrote thorchain_into_eth.csv, thorchain_into_eth_info.json in {snapshot}")
