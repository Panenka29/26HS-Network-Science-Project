"""Swaps from Tron into Bitcoin linked to their payouts (link_tron_to_bitcoin.py): each swap memo of a Tron snapshot
(bridge_memos.csv) that names a Bitcoin address, matched to the Bitcoin transaction whose OP_RETURN is
OUT:<Tron transaction id>. The payout histories come through the THORChain Linker and its stores
(<snapshot>/cache/thorchain/).

Reads the Tron snapshot's run_info.json and bridge_memos.csv; writes tron_to_bitcoin_links.csv,
tron_to_bitcoin_payouts.csv, tron_to_bitcoin_payouts_late.csv and tron_to_bitcoin_info.json into it (nothing with
--limit). link_tron_to_bitcoin.py calls run(args, blockscout, bitcoin, folders).
"""
from __future__ import annotations

import argparse
import json
import time
from collections import defaultdict
from pathlib import Path

import pandas as pd

from collect import config, fields
from collect.api.bitcoin import BitcoinApis
from collect.api.blockscout import Blockscout
from collect.domain import BTC_ADDRESS, SAT, iso_of, now_iso, unix
from collect.folders import Folders
from collect.thorchain.linker import Linker, LinkerCaches, first_confirmed, payouts_in
from collect.thorchain.memos import parse_memo

SOURCE_LABEL = "THORChain vault (OUT: payout of a swap from Tron)"


def status_of(row: dict, payouts: list[dict], incomplete: set[str]) -> str:
    """The status of a swap in tron_to_bitcoin_links.csv: linked to payouts, or why it is not."""
    if payouts:
        return "linked"
    if row["target_kind"] != "layer1":
        return "stays_on_thorchain"
    if not BTC_ADDRESS.match(row["payout_address"]):
        return "not_a_bitcoin_address"
    if row["payout_address"] in incomplete:
        return "payout_history_incomplete"
    return "no_payout_found"


def swaps_into_bitcoin(memos: pd.DataFrame, late_s: int, limit: int | None) -> list[dict]:
    """One row of tron_to_bitcoin_links.csv per swap memo of bridge_memos.csv that asks for BTC, in time order: the
    transfer into the vault, its group (late from `late_s` on, else early) and the fields of its memo. --limit keeps
    the first ones."""
    rows = []
    for memo in memos.itertuples():
        parsed = parse_memo(memo.memo)
        if parsed["memo_type"] != "swap" or parsed["target_chain"] != "BTC":
            continue
        rows.append({"tron_tx": memo.tx_hash.lower(), "timestamp": memo.timestamp,
                     "group": "late" if unix(memo.timestamp) >= late_s else "early", "sender": memo.src,
                     "vault": memo.dst, "amount": float(memo.amount), "symbol": memo.symbol,
                     "usd": float(memo.usd or 0), "memo": memo.memo,
                     **{field: parsed[field]
                        for field in ("target_asset", "target_kind", "payout_address", "refund_address")}})
    rows.sort(key=lambda row: (row["timestamp"], row["tron_tx"]))
    if limit:
        rows = rows[:limit]
    return rows


def wanted_payouts(rows: list[dict]) -> dict[str, list[dict]]:
    """The swaps paid out on Bitcoin itself (layer 1) to a Bitcoin address, by that address."""
    wanted = defaultdict(list)
    for row in rows:
        if row["target_kind"] == "layer1" and BTC_ADDRESS.match(row["payout_address"]):
            wanted[row["payout_address"]].append(row)
    return wanted


def bitcoin_payouts(linker: Linker, wanted: dict[str, list[dict]]) -> tuple[dict[str, list[dict]], set[str]]:
    """The Bitcoin payouts of the swaps, by Tron transaction id, from the history of each payout address back to an
    hour before its first swap; and the payout addresses whose history is incomplete."""
    payouts, incomplete, started = defaultdict(list), set(), time.time()
    for i, (address, swaps) in enumerate(sorted(wanted.items()), 1):
        history = linker.payout_history(address, min(unix(swap["timestamp"]) for swap in swaps) - 3600)
        if not history["complete"]:
            incomplete.add(address)
        for tx_hash, payout in payouts_in(history, address, {swap["tron_tx"] for swap in swaps}):
            payouts[tx_hash].append(payout)
        if i % 10 == 0 or i == len(wanted):
            print(f"  payouts: {i}/{len(wanted)} payout addresses, {len(payouts)} swaps linked, "
                  f"{linker.bitcoin.calls} Bitcoin API calls, {time.time() - started:.0f} s", flush=True)
    return payouts, incomplete


def link_columns(row: dict, payouts: list[dict], incomplete: set[str], end_s: int) -> dict:
    """The columns of tron_to_bitcoin_links.csv that the Bitcoin payouts (in time order) of one swap fill; the time of
    the first payout and the delay are those of the first confirmed one; a payout confirmed at the window end (`end_s`)
    or later, or not confirmed, counts as after the window."""
    sat = sum(value for payout in payouts for _, value in payout["outs"])
    first = first_confirmed(payouts)
    return dict(status=status_of(row, payouts, incomplete), btc_txids="|".join(payout["txid"] for payout in payouts),
                n_payouts=len(payouts),
                vouts="|".join(f"{payout['txid'][:8]}:{vout}" for payout in payouts for vout, _ in payout["outs"]),
                btc=round(sat / SAT, 8) if payouts else "",
                btc_usd=round(sat / SAT * config.BTC_PRICE_USD, 2) if payouts else "",
                first_payout_at=iso_of(first) if first else "",
                delay_minutes=round((first - unix(row["timestamp"])) / 60, 1) if first else "",
                payout_after_window=any((payout["block_time"] or end_s) >= end_s for payout in payouts)
                if payouts else "")


def payout_rows(row: dict, payouts: list[dict], end_s: int) -> list[dict]:
    """One row of tron_to_bitcoin_payouts.csv per output that the Bitcoin payouts of a swap pay to its address."""
    return [{"tron_tx": row["tron_tx"], "group": row["group"], "sender": row["sender"],
             "address": payout["address"], "txid": payout["txid"], "vout": vout, "btc": value / SAT,
             "usd": round(value / SAT * config.BTC_PRICE_USD, 2),
             "block_time": iso_of(payout["block_time"]) if payout["block_time"] else "", "block": payout["block"],
             "after_window": (payout["block_time"] or end_s) >= end_s, "source_label": SOURCE_LABEL}
            for payout in payouts for vout, value in payout["outs"]]


def link(rows: list[dict], payouts: dict[str, list[dict]], incomplete: set[str],
         end_s: int) -> tuple[list[dict], list[dict]]:
    """The swap rows with their payouts filled in (tron_to_bitcoin_links.csv), and the rows of
    tron_to_bitcoin_payouts.csv."""
    links, out_rows = [], []
    for row in rows:
        of_swap = sorted(payouts.get(row["tron_tx"], []),
                         key=lambda payout: (payout["block_time"] or 0, payout["txid"]))
        links.append({**row, **link_columns(row, of_swap, incomplete, end_s)})
        out_rows += payout_rows(row, of_swap, end_s)
    return links, out_rows


def print_summary(links: pd.DataFrame, payouts: pd.DataFrame, incomplete: set[str], info: dict,
                  linker: Linker) -> None:
    """The swaps by status and by group with their payouts and delays, the payouts after the window end, and the API
    calls."""
    print(f"\n{len(links)} swaps into Bitcoin, {links.amount.sum():,.0f} TRX, USD {links.usd.sum():,.0f}:")
    for status, swaps in links.groupby("status"):
        print(f"  {status:26} {len(swaps):5d} swaps  {swaps.amount.sum():>14,.0f} TRX  USD {swaps.usd.sum():>13,.0f}")
    for group, swaps in links.groupby("group"):
        linked = swaps[swaps.status == "linked"]
        paid = payouts[payouts.group == group]
        delays = pd.to_numeric(linked.delay_minutes)
        print(f"  {group}: {len(swaps)} swaps ({swaps.timestamp.min()[:16]} to {swaps.timestamp.max()[:16]} UTC), "
              f"{swaps.amount.sum():,.0f} TRX (USD {swaps.usd.sum():,.0f}), from {swaps.sender.nunique()} Tron senders "
              f"to {swaps.payout_address.nunique()} Bitcoin addresses; linked {len(linked)}: {paid.txid.nunique()} "
              f"payout transactions, {paid.btc.sum():,.8f} BTC (USD {paid.usd.sum():,.0f}) in {len(paid)} outputs to "
              f"{paid.address.nunique()} addresses" +
              (f"; delay minutes min {delays.min():.1f}, median {delays.median():.1f}, max {delays.max():.1f}"
               if len(linked) else ""))
    print(f"  more than one payout transaction: {int((links.n_payouts > 1).sum())} swaps; payout outputs after the "
          f"window end ({info['end'][:16]}): {int(payouts.after_window.sum())}; payout addresses with an incomplete "
          f"history: {len(incomplete)}")
    print(f"  Bitcoin API calls {linker.bitcoin.calls} ({linker.bitcoin.answers_by_api}), retries "
          f"{linker.bitcoin.retries}; {time.time() - linker.started:.0f} s")


def by_group(links: pd.DataFrame, payouts: pd.DataFrame) -> dict[str, dict]:
    """The counts of each group of swaps (early, late) for the run record: the swaps, their senders and payout
    addresses, and their linked payouts."""
    return {group: {"swaps": len(swaps), "trx": round(float(swaps.amount.sum()), 6),
                    "usd": round(float(swaps.usd.sum()), 2),
                    "tron_senders": int(swaps.sender.nunique()),
                    "payout_addresses": int(swaps.payout_address.nunique()),
                    "linked": int((swaps.status == "linked").sum()),
                    "payout_transactions": int(payouts.txid[payouts.group == group].nunique()),
                    "payout_outputs": int((payouts.group == group).sum()),
                    "payout_btc": round(float(payouts.btc[payouts.group == group].sum()), 8)}
            for group, swaps in links.groupby("group")}


def run_record(args: argparse.Namespace, snapshot: Path, info: dict, linker: Linker, memos: pd.DataFrame,
               links: pd.DataFrame, payouts: pd.DataFrame, incomplete: set[str]) -> dict:
    """tron_to_bitcoin_info.json: the window, the settings and the API calls of the run, and the counts of the links."""
    return {"snapshot": snapshot.name, "window_start": info["start"], "window_end": info["end"],
            "late_after": args.late_after, "finished_at": now_iso(),
            "seconds": round(time.time() - linker.started), "bitcoin_api_calls": linker.bitcoin.calls,
            "bitcoin_api_retries": linker.bitcoin.retries, "bitcoin_api_answers": linker.bitcoin.answers_by_api,
            "trongrid_calls": 0, "swap_memos": len(memos), "swaps_into_bitcoin": len(links),
            "trx": round(float(links.amount.sum()), 6), "usd": round(float(links.usd.sum()), 2),
            "by_status": {status: int(count) for status, count in links.status.value_counts().items()},
            "by_group": by_group(links, payouts),
            "payout_outputs_after_window": int(payouts.after_window.sum()),
            "payout_histories_incomplete": sorted(incomplete), "refunds_checked": False,
            "settings": {name: getattr(config, name) for name in ("MAX_PAGES", "BITCOIN_API", "BITCOIN_API_FALLBACK",
                                                                  "BTC_PRICE_USD", "TRX_PRICE_USD")}}


def run(args: argparse.Namespace, blockscout: Blockscout, bitcoin: BitcoinApis, folders: Folders) -> None:
    """link_tron_to_bitcoin.py with its parsed options."""
    snapshot = folders.case(args.case) / args.snapshot
    info = json.loads((snapshot / "run_info.json").read_text())
    end_s, late_s = unix(info["end"]), unix(args.late_after)
    memos = pd.read_csv(snapshot / "bridge_memos.csv", dtype=str).fillna("")
    rows = swaps_into_bitcoin(memos, late_s, args.limit)
    print(f"{snapshot.name}: {len(memos)} swap memos, {len(rows)} into Bitcoin "
          f"(USD {sum(row['usd'] for row in rows):,.0f}) from {len({row['sender'] for row in rows})} Tron senders to "
          f"{len({row['payout_address'] for row in rows})} payout addresses"
          + ("  (TEST: writes nothing)" if args.limit else ""), flush=True)

    linker = Linker(info["start"], info["end"], blockscout, bitcoin, LinkerCaches.in_snapshot(snapshot))
    found, incomplete = bitcoin_payouts(linker, wanted_payouts(rows))
    link_list, payout_list = link(rows, found, incomplete, end_s)
    links = pd.DataFrame(link_list, columns=fields.TRON_TO_BITCOIN_LINKS)
    payouts = pd.DataFrame(payout_list, columns=fields.TRON_TO_BITCOIN_PAYOUTS)
    print_summary(links, payouts, incomplete, info, linker)
    if args.limit:
        print(links[["tron_tx", "group", "amount", "payout_address", "status", "btc", "delay_minutes"]]
              .to_string(index=False, max_colwidth=44))
        print("TEST run: nothing written")
        return
    links.to_csv(snapshot / "tron_to_bitcoin_links.csv", index=False)
    payouts.to_csv(snapshot / "tron_to_bitcoin_payouts.csv", index=False)
    payouts[payouts.group == "late"].to_csv(snapshot / "tron_to_bitcoin_payouts_late.csv", index=False)
    (snapshot / "tron_to_bitcoin_info.json").write_text(
        json.dumps(run_record(args, snapshot, info, linker, memos, links, payouts, incomplete), indent=2))
    print(f"wrote tron_to_bitcoin_links.csv, tron_to_bitcoin_payouts.csv, tron_to_bitcoin_payouts_late.csv, "
          f"tron_to_bitcoin_info.json in {snapshot}")
    print(f"next: python step2_trace_bitcoin.py {args.case} --days 14 --start-from "
          f"{snapshot.name}/tron_to_bitcoin_payouts.csv --tag tron_swaps")
