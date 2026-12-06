"""final_run.py --dry-run prints the commands of the final run and checks the output folders that exist already.

Its output is compared with the recorded output in tests/expected/final_run_dry_run_<scenario>.txt, recorded with the
same arguments on the same hand-made folders (no snapshot: only the settings files of the folders matter to a dry run,
so these tests need no reference data). The interpreter's path and the path of the copy are replaced by <python> and
<code>.
"""
from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import pytest

import workspace as ws

E14 = "2026-11-12T20"


def write_json(path: Path, content: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(content, indent=2))


def folders_of_the_14_day_run(binance: Path) -> None:
    """The Tron and Bitcoin snapshots exist with the settings the run would give them."""
    write_json(binance / f"tron_until_{E14}_hops7_cap2000" / "run_info.json",
               {"tag": "hops7_cap2000", "hops": 7, "cap_per_hop": 2000})
    write_json(binance / f"bitcoin_until_{E14}_fbi" / "run_info.json", {"tag": "fbi", "start_from": ""})


def folders_with_other_settings(binance: Path) -> None:
    """For --suffix x: one folder of each kind the check knows (other settings, same settings, no settings file)."""
    write_json(binance / f"until_{E14}_fbi_theft_x" / "run_info.json", {"tag": "fbi_theft_x", "hops": 5})
    (binance / f"tron_until_{E14}_hops7_cap2000_x" / "cache").mkdir(parents=True)
    write_json(binance / f"bitcoin_until_{E14}_fbi_x" / "run_info.json", {"tag": "fbi_x", "start_from": ""})
    write_json(binance / f"until_{E14}_tron_swaps_x" / "run_info.json",
               {"script": "trace_from_addresses.py", "tag": "tron_swaps_x", "hops": 3,
                "start_list_source": {"memos": f"tron_until_{E14}_hops7_cap2000_x/bridge_memos.csv",
                                      "not_in_snapshot": f"until_{E14}_fbi_theft/addresses.csv"}})
    eth_swaps_btc = binance / f"bitcoin_until_{E14}_eth_swaps_x"
    write_json(eth_swaps_btc / "run_info.json",
               {"tag": "eth_swaps_x", "start_from": f"until_{E14}_fbi_theft_x/thorchain_payouts.csv"})
    (eth_swaps_btc / "network_nodes.csv").write_text("address\n")
    traces = {"eth_fbi": f"until_{E14}_fbi_theft_x", "eth_swaps": f"until_{E14}_tron_swaps_x",
              "tron": f"tron_until_{E14}_hops7_cap2000_x", "btc_fbi": f"bitcoin_until_{E14}_fbi_x",
              "btc_swaps": f"bitcoin_until_{E14}_tron_swaps"}
    write_json(binance / f"joined_until_{E14}_x" / "joined_info.json",
               {"inputs": {"traces": {key: {"chain": "", "snapshot": f"data_collection/data/binance/{trace}"}
                                      for key, trace in traces.items()}}})


SCENARIOS: dict[str, tuple[list[str], Callable[[Path], None] | None]] = {
    "config_window": (["--dry-run"], None),
    "days14": (["--dry-run", "--days", "14"], folders_of_the_14_day_run),
    "rehearsal": (["--dry-run", "--days", "14", "--suffix", "rehearsal14", "--swap-cache-from",
                   "until_2026-11-12T20_tron_swaps", "--from-step", "2", "--to-step", "9"], None),
    "existing_folders": (["--dry-run", "--days", "14", "--suffix", "x"], folders_with_other_settings),
    "one_step": (["--dry-run", "--from-step", "12", "--to-step", "12"], None),
}


def dry_run(code: Path, scenario: str) -> str:
    args, make_folders = SCENARIOS[scenario]
    if make_folders:
        make_folders(code / "data" / "binance")
    return ws.normalized(ws.run(code, "final_run.py", *args), code)


@pytest.mark.parametrize("scenario", sorted(SCENARIOS))
def test_dry_run_prints_the_same_commands(code_copy: Path, scenario: str) -> None:
    ws.assert_matches_expected(dry_run(code_copy, scenario), f"final_run_dry_run_{scenario}.txt")
