"""One command for the tables of a), b), c) and the extension. Reads files of this repository only: no API calls.

Usage, from analysis/:
  python run_analysis.py                    every part on the 30-day networks (about 5 minutes)
  python run_analysis.py --run 14d          the 14-day networks
  python run_analysis.py --parts a b        only these parts (a, b, c, x)
  python run_analysis.py --draws 20         fewer draws of G_rnd, for a quick test

Reads the snapshots of data_collection/data/ (networks.py), the FBI lists of data_collection/seeds/, and two settings of
data_collection/collect/config.py: BTC_PRICE_USD (the value of a swap into Bitcoin from Ethereum) and
MIN_USD_TO_EXPAND (the USD a wallet must receive to be followed). Writes output/<run>/: one CSV per table, tables.md
(the main tables, when every part runs) and run_info.json (snapshots, N, L, versions, seed, number of draws). Every
run writes into output/<run>/, over the files there.
"""
from __future__ import annotations

import argparse
import importlib.util
import time
from collections.abc import Sequence

import pandas as pd

import part_a
import part_b
import part_c
import part_x
import report
import swaps
from networks import RUNS, Folders, Network, load_fbi_lists, load_moved_by_another_party, load_networks

PARTS = ("a", "b", "c", "x")
SEED = 26     # every random draw of c) and of the extension starts from it


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--run", default="30d", choices=list(RUNS), help="the networks: 30d (default) or 14d")
    parser.add_argument("--parts", nargs="+", default=list(PARTS), choices=list(PARTS), help="default: all four")
    parser.add_argument("--draws", type=int, default=100, help="draws of G_rnd per network, depth and node set")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    run(args, Folders.of_code())
    return 0


def run(args: argparse.Namespace, folders: Folders) -> None:
    """Loads the networks of the run, computes the tables of the parts asked for and writes them to output/<run>/."""
    started = time.time()
    btc_price_usd, min_usd_followed = collection_settings(folders)
    networks, missing = load_networks(folders, args.run)
    for snapshot in missing:
        print(f"not found, left out: {snapshot}", flush=True)
    out = folders.output / args.run
    out.mkdir(parents=True, exist_ok=True)
    tables = run_parts(args, folders, networks, btc_price_usd, min_usd_followed, started)
    report.write_csv_files(tables, out)
    if set(args.parts) == set(PARTS):
        report.write_tables_md(tables, out / "tables.md")
    report.write_run_info(out / "run_info.json", args.run, args.parts, SEED, args.draws, part_c.EXCHANGES_PER_LINK,
                          round(time.time() - started), missing, networks)
    print(f"wrote {len(tables)} tables to {out} in {time.time() - started:.0f} s")


def run_parts(args: argparse.Namespace, folders: Folders, networks: dict[str, Network], btc_price_usd: float,
              min_usd_followed: int, started: float) -> dict[str, pd.DataFrame]:
    """The tables of the parts asked for, in the order a, b, c, x."""
    tables = {}
    fbi = load_fbi_lists(folders) if {"a", "b"} & set(args.parts) else None
    if "a" in args.parts:
        joined = {name: swaps.joined_transfers(network, folders, btc_price_usd)
                  for name, network in networks.items() if name.startswith("binance_joined")}
        tables |= part_a.run(networks, fbi, joined)
        print(f"a done, {time.time() - started:.0f} s", flush=True)
    if "b" in args.parts:
        moved = load_moved_by_another_party(folders, args.run)
        tables |= part_b.run(networks, fbi, moved, min_usd_followed)
        print(f"b done, {time.time() - started:.0f} s", flush=True)
    if "c" in args.parts:
        tables |= part_c.run(networks, args.draws, SEED)
        print(f"c done, {time.time() - started:.0f} s", flush=True)
    if "x" in args.parts:
        tables |= part_x.run(networks, SEED)
        print(f"x done, {time.time() - started:.0f} s", flush=True)
    return tables


def collection_settings(folders: Folders) -> tuple[float, int]:
    """BTC_PRICE_USD and MIN_USD_TO_EXPAND of data_collection/collect/config.py, loaded from that file."""
    path = folders.root / "data_collection" / "collect" / "config.py"
    spec = importlib.util.spec_from_file_location("collection_config", path)
    config = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(config)
    return config.BTC_PRICE_USD, config.MIN_USD_TO_EXPAND


if __name__ == "__main__":
    raise SystemExit(main())
