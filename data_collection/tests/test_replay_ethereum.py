"""Replays of the Ethereum traces (steps 2 and 3, and the trace from the swap payout addresses) on the reference data.

Each test deletes the files of one snapshot folder, keeps its cache/, runs the commands that made the folder with
the network blocked, and compares every file with the reference.
"""
from __future__ import annotations

import shutil
from pathlib import Path

import workspace as ws


def test_bybit_trace_and_network(replay_copy: Path, reference_data: Path) -> None:
    folder = "until_2025-03-23T14_fbi_theft_cap20000"
    snapshot = replay_copy / "data" / "bybit" / folder
    ws.clear_snapshot(snapshot)

    ws.run(replay_copy, "step2_trace.py", "bybit", "--tag", "fbi_theft_cap20000", "--cap", "20000")
    printed = ws.run(replay_copy, "step3_build_network.py", "bybit", "--snapshot", folder)

    ws.assert_same_folder(snapshot, reference_data / "bybit" / folder)
    ws.assert_network_line(printed, snapshot)


def with_cap_per_hop(reference: dict) -> dict:
    """The reference run_info.json of this snapshot has no cap_per_hop; step2_trace.py writes it after
    theft_recipients, with the default cap."""
    out = {}
    for key, value in reference.items():
        out[key] = value
        if key == "theft_recipients":
            out["cap_per_hop"] = 500
    return out


def test_binance_trace_and_network_14_days(replay_copy: Path, reference_data: Path) -> None:
    folder = "until_2026-11-12T20_fbi_theft_hops5"
    data = replay_copy / "data"
    snapshot = data / "binance" / folder
    ws.clear_snapshot(snapshot)
    ws.use_freezes_of_14_day_window(data)

    ws.run(replay_copy, "step2_trace.py", "binance", "--days", "14", "--hops", "5", "--tag", "fbi_theft_hops5")
    printed = ws.run(replay_copy, "step3_build_network.py", "binance", "--snapshot", folder)

    ws.assert_same_folder(snapshot, reference_data / "binance" / folder,
                          json_changes={"run_info.json": with_cap_per_hop})
    ws.assert_network_line(printed, snapshot)


def test_trace_from_swap_payout_addresses_14_days(replay_copy: Path, reference_data: Path) -> None:
    """The reference snapshot was made with --cache-from until_2026-11-12T20_tron_swaps (its run_info.json says so).
    That folder is not in the reference data, so the test moves the snapshot's cache/ there, removes the snapshot
    folder and lets the script copy the cache back, as the run that made the snapshot did."""
    folder = "until_2026-11-12T20_tron_swaps_cap2000"
    data = replay_copy / "data"
    snapshot = data / "binance" / folder
    copied_from = data / "binance" / "until_2026-11-12T20_tron_swaps"
    copied_from.mkdir()
    shutil.move(snapshot / "cache", copied_from / "cache")
    ws.remove(snapshot)
    ws.use_freezes_of_14_day_window(data)

    ws.run(replay_copy, "trace_from_addresses.py", "binance", "--days", "14", "--tag", "tron_swaps_cap2000",
           "--memos", "tron_until_2026-11-12T20_hops7_cap2000/bridge_memos.csv",
           "--not-in", "until_2026-11-12T20_fbi_theft_hops5", "--cache-from", "until_2026-11-12T20_tron_swaps")
    printed = ws.run(replay_copy, "step3_build_network.py", "binance", "--snapshot", folder)

    ws.assert_same_folder(snapshot, reference_data / "binance" / folder)
    ws.assert_network_line(printed, snapshot)
