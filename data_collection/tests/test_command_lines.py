"""The command-line contract of the scripts that are run from the command line.

Every entry point builds its parser in build_parser(), has main(argv) -> int, and does nothing when imported. Its
options (flags, destination, action, type, default, choices, number of values, required) are those listed in
tests/expected/command_lines.txt; help texts are not part of the comparison. The entry points in RUN_IN_PACKAGE have
their work in the package: main() parses the options and hands them, with the API clients it makes and the folders of
the code, to the function run of a package module, and returns 0; or, where run gives the exit code (final_run.py),
returns what run returns.
"""
from __future__ import annotations

import argparse
import ast
import importlib
import os
import subprocess
from pathlib import Path

import pytest

import workspace as ws

ENTRY_POINTS = ["step0_import_fbi_list", "step1_seeds_and_labels", "step2_trace", "step2_trace_tron",
                "step2_trace_bitcoin", "step3_build_network", "step4_join_chains", "trace_from_addresses",
                "trace_tron_back", "link_thorchain", "link_thorchain_into_eth", "link_tron_to_bitcoin",
                "check_tron_contracts", "check_paid_out_ratio", "compare_holdings", "find_recoveries",
                "watch_holdings", "watch_holdings_tron", "final_run"]
ACTIONS = {argparse._StoreAction: "store", argparse._StoreTrueAction: "store_true"}
RUN_IN_PACKAGE = ["step1_seeds_and_labels", "step2_trace", "step2_trace_tron", "step2_trace_bitcoin",
                  "step3_build_network", "step4_join_chains", "trace_from_addresses", "trace_tron_back",
                  "link_thorchain", "link_thorchain_into_eth", "link_tron_to_bitcoin", "check_tron_contracts",
                  "check_paid_out_ratio", "compare_holdings", "find_recoveries", "watch_holdings",
                  "watch_holdings_tron", "final_run"]
INPUTS = {"Blockscout()", "BitcoinApis()", "TronGrid()", "Folders.of_code()"}    # what main() hands to run


def describe(action: argparse.Action) -> str:
    """One line per option: its name, what it stores and the attributes that differ from argparse's defaults."""
    name = "/".join(action.option_strings) or action.dest
    kind = ACTIONS.get(type(action), type(action).__name__)
    parts = [name, kind, f"dest={action.dest}"]
    if action.type is not None:
        parts.append(f"type={action.type.__name__}")
    if action.nargs is not None and kind != "store_true":
        parts.append(f"nargs={action.nargs}")
    default = action.default
    if default is not None and not (kind == "store_true" and default is False):
        parts.append("default=" + repr(default).replace(str(ws.CODE), "<code>"))
    if action.choices is not None:
        parts.append(f"choices={list(action.choices)}")
    if action.required:
        parts.append("required")
    return "  " + " ".join(parts)


def options_of(name: str) -> str:
    parser = importlib.import_module(name).build_parser()
    lines = [describe(argument) for argument in parser._actions if not isinstance(argument, argparse._HelpAction)]
    return "\n".join([f"{name}.py", *lines]) + "\n"


def test_every_entry_point_keeps_its_options() -> None:
    ws.assert_matches_expected("".join(options_of(name) for name in ENTRY_POINTS), "command_lines.txt")


def test_importing_an_entry_point_does_nothing(code_copy: Path) -> None:
    """Imported with a case name on the command line, no entry point reads, writes or prints anything."""
    for name in ENTRY_POINTS:
        program = (f"import sys; sys.path[:0] = [{str(ws.OFFLINE.parent)!r}, '.']; import offline; "
                   f"offline.block_network(); sys.argv = ['{name}.py', 'binance']; import {name}; print('imported')")
        result = subprocess.run([ws.PYTHON, "-c", program], cwd=code_copy, capture_output=True, text=True,
                                env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
        assert (result.returncode, result.stdout) == (0, "imported\n"), f"{name}: {result.stdout}{result.stderr}"
    assert not (code_copy / "data").exists()


def main_function_and_call(tree: ast.Module) -> tuple[ast.FunctionDef | None, bool]:
    main = next((n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "main"), None)
    guard = any(isinstance(n, ast.If) and ast.unparse(n.test) == "__name__ == '__main__'"
                and [ast.unparse(statement) for statement in n.body] == ["raise SystemExit(main())"] for n in tree.body)
    return main, guard


@pytest.mark.parametrize("name", ENTRY_POINTS)
def test_main_takes_argv_and_returns_an_exit_code(name: str) -> None:
    main, guard = main_function_and_call(ast.parse((ws.CODE / f"{name}.py").read_text()))
    assert main is not None and guard, f"{name}.py: main() or the call raise SystemExit(main()) is missing"
    assert ast.unparse(main.args) == "argv: Sequence[str] | None=None"
    assert ast.unparse(main.returns) == "int"


@pytest.mark.parametrize("name", RUN_IN_PACKAGE)
def test_main_hands_the_options_the_clients_and_the_folders_to_run(name: str) -> None:
    tree = ast.parse((ws.CODE / f"{name}.py").read_text())
    main, _ = main_function_and_call(tree)
    lines = [ast.unparse(statement) for statement in main.body]
    returns_run = len(lines) == 2 and lines[1].startswith("return ")
    assert lines[0] == "args = build_parser().parse_args(argv)" and (
        returns_run or len(lines) == 3 and lines[2] == "return 0"), \
        f"{name}.py: main() does more than parse, call run and return 0 or its exit code: {lines}"
    call = main.body[1].value
    package_modules = {alias.asname or alias.name for node in tree.body if isinstance(node, ast.ImportFrom)
                       and (node.module or "").startswith("collect.") for alias in node.names}
    assert isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute) and call.func.attr == "run"
    assert ast.unparse(call.func.value) in package_modules, f"{name}.py: run is not a function of a package module"
    passed = [ast.unparse(argument) for argument in call.args[1:]]
    assert ast.unparse(call.args[0]) == "args" and set(passed) <= INPUTS and passed[-1] == "Folders.of_code()", \
        f"{name}.py: run gets {passed}"
