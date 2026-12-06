"""What the seeds and the biggest traced wallets on Ethereum and Bitcoin hold right now (watch_holdings.py): the watch
list of a case, one row per address appended to data/<case>/holdings_log.csv, and the summary of the run.

Reads seeds.csv, the newest until_* and bitcoin_until_* snapshots (transfers.csv, addresses.csv), the case's
moved_after_*.csv lists if there are any, tokens.csv and the earlier rows of the log; asks Blockscout and the Bitcoin
APIs for each balance. watch_holdings.py calls run(args, blockscout, bitcoin, folders).
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

import pandas as pd

from collect import config, fields
from collect.api.bitcoin import BitcoinApis
from collect.api.blockscout import Blockscout
from collect.api.transport import RequestError
from collect.csv_files import read_csv
from collect.domain import now_iso
from collect.folders import Folders
from collect.labels import load_tokens
from collect.snapshots import newest_snapshot

MIN_ETH_RECEIVER = 1_000     # a plain address that got this much ETH in a moved_after_*.csv list is watched


def eth_holdings(blockscout: Blockscout, address: str,
                 tokens: dict[str, tuple[str, float]]) -> tuple[float, float, str]:
    """(ETH balance, USD value of ETH and followed tokens, token summary)."""
    answer = blockscout.get(f"addresses/{address}") or {}
    eth = int(answer.get("coin_balance") or 0) / 1e18
    usd, parts = eth * config.ETH_PRICE_USD, []
    for balance in blockscout.get(f"addresses/{address}/token-balances") or []:
        token_info = balance.get("token") or {}
        token = (token_info.get("address_hash") or "").lower()
        if token in tokens:
            amount = int(balance.get("value") or 0) / 10 ** int(token_info.get("decimals") or 18)
            if amount > 0:
                usd += amount * tokens[token][1]
                parts.append(f"{tokens[token][0]} {amount:,.4g}")
    return eth, usd, "; ".join(parts)


def btc_holdings(bitcoin: BitcoinApis, address: str) -> tuple[float, float, int]:
    """(BTC balance, USD value, number of transactions) from the Bitcoin APIs (BitcoinApis.get)."""
    answer = bitcoin.get(f"address/{address}")
    if answer is None:
        raise RuntimeError(f"no Bitcoin API knows {address}")
    stats = answer["chain_stats"]
    btc = (stats["funded_txo_sum"] - stats["spent_txo_sum"]) / 1e8
    return btc, btc * config.BTC_PRICE_USD, stats["tx_count"]


def watched(case_folder: Path) -> list[tuple[str, str, str]]:
    """(chain, address, role) of every address of a case to check."""
    watch_list = [(seed["chain"], seed["address"], "seed") for seed in read_csv(case_folder / "seeds.csv")
                  if seed["role"] == "attacker" and seed["chain"] in ("ethereum", "bitcoin")]
    snapshot = newest_snapshot(case_folder, "until")
    if snapshot:
        transfers = pd.read_csv(snapshot / "transfers.csv", usecols=["dst", "usd", "hop"])
        addresses = pd.read_csv(snapshot / "addresses.csv", usecols=["address", "role"])
        received = transfers[transfers.hop >= 1].groupby("dst").usd.sum()
        for address in addresses.address[addresses.role == "traced"]:
            if received.get(address, 0) >= 1_000_000:
                watch_list.append(("ethereum", address, "traced"))
    bitcoin_snapshot = newest_snapshot(case_folder, "bitcoin_until")
    if bitcoin_snapshot:
        bitcoin_addresses = pd.read_csv(bitcoin_snapshot / "addresses.csv", usecols=["address", "role", "received_btc"])
        for address in bitcoin_addresses.address[
                (bitcoin_addresses.role == "traced")
                & (bitcoin_addresses.received_btc * config.BTC_PRICE_USD >= 1_000_000)]:
            watch_list.append(("bitcoin", address, "traced"))
    known = {address for _, address, _ in watch_list}
    for path in sorted(case_folder.glob("moved_after_*T??.csv")):
        moved = pd.read_csv(path)
        for address, eth in moved[~moved.to_is_contract].groupby("to").eth.sum().items():
            if eth >= MIN_ETH_RECEIVER and address not in known:
                known.add(address)
                watch_list.append(("ethereum", address, "receiver"))
    return watch_list


def holdings_row(blockscout: Blockscout, bitcoin: BitcoinApis, now: str, chain: str, address: str, role: str,
                 tokens: dict[str, tuple[str, float]]) -> dict:
    """The row of holdings_log.csv of one address: what it holds now, from Blockscout or the Bitcoin APIs."""
    if chain == "ethereum":
        native, usd, parts = eth_holdings(blockscout, address, tokens)
        return {"checked_at": now, "chain": chain, "address": address, "role": role, "native": round(native, 6),
                "native_unit": "ETH", "usd": round(usd), "tokens": parts, "n_tx": ""}
    native, usd, transaction_count = btc_holdings(bitcoin, address)
    bitcoin.pause(0.5)
    return {"checked_at": now, "chain": chain, "address": address, "role": role, "native": round(native, 8),
            "native_unit": "BTC", "usd": round(usd), "tokens": "", "n_tx": transaction_count}


def run(args: argparse.Namespace, blockscout: Blockscout, bitcoin: BitcoinApis, folders: Folders) -> None:
    """watch_holdings.py with its parsed options: reads the holdings of every watched address, appends them to the
    log and prints the summary."""
    tokens = load_tokens(folders.tokens)
    now = now_iso()
    log = folders.case(args.case) / "holdings_log.csv"
    previous = {}
    if log.exists():
        for logged in read_csv(log):
            previous[(logged["chain"], logged["address"])] = logged      # the last row per address wins

    rows = []
    addresses = watched(folders.case(args.case))
    print(f"checking {len(addresses)} addresses "
          f"({sum(1 for chain, _, _ in addresses if chain == 'bitcoin')} on Bitcoin)", flush=True)
    new_file = not log.exists()
    with open(log, "a", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields.HOLDINGS_LOG)
        if new_file:
            writer.writeheader()
        to_check = addresses
        for attempt in ("first pass", "second pass"):
            failed = []
            for chain, address, role in to_check:
                try:
                    row = holdings_row(blockscout, bitcoin, now, chain, address, role, tokens)
                except (RuntimeError, RequestError, ValueError) as error:
                    print(f"  {attempt}: no answer for {chain} {address}: {error}", flush=True)
                    failed.append((chain, address, role))
                    continue
                writer.writerow(row)
                file.flush()
                rows.append(row)
                if len(rows) % 100 == 0:
                    print(f"  {len(rows)} of {len(addresses)} read", flush=True)
            to_check = failed
            if not to_check:
                break

    if to_check:
        print(f"NOT CHECKED ({len(to_check)} of {len(addresses)}), no row in this run:")
        for chain, address, role in to_check:
            print(f"  {chain:8} {address}  {role}")
    total = sum(row["usd"] for row in rows)
    print(f"held now: USD {total:,.0f} at the fixed prices "
          f"({sum(row['native'] for row in rows if row['native_unit'] == 'ETH'):,.1f} ETH, "
          f"{sum(row['native'] for row in rows if row['native_unit'] == 'BTC'):,.1f} BTC)")
    for checked in sorted(rows, key=lambda row: -row["usd"])[:10]:
        print(f"  {checked['chain']:8} {checked['address']}  {checked['native']:>14,.4f} {checked['native_unit']}  "
              f"USD {checked['usd']:>14,.0f}  {checked['tokens'][:50]}")
    changed = [row for row in rows if (row["chain"], row["address"]) in previous
               and abs(float(previous[(row["chain"], row["address"])]["usd"]) - row["usd"]) > 1000]
    if previous:
        print(f"changed since the last check ({len(changed)}):")
        for checked in changed:
            before = float(previous[(checked["chain"], checked["address"])]["usd"])
            print(f"  {checked['chain']:8} {checked['address']}  USD {before:,.0f} -> {checked['usd']:,.0f}")
    print(f"appended {len(rows)} rows to {log}")
