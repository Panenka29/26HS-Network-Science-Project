"""What the attacker addresses and the biggest traced wallets on Tron hold right now (watch_holdings_tron.py): the
watch list of a case in three groups, one TronGrid call per address, the rows appended to
data/<case>/holdings_log_tron.csv, the USDT freeze check (freezes_tron.csv) and the printed report.

The report is made for the case binance: ACTIVE_AFTER is binance.LATE_FROM (4 Nov 2026 20:00 UTC), and a time counts
from that moment on, the moment itself included, as in every step; the default edge snapshot of the script is
binance.TRON_14_DAYS_7_HOPS. Another case is refused.

Reads seeds.csv, the main and the edge Tron snapshots (transfers.csv, addresses.csv, run_info.json) and the earlier
runs of the log; appends to holdings_log_tron.csv and freezes_tron.csv in the case folder. watch_holdings_tron.py
calls run(args, trongrid, folders).
"""
from __future__ import annotations

import argparse
import json
from collections.abc import Iterable
from pathlib import Path

import pandas as pd

from collect import config, fields
from collect.api.trongrid import TronGrid
from collect.binance import LATE_FROM, refuse_other_case
from collect.csv_files import append_csv, read_csv
from collect.domain import TRON_USDT, iso_of, ms_to_iso, now_iso, short, unix
from collect.folders import Folders
from collect.snapshots import newest_snapshot

MIN_USD_TRACED = 1_000_000        # group traced: what a traced wallet received through the trail
MIN_USD_EDGE_GROUP = 100_000      # group edge: what a traced, not followed wallet received through the trail
MAX_WATCHED = 800
ACTIVE_AFTER = iso_of(unix(LATE_FROM))     # in the format of the times in transfers.csv
DROP_USD = 1_000
BLOCK_SECONDS = 3
TIME_FIELDS = ("latest_opration_time", "latest_consume_time", "latest_consume_free_time")


def received_through_trail(snapshot: Path, min_hop: int = 1) -> tuple[pd.Series, pd.DataFrame]:
    """{address: USD received in transfers with hop >= min_hop} and the addresses table of a snapshot."""
    transfers = pd.read_csv(snapshot / "transfers.csv", usecols=["dst", "usd", "hop"], low_memory=False)
    addresses = pd.read_csv(snapshot / "addresses.csv", usecols=["address", "role", "expanded"], low_memory=False)
    return transfers[transfers.hop >= min_hop].groupby("dst").usd.sum(), addresses


def watched(case_folder: Path, snapshot: Path | None,
            edge_snapshot: Path | None) -> tuple[list[tuple[str, str]], dict[str, float]]:
    """(list of (address, group) in the order seed, traced, edge; {address: USD received in the snapshot that put it
    on the list: through the trail (hop >= 1) for traced and edge, in all hops including the theft (hop 0) for seeds})."""
    watch_list, seen, received = [], set(), {}

    def add(candidates: Iterable[str], group: str, received_by: pd.Series | None) -> int:
        """Puts the candidates that are not on the list yet into `group`, with the USD each received (received_by; 0
        without it). Returns how many it added."""
        added = 0
        for address in candidates:
            if address not in seen:
                seen.add(address)
                watch_list.append((address, group))
                received[address] = float(received_by.get(address, 0)) if received_by is not None else 0.0
                added += 1
        return added

    seeds = [seed["address"] for seed in read_csv(case_folder / "seeds.csv")
             if seed["role"] == "attacker" and seed["chain"] == "tron"]
    received_by = received_through_trail(snapshot, min_hop=0)[0] if snapshot else None
    added = add(seeds, "seed", received_by)
    print(f"seed:   {len(seeds)} Tron attacker addresses in seeds.csv; watched {added}; received in the main snapshot "
          f"(all hops) USD {sum(received[seed] for seed in seeds):,.0f}")
    if snapshot:
        received_by, addresses = received_through_trail(snapshot)
        traced = [address for address in addresses.address[addresses.role == "traced"]
                  if received_by.get(address, 0) >= MIN_USD_TRACED]
        added = add(traced, "traced", received_by)
        print(f"traced: {len(traced)} traced wallets in {snapshot.name} with at least USD {MIN_USD_TRACED:,} "
              f"through the trail; watched {added}; received through the trail USD "
              f"{sum(received_by.get(address, 0) for address in traced):,.0f}")
    if edge_snapshot and (edge_snapshot / "addresses.csv").exists():
        received_by, addresses = received_through_trail(edge_snapshot)
        not_followed = addresses.address[(addresses.role == "traced") & (addresses.expanded.astype(str) == "False")]
        edge = [address for address in not_followed if received_by.get(address, 0) >= MIN_USD_EDGE_GROUP]
        added = add(edge, "edge", received_by)
        print(f"edge:   {len(edge)} traced, not followed wallets in {edge_snapshot.name} with at least "
              f"USD {MIN_USD_EDGE_GROUP:,} through the trail; watched {added}; received through the trail "
              f"USD {sum(received_by.get(address, 0) for address in edge):,.0f}")
    else:
        print(f"edge:   no snapshot {edge_snapshot}; group left out")
    print(f"watch list: {len(watch_list)} addresses")
    return watch_list, received


def tron_holdings(trongrid: TronGrid, address: str) -> tuple[float, float, float, str, bool]:
    """(TRX, TRX staked, USDT, last activity as ISO time or "", account found) from one v1/accounts call."""
    items, _ = trongrid.pages(f"accounts/{address}", {})
    if not items:
        return 0.0, 0.0, 0.0, "", False
    account = items[0]
    trx = int(account.get("balance") or 0) / 1e6
    staked = sum(int(frozen.get("amount") or 0) for frozen in account.get("frozenV2") or [])
    staked += sum(int(unfreezing.get("unfreeze_amount") or 0) for unfreezing in account.get("unfrozenV2") or [])
    usdt = 0.0
    for token in account.get("trc20") or []:
        if TRON_USDT in token:
            usdt = int(token[TRON_USDT]) / 1e6
    times = [int(account.get(field) or 0) for field in TIME_FIELDS]
    times.append(int((account.get("account_resource") or {}).get("latest_consume_time_for_energy") or 0))
    return trx, staked / 1e6, usdt, ms_to_iso(max(times)), True


def usdt_blacklisted(trongrid: TronGrid, address: str) -> bool | None:
    """True or False from USDT's isBlackListed(address) on Tron, None if TronGrid gives no answer after six attempts."""
    try:
        answer = trongrid.usdt_blacklist_answer(address)
    except RuntimeError:
        return None
    result = (answer.get("constant_result") or [""])[0]
    return bool(int(result, 16)) if result else None


def check_freezes(trongrid: TronGrid, case_folder: Path, now: str, rows: list[dict]) -> None:
    """Asks isBlackListed for every row that holds at least 1 USDT, appends the answers to freezes_tron.csv, prints a sum."""
    holders = [row for row in rows if row["usdt"] >= 1]
    answers = []
    for row in holders:
        answers.append({"checked_at": now, "address": row["address"], "group": row["group"], "usdt": row["usdt"],
                        "blacklisted": usdt_blacklisted(trongrid, row["address"])})
    path = case_folder / "freezes_tron.csv"
    append_csv(path, answers, fields.TRON_FREEZES)
    frozen = [answer for answer in answers if answer["blacklisted"]]
    print(f"\nUSDT freezes: {len(holders)} addresses hold at least 1 USDT; blacklisted by Tether: {len(frozen)}, "
          f"USDT {sum(answer['usdt'] for answer in frozen):,.1f}; "
          f"no answer: {sum(1 for answer in answers if answer['blacklisted'] is None)}")
    for answer in frozen:
        print(f"  {answer['group']:7} {short(answer['address'])}  USDT {answer['usdt']:,.1f}  blacklisted")
    print(f"appended {len(answers)} rows to {path}")


def payments_out(snapshots: list[Path | None], addresses: set[str]) -> tuple[dict[str, str], dict[str, float]]:
    """({address: time of its latest transfer out}, {address: USD of its transfers out from ACTIVE_AFTER on}) over the
    transfers.csv of the given snapshots; a transfer in several snapshots (same tx_hash, idx, kind, src, dst) counts once."""
    parts = []
    for snapshot in snapshots:
        if snapshot and (snapshot / "transfers.csv").exists():
            transfers = pd.read_csv(snapshot / "transfers.csv",
                                    usecols=["tx_hash", "idx", "kind", "src", "dst", "timestamp", "usd"],
                                    low_memory=False)
            parts.append(transfers[transfers.src.isin(addresses)])
    if not parts:
        return {}, {}
    transfers = pd.concat(parts).drop_duplicates(["tx_hash", "idx", "kind", "src", "dst"])
    late = transfers[transfers.timestamp >= ACTIVE_AFTER].groupby("src").usd.sum()
    return transfers.groupby("src").timestamp.max().to_dict(), late.to_dict()


def read_log(path: Path) -> pd.DataFrame:
    """The log as a table, last_activity as text ("" where empty)."""
    log = pd.read_csv(path, dtype={"last_activity": str})
    return log.assign(last_activity=log.last_activity.fillna(""))


def report(run_rows: pd.DataFrame, previous: pd.DataFrame | None, received: dict[str, float],
           snapshots: list[Path | None], window_end: str) -> None:
    """Prints the summary of one run (a table with the columns of fields.TRON_HOLDINGS_LOG) against the previous
    run (a table or None)."""
    groups = [group for group in ("seed", "traced", "edge") if group in set(run_rows.group)]
    parts = [(group, run_rows[run_rows.group == group]) for group in groups] + [("all", run_rows)]
    print(f"\nheld at the fixed prices (TRX USD {config.TRX_PRICE_USD}, USDT USD 1), "
          f"run {run_rows.checked_at.iloc[0]}:")
    for group, part in parts:
        print(f"  {group:7} {len(part):4} addresses  TRX {part.trx.sum():>16,.1f}  "
              f"TRX staked {part.trx_staked.sum():>14,.1f}  "
              f"USDT {part.usdt.sum():>16,.1f}  USD {part.usd.sum():>16,.0f}")
    print("addresses by USD held (at least 1 m / 100,000 to 1 m / 1,000 to 100,000 / less than 1,000):")
    for group, part in parts:
        bins = pd.cut(part.usd, [-1, 999.5, 99_999.5, 999_999.5, float("inf")]).value_counts(sort=False).tolist()
        print(f"  {group:7} {bins[3]:4} / {bins[2]:4} / {bins[1]:4} / {bins[0]:4}")
    print("biggest holders:")
    for row in run_rows.sort_values("usd", ascending=False).head(10).itertuples():
        print(f"  {row.group:7} {short(row.address)}  TRX {row.trx + row.trx_staked:>14,.1f}  USDT {row.usdt:>16,.1f}  "
              f"USD {row.usd:>14,.0f}  last activity {row.last_activity or '-'}")

    paid, paid_late = payments_out(snapshots, set(run_rows.address))
    activity = run_rows.last_activity
    for cut, name, is_active in ((ACTIVE_AFTER, "ACTIVE_AFTER", activity >= ACTIVE_AFTER),
                                 (window_end, "the end of the main snapshot's window", activity > window_end)):
        if not cut:
            continue
        active = run_rows[is_active]
        print(f"\nactive after {cut} ({name}) by the account's own fields: {len(active)} of {len(run_rows)} "
              f"{active.group.value_counts().to_dict()}; "
              f"no activity field: {int((run_rows.last_activity == '').sum())}")
        for row in active.sort_values("last_activity").itertuples():
            print(f"  {row.group:7} {short(row.address)}  last activity {row.last_activity}  last payment out in the "
                  f"snapshots {paid.get(row.address, '-')}  paid out after ACTIVE_AFTER USD "
                  f"{paid_late.get(row.address, 0):>10,.0f}  received USD {received.get(row.address, 0):>11,.0f}  "
                  f"held USD {row.usd:>9,.0f}")

    last_of = dict(zip(run_rows.address, run_rows.last_activity))
    gap = {address: (pd.Timestamp(last_paid) - pd.Timestamp(last_of[address])).total_seconds() if last_of[address]
           else float("inf") for address, last_paid in paid.items()}
    later = [(address, last_paid) for address, last_paid in paid.items() if gap[address] > BLOCK_SECONDS]
    print(f"\ncheck: {len(paid)} watched addresses paid out in the snapshots; last payment out at most "
          f"{BLOCK_SECONDS} s after last_activity: {sum(1 for seconds in gap.values() if seconds <= BLOCK_SECONDS)} "
          f"(of them exactly {BLOCK_SECONDS} s after: "
          f"{sum(1 for seconds in gap.values() if seconds == BLOCK_SECONDS)}; "
          f"last_activity later than the last payment out: {sum(1 for seconds in gap.values() if seconds < 0)}); "
          f"more than {BLOCK_SECONDS} s after last_activity: {len(later)}")
    for address, last_paid in later[:10]:
        print(f"  {short(address)}  last payment out {last_paid}  last_activity {last_of[address] or '-'}")

    if previous is None or previous.empty:
        print("\nno earlier run in the log: this run is the baseline")
        return
    before = previous.set_index("address").usd
    both = run_rows[run_rows.address.isin(before.index)]
    diff = both.usd - both.address.map(before)
    drop = both[diff <= -DROP_USD]
    print(f"\nagainst the previous run {previous.checked_at.iloc[0]}: {len(both)} addresses in both; holding at least "
          f"USD {DROP_USD:,} less: {len(drop)}; at least USD {DROP_USD:,} more: {int((diff >= DROP_USD).sum())}")
    for row in drop.itertuples():
        print(f"  {row.group:7} {short(row.address)}  USD {before[row.address]:,.0f} -> {row.usd:,.0f}  "
              f"last activity {row.last_activity or '-'}")
    print(f"only in this run: {int((~run_rows.address.isin(before.index)).sum())}; only in the previous run: "
          f"{len(set(before.index) - set(run_rows.address))}")


def snapshot_end(snapshot: Path | None) -> str:
    """The end of a snapshot's window, from its run_info.json; '' without one."""
    if snapshot is not None and (snapshot / "run_info.json").exists():
        return json.loads((snapshot / "run_info.json").read_text()).get("end", "")
    return ""


def holdings_rows(trongrid: TronGrid, addresses: list[tuple[str, str]], now: str) -> list[dict]:
    """One row of holdings_log_tron.csv per (address, group), from one TronGrid call each, USD at the fixed prices;
    prints the progress and the accounts TronGrid does not know."""
    rows, missing = [], []
    for i, (address, group) in enumerate(addresses, 1):
        trx, staked, usdt, last, found = tron_holdings(trongrid, address)
        if not found:
            missing.append(address)
        rows.append({"checked_at": now, "chain": "tron", "address": address, "group": group, "trx": round(trx, 6),
                     "trx_staked": round(staked, 6), "usdt": round(usdt, 6),
                     "usd": round((trx + staked) * config.TRX_PRICE_USD + usdt), "last_activity": last})
        if i % 25 == 0:
            print(f"  {i} of {len(addresses)} checked", flush=True)
    print(f"TronGrid: {trongrid.calls} calls, {trongrid.retries} retries; accounts not found: {len(missing)} "
          f"{[short(address) for address in missing]}")
    return rows


def run(args: argparse.Namespace, trongrid: TronGrid, folders: Folders) -> None:
    """watch_holdings_tron.py with its parsed options: the list, the freeze check, the summary or a run that reads
    the balances."""
    refuse_other_case(args.case, "watch_holdings_tron.py")
    case_folder = folders.case(args.case)
    snapshot = case_folder / args.snapshot if args.snapshot else newest_snapshot(case_folder, "tron_until")
    edge_snapshot = case_folder / args.edge_snapshot if args.edge_snapshot else None
    window_end = snapshot_end(snapshot)
    addresses, received = watched(case_folder, snapshot, edge_snapshot)
    if args.list_only:
        return
    path = case_folder / "holdings_log_tron.csv"
    log = read_log(path) if path.exists() else None
    runs = sorted(log.checked_at.unique()) if log is not None else []

    if args.freezes_only:
        if not runs:
            raise SystemExit(f"no run in {path}")
        check_freezes(trongrid, case_folder, runs[-1], log[log.checked_at == runs[-1]].to_dict("records"))
        print(f"TronGrid: {trongrid.calls} calls, {trongrid.retries} retries")
        return
    if args.summary:
        if not runs:
            raise SystemExit(f"no run in {path}")
        previous = log[log.checked_at == runs[-2]] if len(runs) > 1 else None
        report(log[log.checked_at == runs[-1]].reset_index(drop=True), previous, received, [snapshot, edge_snapshot],
               window_end)
        return

    if len(addresses) > MAX_WATCHED:
        raise SystemExit(f"{len(addresses)} addresses is more than MAX_WATCHED = {MAX_WATCHED}: "
                         f"raise MIN_USD_TRACED or MIN_USD_EDGE_GROUP")
    if args.limit:
        addresses = addresses[:args.limit]
    print(f"checking {len(addresses)} addresses, one TronGrid call each, {trongrid.delay} s apart")
    now = now_iso()
    rows = holdings_rows(trongrid, addresses, now)
    report(pd.DataFrame(rows), log[log.checked_at == runs[-1]] if runs else None, received, [snapshot, edge_snapshot],
           window_end)
    if args.limit:
        print("test run (--limit): nothing written")
        return
    append_csv(path, rows, fields.TRON_HOLDINGS_LOG)
    print(f"appended {len(rows)} rows to {path}")
    check_freezes(trongrid, case_folder, now, rows)
