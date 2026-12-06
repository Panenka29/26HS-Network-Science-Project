"""The pieces of the printed summary of find_recoveries.py (collect/reports/recoveries.py), on hand-made rows: which
rows each section takes, the tables and lines it prints, and the frozen amounts it compares with."""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from collect.binance import COLLECTOR, HOT_WALLET
from collect.reports import recoveries as report

WALLET, OTHER, TOKEN = "0x" + "a1" * 20, "0x" + "b2" * 20, "0x" + "c3" * 20


def rows(*changes: dict) -> pd.DataFrame:
    """Rows with the columns of recoveries.csv that the summary reads; each dict changes one row."""
    base = {"tx_hash": "0xt1", "timestamp": "2026-11-01T10:00:00.000000Z", "token": TOKEN, "symbol": "USDT",
            "amount": 1500.0, "src": WALLET, "dst": OTHER, "kind": "taken back", "listed": True, "usd": 1500.0,
            "usd_blockscout_now": None, "tinfo": None, "token_note": "listed", "src_role": "traced", "src_tags": "",
            "dst_role": "outside our data", "tx_sender": OTHER, "tx_sender_role": "outside our data", "called": TOKEN,
            "called_name": "TetherToken", "called_tags": "", "method": "transferFrom", "in_window": True}
    return pd.DataFrame([{**base, **change} for change in changes])


def test_money_rounds_to_whole_dollars_and_shows_a_dash_for_no_value() -> None:
    assert report.money(1234567.4) == "1,234,567"
    assert report.money(float("nan")) == "-"
    assert report.money(None) == "-"


def test_taken_back_rows_are_the_first_legs_out_of_the_trail() -> None:
    recoveries = rows({}, {"src": OTHER}, {"kind": "own transfer"})
    assert report.taken_back_rows(recoveries, {WALLET}).index.tolist() == [0]


def test_collector_rows_leave_out_the_fake_tokens() -> None:
    fake = "address poisoning (fake token)"
    recoveries = rows({"dst": COLLECTOR}, {"src": COLLECTOR, "dst": HOT_WALLET}, {"dst": COLLECTOR, "kind": fake}, {})
    assert report.collector_rows(recoveries).index.tolist() == [0, 1]


def test_table_by_counts_transfers_transactions_and_wallets() -> None:
    recoveries = rows({}, {"tx_hash": "0xt2", "usd": 500.0}, {"kind": "minted", "usd": float("nan"),
                                                              "usd_blockscout_now": 20.6})
    table = report.table_by(recoveries, ["kind"]).splitlines()
    assert table[0].split() == ["transfers", "txs", "wallets", "usd", "usd_now"]
    assert table[2].split() == ["minted", "1", "1", "1", "0", "21"]
    assert table[3].split() == ["taken", "back", "2", "2", "1", "2,000", "0"]


def test_transfer_line_names_holder_receiver_sender_and_called_contract() -> None:
    recoveries = rows({"tinfo": {"holders": 12}, "usd_blockscout_now": 7.4, "called_tags": "Safe",
                       "src_tags": "Binance 14",
                       "in_window": False})
    line = report.transfer_line(next(recoveries.itertuples()))
    assert line == (f"   2026-11-01T10:00         USDT             1,500.00 usd        1,500 [listed, holders 12, now "
                    f"USD 7] {WALLET[:10]} (traced; Binance 14) -> {OTHER[:10]} (outside our data) | sent by "
                    f"{OTHER[:10]} (outside our data), called {TOKEN[:10]} TetherToken {{Safe}} transferFrom | 0xt1 | "
                    f"after the window")


def test_token_amounts_read_the_tokens_column_of_the_holdings_log() -> None:
    assert report.token_amounts("USDT 1,234.5; USDC 10") == {"USDT": 1234.5, "USDC": 10.0}
    assert report.token_amounts("Wrapped BTC 0.5;  ") == {"Wrapped BTC": 0.5}
    assert report.token_amounts("") == {}


def test_frozen_amounts_take_the_newest_ethereum_run_and_the_issuers_own_token(tmp_path: Path) -> None:
    (tmp_path / "freezes.csv").write_text(
        "address,issuer,timestamp,tx_hash,block\n"
        f"{WALLET},USDT,2026-11-01T00:00:00.000000Z,0x1,1\n"
        f"{OTHER},USDC,2026-11-02T00:00:00.000000Z,0x2,2\n"
        f"{OTHER},USDT,2026-11-03T00:00:00.000000Z,0x3,3\n")
    (tmp_path / "holdings_log.csv").write_text(
        "checked_at,chain,address,role,native,native_unit,usd,tokens,n_tx\n"
        f"2026-11-20T00:00:00.000000Z,ethereum,{WALLET},seed,0,ETH,0,\"USDT 9,999\",\n"
        f"2026-11-21T00:00:00.000000Z,ethereum,{WALLET},seed,0,ETH,0,\"USDT 1,000.5; USDC 7\",\n"
        f"2026-11-21T00:00:00.000000Z,ethereum,{OTHER},traced,0,ETH,0,,\n"
        f"2026-11-22T00:00:00.000000Z,bitcoin,bc1qx,seed,1,BTC,0,,4\n")

    frozen, n_frozen, run = report.frozen_amounts(tmp_path)

    assert dict(frozen) == {"USDT": 1000.5, "USDC": 0.0}
    assert (n_frozen, run) == (1, "2026-11-21T00:00:00.000000Z")


def test_the_comparison_with_the_frozen_amounts_says_so_when_none_is_held(tmp_path: Path,
                                                                          capsys: pytest.CaptureFixture[str]) -> None:
    """When the addresses of freezes.csv hold no frozen USDT or USDC in the newest Ethereum run, the amounts are printed
    without a share of the frozen amount and a line says why; the numbers for recoveries_info.json come back as always.
    Both forms of the rows: with numbers, and empty without a type (sums of plain zeros)."""
    (tmp_path / "freezes.csv").write_text(
        f"address,issuer,timestamp,tx_hash,block\n{WALLET},USDT,2026-11-01T00:00:00.000000Z,0x1,1\n")
    (tmp_path / "holdings_log.csv").write_text(
        "checked_at,chain,address,role,native,native_unit,usd,tokens,n_tx\n"
        f"2026-11-21T00:00:00.000000Z,ethereum,{WALLET},seed,0,ETH,0,,\n")

    for taken_back in (rows({}), rows({}).astype(object)[:0]):
        comparison = report.compare_with_frozen(tmp_path, taken_back, taken_back)
        printed = capsys.readouterr().out.splitlines()
        assert "%" not in "".join(printed)
        assert printed[-1] == ("   no share of the frozen amount: the addresses of freezes.csv hold no frozen USDT or "
                               "USDC in that run")
        assert comparison["frozen_usdt_usdc"] == {"USDT": 0.0} and comparison["frozen_total"] == 0
        assert comparison["taken_back_out_of_trail"]["transfers"] == len(taken_back)
