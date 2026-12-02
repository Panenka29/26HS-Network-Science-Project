"""The line that a final run writes into its log about the result of a command: API calls, rows, N and L, read from
what the command printed and from the files it wrote. The kind of a command ("after" in plan.Plan.steps) says which."""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path
from typing import Any


def rows(path: Path) -> int | None:
    """Data rows of a CSV file (quoted line breaks counted correctly), None if it does not exist."""
    if not path.exists():
        return None
    with open(path, newline="", encoding="utf-8") as file:
        return sum(1 for _ in csv.reader(file)) - 1


def read_json(path: Path) -> Any:
    """The content of a json file, None if it does not exist."""
    return json.loads(path.read_text()) if path.exists() else None


def result_line(command: dict, output: str, case_folder: Path) -> str:
    """One line about the result of a command: API calls, rows, N and L."""
    kind, folder = command.get("after"), case_folder / command.get("folder", "")
    if kind == "network":
        match = re.search(r"N = (\d+) addresses, L = (\d+) edges", output)
        return f"N = {match.group(1)}, L = {match.group(2)}" if match else "no N and L in the output"
    if kind == "trace":
        record = read_json(folder / "run_info.json") or {}
        calls = (f"TronGrid calls {record.get('trongrid_calls')}" if "trongrid_calls" in record
                 else f"API calls {record.get('api_calls')}")
        return (f"{calls}, retries {record.get('api_retries', record.get('trongrid_retries'))}; transfers.csv "
                f"{rows(folder / 'transfers.csv')} rows, addresses.csv {rows(folder / 'addresses.csv')} rows; "
                f"preview {record.get('preview')}")
    if kind == "freezes":
        match = re.search(r"wrote (\S+): (\d+) freezes", output)
        calls_found = re.search(r"API calls: (\d+)", output)
        return (f"{match.group(2)} freezes in {Path(match.group(1)).name}" if match else "no freezes line") + \
               (f"; Blockscout calls {calls_found.group(1)}" if calls_found else "")
    if kind == "links":
        record = read_json(folder / "tron_to_bitcoin_info.json") or {}
        return (f"Bitcoin API calls {record.get('bitcoin_api_calls')}; swaps into Bitcoin "
                f"{record.get('swaps_into_bitcoin')}, by status {record.get('by_status')}; tron_to_bitcoin_payouts.csv "
                f"{rows(folder / 'tron_to_bitcoin_payouts.csv')} rows")
    if kind == "thorchain":
        record = read_json(folder / "thorchain_info.json") or {}
        return (f"Blockscout calls {record.get('blockscout_calls')}, Bitcoin API calls "
                f"{record.get('bitcoin_api_calls')}; deposits {record.get('deposits')}, by status "
                f"{record.get('by_status')}; vaults {record.get('vaults')}; payouts "
                f"{record.get('payout_transactions')} with {record.get('payout_btc')} BTC to "
                f"{record.get('payout_addresses')} addresses")
    if kind == "contracts":
        record = read_json(folder / "contract_exits_info.json") or {}
        return (f"TronGrid calls {record.get('trongrid_calls')}; contract_exits.csv "
                f"{rows(folder / 'contract_exits.csv')} rows")
    if kind == "recoveries":
        record = read_json(folder / "recoveries_info.json") or {}
        return (f"Blockscout calls {record.get('api_calls')} (all runs {record.get('api_calls_all_runs')}); "
                f"recoveries.csv {rows(folder / 'recoveries.csv')} rows")
    if kind == "joined":
        record = (read_json(folder / "joined_info.json") or {}).get("counts", {})
        return (f"N = {record.get('N')}, L = {record.get('L')}, weakly connected components "
                f"{record.get('weakly_connected_components')}")
    if kind == "holdings":
        match = re.search(r"appended (\d+) rows to (\S+)", output)
        return f"appended {match.group(1)} rows to {Path(match.group(2)).name}" if match else "nothing appended"
    return ""
