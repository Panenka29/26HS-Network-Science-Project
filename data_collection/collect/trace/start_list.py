"""Step 2 from given Ethereum addresses (trace_from_addresses.py): the start list from THORChain swap memos, the trace
from it (step 2's Tracer, started at the start list: Tracer.start_list_at_hop_0), and the links of the hop-0
transfers to their deposits. The summary of a finished run (--summary) is in collect/reports/start_list.py.

Reads the swap memos (--memos), the addresses.csv of the --not-in snapshot, seeds.csv and what step 2's tracer reads;
copies the cache of --cache-from into a folder that has none; writes start_list.csv, thorchain_out_links.csv and the
files of step 2 into until_<end>_<tag>/. trace_from_addresses.py calls run(args, blockscout, folders).
"""
from __future__ import annotations

import argparse
import json
import time
from collections import Counter
from collections.abc import Iterable
from datetime import datetime, timezone
from pathlib import Path

from collect import config, fields
from collect.api.blockscout import Blockscout
from collect.binance import refuse_other_case
from collect.cache import Cache, GzipJsonFiles, copy_folder
from collect.csv_files import read_csv, write_csv
from collect.domain import now_iso
from collect.folders import Folders
from collect.reports.start_list import SummaryCaches, summary
from collect.rules import ExpansionPolicy
from collect.snapshots import seed_files_used, window_until_now
from collect.thorchain.into_ethereum import payout_call
from collect.thorchain.memos import OUT_MEMO, REFUND_MEMO, ethereum_memos
from collect.trace.ethereum import SETTINGS, Tracer, open_snapshot

SCRIPT = "trace_from_addresses.py"


def start_list(case_folder: Path, memos_file: str, not_in: str) -> dict[str, dict]:
    """{address: summary of its memos} for the Ethereum destinations in <case_folder>/<memos_file> that are neither in
    <not_in>/addresses.csv nor in seeds.csv. Prints how the memos split up."""
    by_address, other = ethereum_memos(read_csv(case_folder / memos_file))
    known = {row["address"].lower() for row in read_csv(case_folder / not_in / "addresses.csv")}
    seeds = {row["address"].lower() for row in read_csv(case_folder / "seeds.csv")}

    def usd(addresses: Iterable[str]) -> float:
        """The USD of the memos that name these addresses."""
        return sum(float(memo["usd"]) for address in addresses for memo in by_address[address])

    def memo_count(addresses: Iterable[str]) -> int:
        """The number of memos that name these addresses."""
        return sum(len(by_address[address]) for address in addresses)

    in_known = sorted(address for address in by_address if address in known)
    in_seeds = sorted(address for address in by_address if address in seeds and address not in known)
    in_neither = sorted(address for address in by_address if address not in known and address not in seeds)
    print(f"{memos_file}: {memo_count(by_address)} memos to {len(by_address)} Ethereum addresses, "
          f"USD {usd(by_address):,.0f} "
          f"({other} more memos name a 0x address under another asset code; not Ethereum, left out)")
    print(f"  in {not_in}/addresses.csv: {len(in_known)} addresses, {memo_count(in_known)} memos, "
          f"USD {usd(in_known):,.0f}")
    print(f"  only in seeds.csv: {len(in_seeds)} addresses, {memo_count(in_seeds)} memos, USD {usd(in_seeds):,.0f}")
    print(f"  START LIST, in neither: {len(in_neither)} addresses, {memo_count(in_neither)} memos, "
          f"USD {usd(in_neither):,.0f}")
    starts = {}
    for address in in_neither:
        memos = by_address[address]
        starts[address] = {"address": address, "memos": len(memos),
                           "memo_usd": round(sum(float(memo["usd"]) for memo in memos), 2),
                           "first_memo": min(memo["timestamp"] for memo in memos),
                           "last_memo": max(memo["timestamp"] for memo in memos)}
    if starts:
        print(f"  their memos: {min(start['first_memo'] for start in starts.values())[:16]} to "
              f"{max(start['last_memo'] for start in starts.values())[:16]} UTC")
    return starts


def link_payouts(edges: list[dict], starts: dict[str, dict], memo_rows: list[dict], blockscout: Blockscout,
                 calls: Cache) -> list[dict]:
    """One row per hop-0 transfer among `edges`: the memo of its transaction (OUT:<deposit hash> for a router payout,
    kept in `calls` by hash) and the deposit in memo_rows with that hash. Adds linked_usd to the start list."""
    deposits = {memo["tx_hash"].lower(): memo for memo in memo_rows}
    links = []
    for edge in sorted((edge for edge in edges if edge["hop"] == 0),
                       key=lambda edge: (edge["timestamp"], edge["tx_hash"])):
        call = payout_call(blockscout, calls, edge["tx_hash"])
        row = {field: edge[field] for field in ("tx_hash", "timestamp", "src", "dst", "amount", "symbol", "usd")}
        row.update(vault=call["from"], memo=call["memo"], status="no_memo")
        out_memo, refund_memo = OUT_MEMO.match(call["memo"]), REFUND_MEMO.match(call["memo"])
        if refund_memo:
            row["status"] = "refund"
        elif out_memo:
            deposit = deposits.get(out_memo.group(1).lower())
            if deposit is None:
                row["status"] = "deposit_not_in_memos"
            else:
                same = deposit["destination"].split("/")[0].strip().lower() == edge["dst"]
                row.update(status="tron_memo" if same else "tron_memo_other_address", tron_tx=deposit["tx_hash"],
                           tron_time=deposit["timestamp"], tron_src=deposit["src"], tron_amount=deposit["amount"],
                           tron_usd=deposit["usd"], tron_memo=deposit["memo"])
                if same:
                    start = starts[edge["dst"]]
                    start["linked_usd"] = round(start.get("linked_usd", 0) + edge["usd"], 2)
        links.append(row)
    print(f"  hop-0 transfers linked by their memo: " + ", ".join(f"{status} {count}" for status, count in
                                                                  Counter(row["status"] for row in links).items())
          + f"; {blockscout.calls} API calls", flush=True)
    return links


def payout_calls_in(snapshot: Path) -> GzipJsonFiles:
    """The store of the router calls of the hop-0 transfers, <snapshot>/cache/thorchain_out/tx/, with its folder made.
    A damaged file counts as missing: the call is downloaded again (payout_call)."""
    folder = snapshot / "cache" / "thorchain_out" / "tx"
    folder.mkdir(parents=True, exist_ok=True)
    return GzipJsonFiles(folder, damaged_is_missing=True)


def snapshot_folder(case_folder: Path, end: datetime, tag: str) -> Path:
    """The snapshot folder until_<end>_<tag>; refuses one made by another script."""
    snapshot = case_folder / f"until_{end:%Y-%m-%dT%H}_{tag}"
    run_info = snapshot / "run_info.json"
    if run_info.exists() and json.loads(run_info.read_text()).get("script") != SCRIPT:
        raise SystemExit(f"{snapshot} was made by another script; choose another --tag")
    if snapshot.exists() and any(snapshot.iterdir()) and not (snapshot / "start_list.csv").exists():
        raise SystemExit(f"{snapshot} exists and was not made by {SCRIPT}; choose another --tag")
    return snapshot


def print_start_list(starts: dict[str, dict]) -> None:
    """The start list of --list-only, the largest memo amount first."""
    for address, start in sorted(starts.items(), key=lambda item: -item[1]["memo_usd"]):
        print(f"    {address}  {start['memos']:3d} memos  USD {start['memo_usd']:>12,.0f}  "
              f"{start['first_memo'][:16]} to {start['last_memo'][:16]}")


def copied_cache(case_folder: Path, cache_from: str | None, snapshot: Path) -> str:
    """With --cache-from, the download cache of that snapshot is copied into this snapshot if it has none yet.
    Returns the name of the snapshot copied from, '' if nothing was copied."""
    if cache_from and not (snapshot / "cache").exists():
        copy_folder(case_folder / cache_from / "cache", snapshot / "cache")
        print(f"copied the download cache of {cache_from}")
        return cache_from
    return ""


def run_record(args: argparse.Namespace, folders: Folders, tracer: Tracer, starts: dict[str, dict],
               followed: list[str], links: list[dict], preview: bool, copied: str) -> dict:
    """run_info.json of a trace from a start list: how it was made (options, start list, seeds, settings, API calls)
    and what it found."""
    roles = Counter(node["role"] for node in tracer.nodes.values())
    return {"script": SCRIPT, "case": args.case, "start": tracer.start, "end": tracer.end, "preview": preview,
            "hops": args.hops, "tag": args.tag,
            "start_list_source": {"memos": args.memos, "not_in_snapshot": f"{args.not_in}/addresses.csv",
                                  "not_in_seeds": "seeds.csv",
                                  "rule": "asset code e or ETH.<asset>, destination a 0x address (part before '/', lower "
                                          "case), in neither file"},
            "start_list": sorted(starts),
            "start_list_by_status": dict(Counter(start["status"] for start in starts.values())),
            "followed_from_hop_0": followed,
            "cache_copied_from": copied,
            "seed_files": seed_files_used(folders.code, args.case),
            "ethereum_seeds_by_role": dict(Counter(tracer.roles.values())),
            "finished_at": now_iso(), "seconds": round(time.time() - tracer.started),
            "api_calls": tracer.blockscout.calls, "api_retries": tracer.blockscout.retries,
            "transfers": len(tracer.edges), "addresses": len(tracer.nodes), "addresses_by_role": dict(roles),
            "incomplete_addresses": sum(1 for node in tracer.nodes.values() if node["complete"] is False),
            "hop0_links_by_status": dict(Counter(row["status"] for row in links)),
            "thorchain_vaults": tracer.vault_counts(),
            "settings": {name: getattr(config, name) for name in SETTINGS}}


def run(args: argparse.Namespace, blockscout: Blockscout, folders: Folders) -> None:
    """trace_from_addresses.py with its parsed options: the trace, or with --list-only the start list, or with
    --summary the numbers of the finished run (the case binance only)."""
    if args.summary:
        refuse_other_case(args.case, f"{SCRIPT} --summary")
    start, end, preview = window_until_now(args.case, args.days, datetime.now(timezone.utc))
    case_folder = folders.case(args.case)
    snapshot = snapshot_folder(case_folder, end, args.tag)
    if args.summary:
        summary(folders, case_folder, snapshot, args.memos, args.not_in, Path(args.elliptic),
                case_folder / args.funders_back, blockscout, SummaryCaches.in_snapshot(snapshot))
        return
    starts = start_list(case_folder, args.memos, args.not_in)
    if args.list_only:
        print_start_list(starts)
        return
    print(f"{config.CASES[args.case]['title']}: {start:%Y-%m-%d %H:%M} to {end:%Y-%m-%d %H:%M} UTC, {args.hops} hops "
          f"from {len(starts)} start addresses -> {snapshot}")
    if preview:
        print("PREVIEW: the window has not ended yet, so this snapshot will be incomplete and change on later runs")
    copied = copied_cache(case_folder, args.cache_from, snapshot)
    write_csv(snapshot / "start_list.csv", starts.values(), fields.START_LIST)

    inputs, caches = open_snapshot(folders, args.case, snapshot)
    tracer = Tracer(start, end, snapshot, blockscout, caches, inputs)
    policy = ExpansionPolicy.of_settings(args.hops)
    followed = tracer.start_list_at_hop_0(starts, policy.min_usd)
    tracer.run(followed, policy)
    memo_rows = read_csv(case_folder / args.memos)
    links = link_payouts(tracer.edges, starts, memo_rows, blockscout, payout_calls_in(snapshot))
    tracer.save()
    write_csv(snapshot / "start_list.csv", sorted(starts.values(), key=lambda start: -start["memo_usd"]),
              fields.START_LIST)
    write_csv(snapshot / "thorchain_out_links.csv", links, fields.THORCHAIN_OUT_LINKS)
    info = run_record(args, folders, tracer, starts, followed, links, preview, copied)
    (snapshot / "run_info.json").write_text(json.dumps(info, indent=2))
    print(json.dumps({key: info[key] for key in ("transfers", "addresses", "addresses_by_role",
                                                 "incomplete_addresses", "start_list_by_status", "api_calls",
                                                 "seconds")}, indent=1))
    print(f"next: python step3_build_network.py {args.case} --snapshot {snapshot.name}")
    print(f"      python {SCRIPT} {args.case} --days {args.days or config.CASES[args.case]['days']:g} --tag {args.tag} "
          f"--summary")
