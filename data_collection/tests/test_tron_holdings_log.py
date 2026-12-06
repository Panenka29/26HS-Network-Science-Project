"""The rows of the Tron holdings log (collect/holdings/tron.py) from hand-made TronGrid answers, the end of the main
snapshot's window, and how a log grows (collect/csv_files.py append_csv)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from collect import config, domain, fields
from collect.api.trongrid import TronGrid
from collect.csv_files import append_csv
from collect.holdings import tron

import fakes

NOW = "2026-11-20T12:00:00.000000Z"


def test_one_row_per_watched_address_and_the_accounts_not_found(answers: fakes.Answers, trongrid: TronGrid,
                                                                capsys: pytest.CaptureFixture[str]) -> None:
    answers.get(f"{config.TRON_API}/v1/accounts/TKnown", {"data": [{
        "balance": 2_000_000, "frozenV2": [{"amount": 1_000_000}], "trc20": [{domain.TRON_USDT: "3500000"}],
        "latest_opration_time": 1_793_318_400_000}]})
    answers.get(f"{config.TRON_API}/v1/accounts/TUnknown0000", {"data": []})

    rows = tron.holdings_rows(trongrid, [("TKnown", "seed"), ("TUnknown0000", "edge")], NOW)

    assert rows == [{"checked_at": NOW, "chain": "tron", "address": "TKnown", "group": "seed", "trx": 2.0,
                     "trx_staked": 1.0, "usdt": 3.5, "usd": round(3 * config.TRX_PRICE_USD + 3.5),
                     "last_activity": "2026-10-30T00:00:00.000000Z"},
                    {"checked_at": NOW, "chain": "tron", "address": "TUnknown0000", "group": "edge", "trx": 0.0,
                     "trx_staked": 0.0, "usdt": 0.0, "usd": 0, "last_activity": ""}]
    assert capsys.readouterr().out == "TronGrid: 2 calls, 0 retries; accounts not found: 1 ['TUnknown00']\n"
    assert list(rows[0]) == fields.TRON_HOLDINGS_LOG


def test_snapshot_end_from_its_run_record(tmp_path: Path) -> None:
    (tmp_path / "run_info.json").write_text(json.dumps({"start": "s", "end": "2026-11-12T20:00:00.000000Z"}))
    assert tron.snapshot_end(tmp_path) == "2026-11-12T20:00:00.000000Z"
    assert tron.snapshot_end(tmp_path / "no_snapshot") == ""
    assert tron.snapshot_end(None) == ""


def test_a_log_gets_its_header_once_and_crlf_line_ends(tmp_path: Path) -> None:
    log = tmp_path / "log.csv"
    append_csv(log, [{"a": 1, "b": "x"}], ["a", "b"])
    append_csv(log, [{"b": "y", "a": 2}, {"a": 3, "b": ""}], ["a", "b"])
    assert log.read_bytes() == b"a,b\r\n1,x\r\n2,y\r\n3,\r\n"
