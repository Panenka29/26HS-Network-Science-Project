"""Replays of the THORChain linkers and of the Tron trace back on their own reference data, with the network blocked.

That data (data_linkers/ next to the reference data) is a data folder laid out like data/ and replaces it in the copy.
Its snapshot folders hold the inputs of these scripts next to their outputs, so nothing is deleted first: each script
runs on the copy and must write its csv files again, byte for byte.

The *_info.json files of the reference differ from what a run writes in more than the run-record fields
(thorchain_into_eth_info.json lists the one THORChain router of its time under settings), so only their keys are
compared: the same keys in the same order, the counters of API calls included.
"""
from __future__ import annotations

import json
from pathlib import Path

import workspace as ws


def modified_times(folder: Path, names: list[str]) -> dict[str, int]:
    return {name: (folder / name).stat().st_mtime_ns for name in names}


def assert_written_again(produced: Path, reference: Path, names: list[str], before: dict[str, int]) -> None:
    """Each named file was written by the run (it is newer than the copy); a csv file is the same as in the
    reference, a json file has the same keys in the same order."""
    for name in names:
        assert (produced / name).stat().st_mtime_ns > before[name], f"{name} was not written by the run"
        if name.endswith(".json"):
            keys = list(json.loads((produced / name).read_text()))
            assert keys == list(json.loads((reference / name).read_text())), f"{name}: other keys than the reference"
        else:
            ws.assert_same_bytes(produced / name, reference / name)


def test_links_of_swaps_from_ethereum_into_bitcoin(linker_replay_copy: Path, linker_reference_data: Path) -> None:
    folder = "until_2025-03-23T14"
    snapshot = linker_replay_copy / "data" / "bybit" / folder
    written = ["thorchain_links.csv", "thorchain_payouts.csv", "thorchain_vaults.csv", "thorchain_info.json"]
    before = modified_times(snapshot, written)

    printed = ws.run(linker_replay_copy, "link_thorchain.py", "bybit", "--snapshot", folder)

    assert_written_again(snapshot, linker_reference_data / "bybit" / folder, written, before)
    assert "API calls: Blockscout 0, Bitcoin API 0;" in printed


def test_payouts_into_ethereum_linked_to_their_deposits(linker_replay_copy: Path, linker_reference_data: Path) -> None:
    folder = "until_2026-11-04T20_fbi"
    snapshot = linker_replay_copy / "data" / "binance" / folder
    written = ["thorchain_into_eth.csv", "thorchain_into_eth_info.json"]
    before = modified_times(snapshot, written)

    printed = ws.run(linker_replay_copy, "link_thorchain_into_eth.py", "binance", "--snapshot", folder)

    assert_written_again(snapshot, linker_reference_data / "binance" / folder, written, before)
    assert "API calls: Blockscout 0, Bitcoin API 0 ({}), TronGrid 0;" in printed


def test_tron_senders_four_steps_back(linker_replay_copy: Path, linker_reference_data: Path) -> None:
    folder = "until_2026-11-04T20_fbi"
    snapshot = linker_replay_copy / "data" / "binance" / folder
    written = ["tron_inflow.csv", "tron_inflow_info.json"]
    before = modified_times(snapshot, written)

    printed = ws.run(linker_replay_copy, "trace_tron_back.py", "binance", "--snapshot", folder, "--steps", "4")

    assert_written_again(snapshot, linker_reference_data / "binance" / folder, written, before)
    assert "TronGrid calls 0, retries 0" in printed
