"""Scripts whose results are printed (and partly written): their output is compared with recorded output in
tests/expected/. Each test names the snapshot and the inputs its output was recorded on. Paths of the temporary copy
are replaced by <code> (workspace.normalized). Inputs that the reference data does not hold are hand-made, in
tests/inputs/:
  holdings_log.csv       three runs of watch_holdings.py (Ethereum and Bitcoin) for compare_holdings.py and the
                         frozen amounts of find_recoveries.py
  holdings_log_tron.csv  two runs of watch_holdings_tron.py
  recovery_cache.json    downloads of find_recoveries.py, by path inside the snapshot's cache/: 0xd45e...'s token
                         transfers (one from outside the trail, one out to 0x690c3e..., a mint, a return after a
                         take-back, one after the window, one before it, one without a receiver), the transactions
                         behind some candidates (taken back through the token contract and through a Safe, moved
                         through a named router, sent by a seed, a look-alike token, the holder's own contract,
                         another party twice), Blockscout's data of two unlisted tokens, and one traced wallet's own
                         transactions
"""
from __future__ import annotations

import gzip
import json
import shutil
from pathlib import Path

import workspace as ws

INPUTS = Path(__file__).resolve().with_name("inputs")
ETHEREUM_14_DAYS = "until_2026-11-12T20_fbi_theft_hops5"
TRON_14_DAYS = "tron_until_2026-11-12T20_hops7_cap2000"
SWAPS_14_DAYS = "until_2026-11-12T20_tron_swaps_cap2000"


def install_cache(cache: Path, entries: dict[str, object]) -> None:
    """Write cache entries as the scripts store them: gzip-compressed json or plain json, by file name."""
    for name, content in entries.items():
        path = cache / name
        path.parent.mkdir(parents=True, exist_ok=True)
        data = json.dumps(content).encode()
        path.write_bytes(gzip.compress(data) if name.endswith(".gz") else data)


def test_paid_out_ratio(replay_copy: Path) -> None:
    """Recorded output of check_paid_out_ratio.py on the reference snapshots tron_until_2026-11-12T20_hops7_cap2000,
    until_2026-11-12T20_fbi_theft_hops5, until_2026-11-12T20_tron_swaps_cap2000 and bitcoin_until_2026-11-12T20_fbi."""
    folders = [TRON_14_DAYS, ETHEREUM_14_DAYS, SWAPS_14_DAYS, "bitcoin_until_2026-11-12T20_fbi"]
    printed = ws.run(replay_copy, "check_paid_out_ratio.py", *folders)
    ws.assert_matches_expected(ws.normalized(printed, replay_copy), "check_paid_out_ratio.txt")


def test_compare_holdings(code_copy: Path) -> None:
    """Recorded output of compare_holdings.py on the hand-made tests/inputs/holdings_log.csv: the newest run against
    the one before, and against the first run (--old)."""
    case = code_copy / "data" / "binance"
    case.mkdir(parents=True)
    shutil.copyfile(INPUTS / "holdings_log.csv", case / "holdings_log.csv")

    newest = ws.run(code_copy, "compare_holdings.py", "binance")
    against_first = ws.run(code_copy, "compare_holdings.py", "binance", "--old", "2026-11-15T09")

    ws.assert_matches_expected(newest, "compare_holdings.txt")
    ws.assert_matches_expected(against_first, "compare_holdings_old.txt")


def test_find_recoveries(replay_copy: Path) -> None:
    """Recorded output of find_recoveries.py on the reference snapshot until_2026-11-12T20_fbi_theft_hops5 (with the
    freezes of its 14-day window), the hand-made holdings_log.csv and recovery_cache.json. With a budget of 0 calls,
    every transaction that is neither cached nor among the seeds' own transactions gets mover 'not looked up'.
    recoveries.csv is compared through its sha256."""
    data = replay_copy / "data"
    snapshot = data / "binance" / ETHEREUM_14_DAYS
    ws.use_freezes_of_14_day_window(data)
    shutil.copyfile(INPUTS / "holdings_log.csv", data / "binance" / "holdings_log.csv")
    install_cache(snapshot / "cache", json.loads((INPUTS / "recovery_cache.json").read_text()))

    printed = ws.run(replay_copy, "find_recoveries.py", "binance", "--snapshot", ETHEREUM_14_DAYS,
                     "--max-calls", "0", "--pages", "0")

    ws.assert_matches_expected(ws.normalized(printed, replay_copy), "find_recoveries.txt.gz")
    ws.assert_file_hash_matches_expected(snapshot / "recoveries.csv", "recoveries.csv.sha256")
    ws.assert_same_json(snapshot / "recoveries_info.json", ws.EXPECTED / "recoveries_info.json")


def test_trace_from_addresses_summary(replay_copy: Path) -> None:
    """Recorded output of trace_from_addresses.py --summary on the reference snapshot
    until_2026-11-12T20_tron_swaps_cap2000; the memos of the trail's THORChain deposits come from its cache."""
    printed = ws.run(replay_copy, "trace_from_addresses.py", "binance", "--days", "14", "--tag", "tron_swaps_cap2000",
                     "--memos", f"{TRON_14_DAYS}/bridge_memos.csv", "--not-in", ETHEREUM_14_DAYS, "--summary")
    ws.assert_matches_expected(ws.normalized(printed, replay_copy), "trace_from_addresses_summary.txt")


def test_watch_holdings_tron_without_calls(replay_copy: Path) -> None:
    """Recorded output of watch_holdings_tron.py on the reference snapshot tron_until_2026-11-12T20_hops7_cap2000:
    --list-only prints the watch list; --summary compares the newest run of the hand-made holdings_log_tron.csv with
    the one before."""
    case = replay_copy / "data" / "binance"
    listed = ws.run(replay_copy, "watch_holdings_tron.py", "binance", "--list-only")
    shutil.copyfile(INPUTS / "holdings_log_tron.csv", case / "holdings_log_tron.csv")
    summary = ws.run(replay_copy, "watch_holdings_tron.py", "binance", "--summary")

    ws.assert_matches_expected(ws.normalized(listed, replay_copy), "watch_holdings_tron_list.txt")
    ws.assert_matches_expected(ws.normalized(summary, replay_copy), "watch_holdings_tron_summary.txt")
