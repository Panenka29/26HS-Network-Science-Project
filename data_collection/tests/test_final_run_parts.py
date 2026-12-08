"""The pieces of the final run (collect/final_run/) on hand-made folders: the line about each command's result, the
places a run works in and the interpreter it starts the steps with, and the refusal of a window that has not ended."""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

from collect.final_run.outputs import result_line, rows
from collect.final_run.plan import Places, Plan
from collect.final_run.runner import check_window, head_line
from collect.folders import Folders

FINAL_WINDOW = "window 2026-10-29T20:00Z to 2026-11-28T20:00Z (config window)"


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def plan_in(code: Path, **options: object) -> Plan:
    args = argparse.Namespace(**{"days": None, "suffix": "", "from_step": 1, "to_step": 13, "swap_cache_from": None,
                                 "dry_run": False, **options})
    return Plan(args, Places.of(Folders(code, code / "data")))


def test_rows_counts_data_rows_with_quoted_line_breaks(tmp_path: Path) -> None:
    write(tmp_path / "a.csv", 'x,y\r\n1,"two\r\nlines"\r\n3,4\r\n')
    assert rows(tmp_path / "a.csv") == 2
    assert rows(tmp_path / "missing.csv") is None


def test_the_result_line_of_each_kind_of_command(tmp_path: Path) -> None:
    write(tmp_path / "eth" / "run_info.json", json.dumps({"api_calls": 12, "api_retries": 1, "preview": False}))
    write(tmp_path / "eth" / "transfers.csv", "a\n1\n2\n")
    write(tmp_path / "eth" / "addresses.csv", "a\n1\n")
    write(tmp_path / "eth" / "thorchain_info.json", json.dumps({
        "blockscout_calls": 4, "bitcoin_api_calls": 2, "deposits": 3, "by_status": {"linked": 3}, "vaults": 1,
        "payout_transactions": 2, "payout_btc": 0.5, "payout_addresses": 1}))
    write(tmp_path / "eth" / "recoveries_info.json", json.dumps({"api_calls": 5, "api_calls_all_runs": 9}))
    write(tmp_path / "eth" / "recoveries.csv", "a\n1\n")
    write(tmp_path / "tron" / "run_info.json",
          json.dumps({"trongrid_calls": 7, "trongrid_retries": 0, "preview": True}))
    write(tmp_path / "tron" / "tron_to_bitcoin_info.json", json.dumps({
        "bitcoin_api_calls": 3, "swaps_into_bitcoin": 2, "by_status": {"linked": 2}}))
    write(tmp_path / "tron" / "tron_to_bitcoin_payouts.csv", "a\n1\n2\n")
    write(tmp_path / "joined" / "joined_info.json", json.dumps({"counts": {"N": 10, "L": 20,
                                                                         "weakly_connected_components": 3}}))

    def line(after: str, output: str = "", folder: str = "eth") -> str:
        return result_line({"after": after, "folder": folder}, output, tmp_path)

    assert line("network", "...\nN = 12 addresses, L = 30 edges\n") == "N = 12, L = 30"
    assert line("network", "nothing") == "no N and L in the output"
    assert line("trace") == "API calls 12, retries 1; transfers.csv 2 rows, addresses.csv 1 rows; preview False"
    assert line("trace", folder="tron") == ("TronGrid calls 7, retries 0; transfers.csv None rows, addresses.csv None "
                                            "rows; preview True")
    assert result_line({"after": "freezes"}, f"wrote {tmp_path}/freezes_x.csv: 5 freezes\nAPI calls: 2 (retries 0)\n",
                       tmp_path) == "5 freezes in freezes_x.csv; Blockscout calls 2"
    assert result_line({"after": "freezes"}, "", tmp_path) == "no freezes line"
    assert line("links", folder="tron") == ("Bitcoin API calls 3; swaps into Bitcoin 2, by status {'linked': 2}; "
                                            "tron_to_bitcoin_payouts.csv 2 rows")
    assert line("thorchain") == ("Blockscout calls 4, Bitcoin API calls 2; deposits 3, by status {'linked': 3}; "
                                 "vaults 1; payouts 2 with 0.5 BTC to 1 addresses")
    assert line("contracts", folder="tron") == "TronGrid calls None; contract_exits.csv None rows"
    assert line("recoveries") == "Blockscout calls 5 (all runs 9); recoveries.csv 1 rows"
    assert line("joined", folder="joined") == "N = 10, L = 20, weakly connected components 3"
    assert line("holdings", "appended 4 rows to /x/data/binance/holdings_log.csv\n") == \
        "appended 4 rows to holdings_log.csv"
    assert line("holdings", "") == "nothing appended"
    assert line("") == ""


def test_places_of_the_code_folder_and_the_interpreter_of_the_steps(tmp_path: Path) -> None:
    code = tmp_path / "repo" / "project" / "data_collection"
    code.mkdir(parents=True)
    places = Places.of(Folders(code, code / "data"))
    assert places == Places(code.resolve(), code / "data" / "binance", code.resolve().parent / "analysis",
                            code.resolve().parents[1] / ".venv" / "bin" / "python")
    assert plan_in(code).python == sys.executable
    write(places.venv_python, "")
    assert plan_in(code).python == str(places.venv_python)


def test_a_window_that_has_not_ended_is_refused_and_a_dry_run_says_so(tmp_path: Path,
                                                                      capsys: pytest.CaptureFixture[str]) -> None:
    code = tmp_path / "data_collection"
    before_its_end = datetime(2026, 11, 28, 19, tzinfo=timezone.utc)
    message = ("the window ends 2026-11-28T20:00Z and has not ended yet (the final window; a run now would write "
               "PREVIEW snapshots named after the current hour)")

    with pytest.raises(SystemExit, match=re.escape(f"refused: {message}")):
        check_window(plan_in(code), before_its_end)
    check_window(plan_in(code, dry_run=True), before_its_end)
    check_window(plan_in(code), datetime(2026, 11, 28, 20, tzinfo=timezone.utc))
    with pytest.raises(SystemExit, match=re.escape("refused: the window ends 2026-11-12T20:00Z and has not ended yet "
                                                   "(a run now would write")):
        check_window(plan_in(code, days=14.0), datetime(2026, 11, 12, 19, tzinfo=timezone.utc))

    assert capsys.readouterr().out == f"(dry run; a real run would be refused: {message})\n"


def test_the_first_line_names_window_suffix_steps_and_interpreter(tmp_path: Path) -> None:
    code = tmp_path / "data_collection"
    assert head_line(plan_in(code)) == (f"final run, case binance: {FINAL_WINDOW}, suffix -, steps 1 to 13; "
                                        f"python {sys.executable}")
    assert head_line(plan_in(code, days=14.0, suffix="r14", from_step=2, to_step=9)) == (
        "final run, case binance: window 2026-10-29T20:00Z to 2026-11-12T20:00Z (--days 14), suffix r14, steps 2 to 9; "
        f"python {sys.executable}")


def test_the_network_of_the_trace_from_the_tron_swaps_is_built_again_after_the_vaults_are_found(tmp_path: Path) -> None:
    """link_thorchain.py (step 7) finds the THORChain vaults that step 3 labels as bridge exits: after it and before the
    join, the network of the trace from the swap payout addresses (step 6) is built again, if that trace holds
    transfers."""
    plan = plan_in(tmp_path / "data_collection")
    commands = [command for step in sorted(plan.steps()) for command in plan.steps()[step]]
    scripts = [Path(command["argv"][2]).name for command in commands]
    linker, join = scripts.index("link_thorchain.py"), scripts.index("step4_join_chains.py")
    rebuilt = [command for command in commands[linker + 1:join]
               if command["argv"][2:] == ["step3_build_network.py", "binance", "--snapshot", plan.eth_swaps]]
    assert [command.get("needs") for command in rebuilt] == [f"{plan.eth_swaps}/transfers.csv"]
