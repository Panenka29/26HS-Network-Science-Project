"""The trace from a start list (collect/trace/start_list.py, trace_from_addresses.py): the start list as --list-only
prints it, and the download cache that --cache-from copies. Hand-made start lists and folders."""
from __future__ import annotations

from pathlib import Path

import pytest

from collect.thorchain.memos import ethereum_memos
from collect.trace.start_list import copied_cache, print_start_list


def test_the_start_list_is_printed_with_the_largest_memo_amount_first(capsys: pytest.CaptureFixture[str]) -> None:
    starts = {"0xa1": {"memos": 2, "memo_usd": 1_500.4, "first_memo": "2026-11-01T10:00:00.000000Z",
                       "last_memo": "2026-11-02T11:30:00.000000Z"},
              "0xb2": {"memos": 12, "memo_usd": 250_000.0, "first_memo": "2026-10-30T08:00:00.000000Z",
                       "last_memo": "2026-11-05T09:15:00.000000Z"}}
    print_start_list(starts)
    assert capsys.readouterr().out == (
        "    0xb2   12 memos  USD      250,000  2026-10-30T08:00 to 2026-11-05T09:15\n"
        "    0xa1    2 memos  USD        1,500  2026-11-01T10:00 to 2026-11-02T11:30\n")


def test_the_cache_is_copied_only_into_a_snapshot_without_one(tmp_path: Path,
                                                              capsys: pytest.CaptureFixture[str]) -> None:
    (tmp_path / "until_E_source" / "cache" / "tx").mkdir(parents=True)
    (tmp_path / "until_E_source" / "cache" / "tx" / "0xh.json.gz").write_bytes(b"stored")
    snapshot = tmp_path / "until_E_target"

    assert copied_cache(tmp_path, None, snapshot) == "" and not snapshot.exists()
    assert copied_cache(tmp_path, "until_E_source", snapshot) == "until_E_source"
    assert (snapshot / "cache" / "tx" / "0xh.json.gz").read_bytes() == b"stored"
    assert copied_cache(tmp_path, "until_E_source", snapshot) == ""            # the snapshot has a cache now
    assert capsys.readouterr().out == "copied the download cache of until_E_source\n"



def test_the_memos_to_ethereum_addresses_are_grouped_by_destination() -> None:
    """Asset code e or ETH.<asset>, the destination before "/" in lower case; a 0x address under another asset code
    is counted apart, anything else is left out."""
    a, b = "0x" + "ab" * 20, "0x" + "cd" * 20
    rows = [{"asset": "e", "destination": a.upper().replace("0X", "0x") + "/0xrefund"},
            {"asset": " eth.usdt-0xdac ", "destination": f" {a} "},
            {"asset": "ETH.ETH", "destination": b},
            {"asset": "BSC.BNB", "destination": b},
            {"asset": "e", "destination": "0x123"},
            {"asset": "b", "destination": "bc1qsomething"}]
    by_address, other = ethereum_memos(rows)
    assert dict(by_address) == {a: rows[:2], b: [rows[2]]} and other == 1

