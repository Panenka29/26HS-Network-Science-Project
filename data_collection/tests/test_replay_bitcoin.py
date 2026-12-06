"""Replays of the Bitcoin traces (from the seeds, and from the payouts of the swaps out of Tron) on the reference data,
with the network blocked."""
from __future__ import annotations

from pathlib import Path

import workspace as ws
from collect import config


def with_the_cap_of_config(reference: dict) -> dict:
    """The reference run_info.json records BTC_MAX_TXS = 5,000, the cap it was made with. Its run followed far fewer
    spending transactions and was complete, so the cap was never reached and every other file is the same under the
    cap of collect/config.py; only the recorded setting differs."""
    assert reference["settings"]["BTC_MAX_TXS"] == 5_000
    assert not reference["incomplete"] and reference["followed_transactions"] < 5_000
    return {**reference, "settings": {**reference["settings"], "BTC_MAX_TXS": config.BTC_MAX_TXS}}


def test_bitcoin_trace_from_seeds_14_days(replay_copy: Path, reference_data: Path) -> None:
    folder = "bitcoin_until_2026-11-12T20_fbi"
    data = replay_copy / "data"
    snapshot = data / "binance" / folder
    ws.clear_snapshot(snapshot)
    ws.use_freezes_of_14_day_window(data)

    ws.run(replay_copy, "step2_trace_bitcoin.py", "binance", "--days", "14", "--tag", "fbi")
    printed = ws.run(replay_copy, "step3_build_network.py", "binance", "--snapshot", folder)

    ws.assert_same_folder(snapshot, reference_data / "binance" / folder,
                          json_changes={"run_info.json": with_the_cap_of_config})
    ws.assert_network_line(printed, snapshot)


def test_bitcoin_trace_from_tron_swap_payouts_14_days(replay_copy: Path, reference_data: Path) -> None:
    """Starts from tron_to_bitcoin_payouts.csv of the Tron snapshot and reads the payout transactions that
    link_tron_to_bitcoin.py cached there (cache/thorchain/btc_tx/)."""
    folder = "bitcoin_until_2026-11-12T20_tron_swaps_cap2000"
    data = replay_copy / "data"
    snapshot = data / "binance" / folder
    ws.clear_snapshot(snapshot)
    ws.use_freezes_of_14_day_window(data)

    ws.run(replay_copy, "step2_trace_bitcoin.py", "binance", "--days", "14", "--start-from",
           "tron_until_2026-11-12T20_hops7_cap2000/tron_to_bitcoin_payouts.csv", "--tag", "tron_swaps_cap2000")
    printed = ws.run(replay_copy, "step3_build_network.py", "binance", "--snapshot", folder)

    ws.assert_same_folder(snapshot, reference_data / "binance" / folder,
                          json_changes={"run_info.json": with_the_cap_of_config})
    ws.assert_network_line(printed, snapshot)
