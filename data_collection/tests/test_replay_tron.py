"""Replay of the Tron snapshot on the reference data: the trace, its network, the swaps into Bitcoin and the check of the
contract exits, with the network blocked.

The reference contract_exits.csv was made with --blocklist external/elliptic_binance_blocklist_2026-11-13.csv, a
third-party list that is not part of the reference data. The test rebuilds, in the temporary copy only, the part of
that list that the csv shows (the contracts with on_blocklist True) under the same file name. The csv is then the same
byte for byte. In contract_exits_info.json the list's sha256 and the counts of a collector's senders and receivers on
the list depend on the rest of the third-party list; the test computes them from the rebuilt list and the collector's
cached reads.
"""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

import pandas as pd

import workspace as ws

FOLDER = "tron_until_2026-11-12T20_hops7_cap2000"
BLOCKLIST = "external/elliptic_binance_blocklist_2026-11-13.csv"


def rebuild_blocklist(code: Path, reference_csv: Path) -> Path:
    with open(reference_csv, newline="", encoding="utf-8") as file:
        listed = [row["address"] for row in csv.DictReader(file) if row["on_blocklist"] == "True"]
    path = code / BLOCKLIST
    path.parent.mkdir()
    path.write_text("\n".join(listed) + "\n")
    return path


def collector_counts_on_list(snapshot: Path, listed: set[str]) -> dict[str, int]:
    """The collector's senders and receivers on the list and their USDT, as check_tron_contracts.py counts them,
    from the cached reads of the snapshot's one collector."""
    (path,) = (snapshot / "cache" / "contract_details").glob("collector_*.json")
    reads = json.loads(path.read_text())
    received = pd.DataFrame(reads["in"], columns=["other", "usdt", "ms"])
    paid = pd.DataFrame(reads["out"], columns=["other", "usdt", "ms"])
    from_listed, to_listed = received["other"].isin(listed), paid["other"].isin(listed)
    return {"senders on the blocklist": int(received.loc[from_listed, "other"].nunique()),
            "usdt in from senders on the blocklist": round(float(received.loc[from_listed, "usdt"].sum())),
            "receivers on the blocklist": int(paid.loc[to_listed, "other"].nunique()),
            "usdt out to receivers on the blocklist": round(float(paid.loc[to_listed, "usdt"].sum()))}


def test_tron_trace_network_swaps_and_contracts_14_days(replay_copy: Path, reference_data: Path) -> None:
    data = replay_copy / "data"
    snapshot = data / "binance" / FOLDER
    reference = reference_data / "binance" / FOLDER
    ws.clear_snapshot(snapshot)
    ws.use_freezes_of_14_day_window(data)
    blocklist = rebuild_blocklist(replay_copy, reference / "contract_exits.csv")

    ws.run(replay_copy, "step2_trace_tron.py", "binance", "--days", "14", "--hops", "7", "--cap", "2000",
           "--tag", "hops7_cap2000")
    printed = ws.run(replay_copy, "step3_build_network.py", "binance", "--snapshot", FOLDER)
    ws.run(replay_copy, "link_tron_to_bitcoin.py", "binance", "--snapshot", FOLDER)
    ws.run(replay_copy, "check_tron_contracts.py", "binance", "--snapshot", FOLDER, "--blocklist", BLOCKLIST)

    def from_rebuilt_list(info: dict) -> dict:
        info["blocklist_sha256"] = hashlib.sha256(blocklist.read_bytes()).hexdigest()
        listed = set(blocklist.read_text().split())
        info["collectors"]["collector 1"].update(collector_counts_on_list(snapshot, listed))
        return info

    ws.assert_same_folder(snapshot, reference, json_changes={"contract_exits_info.json": from_rebuilt_list})
    ws.assert_network_line(printed, snapshot)


def test_contract_exits_without_blocklist(replay_copy: Path) -> None:
    """The final run calls check_tron_contracts.py without --blocklist; the reference data holds no file made that
    way. Compared with the recorded output of check_tron_contracts.py without --blocklist on the reference snapshot
    tron_until_2026-11-12T20_hops7_cap2000: tests/expected/contract_exits_without_blocklist.csv and
    contract_exits_info_without_blocklist.json."""
    snapshot = replay_copy / "data" / "binance" / FOLDER
    (snapshot / "contract_exits.csv").unlink()
    (snapshot / "contract_exits_info.json").unlink()

    printed = ws.run(replay_copy, "check_tron_contracts.py", "binance", "--snapshot", FOLDER)

    ws.assert_file_matches_expected(snapshot / "contract_exits.csv", "contract_exits_without_blocklist.csv")
    ws.assert_same_json(snapshot / "contract_exits_info.json", ws.EXPECTED / "contract_exits_info_without_blocklist.json")
    assert "wrote contract_exits.csv (160 rows)" in printed
