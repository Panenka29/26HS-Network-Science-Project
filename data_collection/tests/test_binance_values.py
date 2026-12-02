"""The values of the Binance case (collect/binance.py): they agree with the window and the seed files of the case in
collect/config.py, the steps compare with the same moments as written and count a time at the late time itself as
late, no other module holds one of them, and the scripts made for this case refuse another one."""
from __future__ import annotations

import argparse
import ast
from datetime import datetime
from pathlib import Path

import pandas as pd
import pytest

import find_recoveries
import trace_from_addresses
import watch_holdings_tron
from collect import binance, config
from collect.api.blockscout import Blockscout
from collect.api.trongrid import TronGrid
from collect.checks import paid_out_ratio, recoveries
from collect.domain import unix
from collect.folders import Folders
from collect.holdings import tron
from collect.reports import start_list as start_list_report
from collect.snapshots import window
from collect.thorchain.tron_to_bitcoin import swaps_into_bitcoin
from collect.trace import start_list

import workspace as ws


def test_the_snapshots_and_the_late_time_end_where_their_windows_end() -> None:
    start, end_6 = window(binance.CASE, 6)
    end_14 = window(binance.CASE, 14)[1]
    assert binance.START == "2026-10-29T20:00:00Z" and start == datetime.fromisoformat(binance.START)
    assert datetime.fromisoformat(binance.LATE_FROM) == end_6
    assert binance.ETHEREUM_6_DAYS.startswith(f"until_{end_6:%Y-%m-%dT%H}_")
    for snapshot in (binance.ETHEREUM_14_DAYS, binance.TRON_14_DAYS_5_HOPS, binance.TRON_14_DAYS_7_HOPS):
        assert f"until_{end_14:%Y-%m-%dT%H}_" in snapshot


def test_the_fbi_list_is_a_seed_file_of_the_case_named_after_the_alert() -> None:
    assert f"seeds/{binance.FBI_LIST}" in config.CASES[binance.CASE]["seed_files"]
    assert binance.FBI_LIST == f"{binance.CASE}_fbi_{binance.FBI_LIST_DATE}.csv"


def test_the_late_time_in_the_form_each_step_compares_it() -> None:
    """The times in transfers.csv are text: the holdings report compares them with the full form, the summary of a
    start list with the form without the Z; the paid-out ratio compares parsed times."""
    assert tron.ACTIVE_AFTER == "2026-11-04T20:00:00.000000Z"
    assert binance.LATE_FROM.removesuffix("Z") == "2026-11-04T20:00:00"
    assert paid_out_ratio.CUT == pd.Timestamp("2026-11-04T20:00:00Z")


def test_a_time_at_the_late_time_counts_as_late_in_every_step(tmp_path: Path,
                                                              capsys: pytest.CaptureFixture[str]) -> None:
    """One comparison everywhere, from LATE_FROM on: a transfer, a swap and an account's last activity at the late time
    itself are late in the summary of a start list, the paid-out ratio, the groups of the swaps from Tron into Bitcoin
    and the Tron holdings report."""
    at = "2026-11-04T20:00:00.000000Z"                      # the late time, in the form of the times of transfers.csv
    wallet, payer = "0x" + "a1" * 20, "0x" + "b2" * 20
    snapshot = tmp_path / "binance" / "until_x"
    snapshot.mkdir(parents=True)
    (snapshot / "transfers.csv").write_text(
        "tx_hash,idx,kind,timestamp,src,dst,token,symbol,amount,usd,hop\n"
        f"0x1,0,eth,2026-11-01T00:00:00.000000Z,{payer},{wallet},,ETH,418.4,1000000.0,1\n"
        f"0x2,0,eth,{at},{wallet},{payer},,ETH,836.8,2000000.0,2\n")
    (snapshot / "addresses.csv").write_text(f"address,role,expanded\n{wallet},traced,True\n{payer},traced,False\n")

    start_list_report.print_late({}, start_list_report.read_transfers(snapshot / "transfers.csv"))
    assert "AFTER 4 NOV 2026 20:00 UTC: 1 transfers, USD 2,000,000" in capsys.readouterr().out
    paid_out_ratio.run(argparse.Namespace(case="binance", folders=["until_x"]), Folders(code=tmp_path, data=tmp_path))
    assert "USD paid after 4 Nov by all followed wallets: 2.00 m" in capsys.readouterr().out
    swap_memo = "=:b:bc1qxy2kgdygjrsqtzq2n0yrf2493p83kkfjhx0wlh"
    memos = pd.DataFrame([("t1", at, "TS1", "TV", "100", "TRX", "32", swap_memo)],
                         columns=["tx_hash", "timestamp", "src", "dst", "amount", "symbol", "usd", "memo"])
    assert [row["group"] for row in swaps_into_bitcoin(memos, unix(binance.LATE_FROM), None)] == ["late"]

    assert tron.payments_out([snapshot], {wallet})[1] == {wallet: 2000000.0}
    run_rows = pd.DataFrame([{"checked_at": "2026-11-20T00:00:00.000000Z", "chain": "tron", "address": wallet,
                              "group": "traced", "trx": 0.0, "trx_staked": 0.0, "usdt": 0.0, "usd": 0.0,
                              "last_activity": at}])
    tron.report(run_rows, None, {}, [None], "")
    assert f"active after {at} (ACTIVE_AFTER) by the account's own fields: 1 of 1" in capsys.readouterr().out


def module_strings(tree: ast.Module) -> list[str]:
    """The string constants of a module, without docstrings and the help texts of command-line options."""
    left_out = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef)) and ast.get_docstring(node) is not None:
            left_out.add(id(node.body[0].value))
        if isinstance(node, ast.keyword) and node.arg == "help":
            left_out.update(id(sub) for sub in ast.walk(node.value))
    return [node.value for node in ast.walk(tree) if isinstance(node, ast.Constant) and isinstance(node.value, str)
            and id(node) not in left_out]


def test_no_other_module_holds_a_value_of_the_case() -> None:
    """collect/config.py holds the window and the seed files of every case and is left out."""
    values = [value for name, value in vars(binance).items() if name.isupper() and isinstance(value, str)]
    values.append(binance.LATE_FROM[:13])                       # the late time in any form: 2026-11-04T20
    modules = sorted(ws.CODE.glob("*.py")) + sorted((ws.CODE / "collect").rglob("*.py"))
    found = [f"{path.relative_to(ws.CODE)}: {text!r}"
             for path in modules if path.relative_to(ws.CODE).as_posix() not in ("collect/binance.py", "collect/config.py")
             for text in module_strings(ast.parse(path.read_text())) if any(value in text for value in values)]
    assert found == []


def test_the_scripts_made_for_the_case_refuse_another_case(small_folders: Folders, blockscout: Blockscout,
                                                            trongrid: TronGrid) -> None:
    """find_recoveries.py, trace_from_addresses.py --summary and watch_holdings_tron.py stop with a message before they
    read or make anything; the trace of trace_from_addresses.py works on any case and goes on to read its start list."""
    refusals = [
        (lambda: recoveries.run(find_recoveries.build_parser().parse_args(["bybit"]), blockscout, small_folders),
         "find_recoveries.py"),
        (lambda: start_list.run(trace_from_addresses.build_parser().parse_args(["bybit", "--tag", "t", "--summary"]),
                                blockscout, small_folders), "trace_from_addresses.py --summary"),
        (lambda: tron.run(watch_holdings_tron.build_parser().parse_args(["bybit", "--list-only"]), trongrid,
                          small_folders), "watch_holdings_tron.py"),
    ]
    for run, script in refusals:
        with pytest.raises(SystemExit) as stopped:
            run()
        assert str(stopped.value) == f"{script} works on the case binance only, not on bybit"
    assert sorted(path.name for path in small_folders.data.iterdir()) == ["binance", "labels"]
    with pytest.raises(FileNotFoundError):
        start_list.run(trace_from_addresses.build_parser().parse_args(["bybit", "--tag", "t", "--list-only"]),
                       blockscout, small_folders)
