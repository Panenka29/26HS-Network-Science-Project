"""Writes the tables of a run: one CSV per table, tables.md (the main tables as Markdown) and run_info.json (how the
run was made: settings, the commit from git rev-parse, package versions, the networks). run_analysis.py calls
write_csv_files, write_tables_md and write_run_info with the tables and the networks.
"""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import networkx as nx
import numpy as np
import pandas as pd
import scipy

from networks import Network

THREE_DECIMALS = frozenset({"observed", "mean", "deviation", "observed_binance", "observed_bybit", "G_rnd_binance",
                            "G_rnd_bybit", "deviation_binance", "deviation_bybit"})
COLUMNS_A = ["network", "order", "list", "listed", "sampled", "reached", "share_reached", "s_in_usd",
             "s_in_on_paths_usd", "share_on_paths", "share_at_reached"]
COLUMNS_A_RESTS_ON = ["variant", "sampled", "reached", "share_reached", "share_on_paths", "share_at_reached"]
COLUMNS_B_WAITS = ["network", "group", "hop", "received", "paid_on", "not_paid_on", "median_min", "share_within_10_min",
                   "share_within_1_d", "median_blocks", "first_move_by_another_party", "paid_out_10x_what_came_in"]
COLUMNS_C_PAIRS = ["k", "nodes", "measure", "N_binance", "L_binance", "observed_binance", "G_rnd_binance",
                   "verdict_binance", "N_bybit", "L_bybit", "observed_bybit", "G_rnd_bybit", "verdict_bybit",
                   "same_side"]
COLUMNS_C_WITHOUT_SMALL_LINKS = ["min_link_usd", "k", "nodes", "measure", "N", "L", "observed", "mean", "verdict",
                                 "deviation"]
COLUMNS_X = ["network", "T_0_hours", "candidates", "later_transfers", "n", "rule", "share_transfers", "share_usd",
             "share_transfers_payer_or_receiver"]


def write_csv_files(tables: dict[str, pd.DataFrame], out: Path) -> None:
    """One CSV per table: out/<name>.csv."""
    for name, table in tables.items():
        table.to_csv(out / f"{name}.csv", index=False)


def write_tables_md(tables: dict[str, pd.DataFrame], path: Path) -> None:
    """The main tables of a), b), c) and the extension as Markdown."""
    text = ["# Tables of the registered question\n\nWritten by `run_analysis.py`. Numbers only: the reading is yours. "
            "Definitions: `../../README.md`.\n"]
    text += section_a(tables) + section_b(tables) + section_c(tables) + section_x(tables)
    path.write_text("".join(text))


def section_a(tables: dict[str, pd.DataFrame]) -> list[str]:
    """a_reached, and a_what_it_rests_on for the Ethereum list."""
    if "a_reached" not in tables:
        return []
    text = ["\n## a) Reached by directed paths from the drained wallets\n\n",
            markdown_table(tables["a_reached"], COLUMNS_A)]
    rests_on = tables["a_what_it_rests_on"]
    if len(rests_on):
        text += ["\n### What the answer rests on (binance_joined, by direction, Ethereum list)\n\n",
                 markdown_table(rests_on[rests_on["list"] == "ethereum"], COLUMNS_A_RESTS_ON)]
    return text


def section_b(tables: dict[str, pd.DataFrame]) -> list[str]:
    """The waits (all hops, then by hop), where activity stops (all hops), new targets (transfers)."""
    if "b_first_transfer" not in tables:
        return []
    waits, stops = tables["b_first_transfer"], tables["b_where_activity_stops"]
    targets = tables["b_new_or_known_targets"]
    return ["\n## b) How long until an address first transfers funds onward\n\n",
            markdown_table(waits[(waits.hop == "all")], COLUMNS_B_WAITS), "\n### By hop (all followed wallets)\n\n",
            markdown_table(waits[(waits.group == "all") & (waits.hop != "all")], COLUMNS_B_WAITS),
            "\n## b) Where activity stops by the end of the window\n\n", markdown_table(stops[stops.hop == "all"]),
            "\n## b) Do later transfers go to addresses first observed in the trace?\n\n",
            markdown_table(targets[targets.level == "transfers"].drop(columns="level"))]


def section_c(tables: dict[str, pd.DataFrame]) -> list[str]:
    """Each Binance network next to Bybit (R, r, pairs, pair_share), then every network by depth against G_rnd (R, r,
    pairs; without min, max and the counts of draws), then the joined network without its small links."""
    if "c_two_networks" not in tables:
        return []
    pairs, against_grnd = tables["c_two_networks"], tables["c_against_grnd"]
    text = []
    for binance in pairs.binance_network.unique():
        rows = pairs[(pairs.binance_network == binance) & pairs.measure.isin(["R", "r", "pairs", "pair_share"])]
        text += [f"\n## c) {binance} and bybit against G_rnd, at the same depth k\n\n",
                 markdown_table(rows, COLUMNS_C_PAIRS)]
    grnd = against_grnd[against_grnd.version == "G_rnd"].drop(
        columns=["version", "min", "max", "draws_at_or_above", "draws_at_or_below"])
    text += ["\n## c) Every network by depth k (G_rnd)\n\n",
             markdown_table(grnd[grnd.measure.isin(["R", "r", "pairs"])])]
    if "c_without_small_links" in tables:
        rows = tables["c_without_small_links"]
        text += [f"\n## c) {rows.network.iloc[0]} by depth k, only links of at least min_link_usd (G_rnd)\n\n",
                 markdown_table(rows[rows.measure.isin(["R", "r", "pairs"])], COLUMNS_C_WITHOUT_SMALL_LINKS)]
    return text


def section_x(tables: dict[str, pd.DataFrame]) -> list[str]:
    """The review queue."""
    if "x_review_queue" not in tables:
        return []
    return ["\n## Extension: later activity a review queue fixed at T_0 could cover\n\n",
            markdown_table(tables["x_review_queue"], COLUMNS_X)]


def markdown_table(table: pd.DataFrame, columns: list[str] | None = None) -> str:
    """A Markdown table of these columns (default: all), every value formatted by cell()."""
    table = table[columns] if columns else table
    head = "| " + " | ".join(table.columns) + " |\n|" + "---|" * len(table.columns) + "\n"
    return head + "".join("| " + " | ".join(cell(value, column) for column, value in zip(table.columns, row)) + " |\n"
                          for row in table.itertuples(index=False))


def cell(value: object, column: str) -> str:
    """A value as text: shares in percent, USD in millions, the measures of c) with 3 decimals below 100, other
    floats with 1 decimal, integers with thousands separators, empty for nan."""
    if isinstance(value, (float, np.floating)):
        if np.isnan(value):
            return ""
        if column.startswith("share") or column == "pair_share":
            return f"{value:.1%}"
        if column.endswith("usd"):
            return f"{value / 1e6:,.1f} m"
        if column in THREE_DECIMALS:
            return f"{value:,.3f}" if abs(value) < 100 else f"{value:,.1f}"
        return f"{value:,.1f}"
    if isinstance(value, (int, np.integer)):
        return f"{value:,}"
    return str(value)


def write_run_info(path: Path, run: str, parts: list[str], seed: int, draws: int, exchanges_per_link: int,
                   seconds: int, missing: list[str], networks: dict[str, Network]) -> None:
    """The settings, the time and commit of the run, the package versions, and per network its snapshot, N, L, the
    number of followed wallets and the window."""
    info = {"run": run, "parts": parts, "seed": seed, "grnd_draws": draws, "exchanges_per_link": exchanges_per_link,
            "written_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "seconds": seconds,
            "git_commit_before_this_run": git_commit(path.parent), "missing_snapshots": missing,
            "versions": {"python": sys.version.split()[0], "networkx": nx.__version__, "numpy": np.__version__,
                         "pandas": pd.__version__, "scipy": scipy.__version__},
            "networks": {name: network_info(network) for name, network in networks.items()}}
    path.write_text(json.dumps(info, indent=2) + "\n")


def network_info(network: Network) -> dict:
    """Snapshot, N, L, followed wallets and window of one network."""
    return {"snapshot": f"{network.case}/{network.folder}", "N": len(network.nodes), "L": len(network.links),
            "followed_wallets": int(network.nodes.followed.sum()), "window_start": str(network.start),
            "window_end": str(network.end)}


def git_commit(folder: Path) -> str:
    """The short hash of the commit checked out in the repository of this folder; empty outside a repository or
    without git."""
    try:
        done = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=folder, capture_output=True, text=True)
    except FileNotFoundError:
        return ""
    return done.stdout.strip()
