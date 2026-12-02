"""Compare two runs of holdings_log.csv on the addresses both runs contain.

Reads data/<case>/holdings_log.csv (written by watch_holdings.py) and the FBI's list (--fbi-list, a seed file inside
the code folder; default the FBI's Binance list). For Ethereum and Bitcoin: what the addresses in both runs held,
how many hold less or more, and the addresses on the FBI's list counted apart. Writes nothing: prints counts only, no
addresses. No API calls.

Usage: python compare_holdings.py binance                      (the newest run against the one before)
       python compare_holdings.py binance --old 2026-11-09T14:14
"""
import argparse
from collections.abc import Sequence

from collect.binance import FBI_LIST
from collect.folders import Folders
from collect.holdings import compare


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("case")
    parser.add_argument("--old", help="start of the time stamp of the older run (default: the run before the newest)")
    parser.add_argument("--fbi-list", default=f"seeds/{FBI_LIST}",
                        help=f"seed file inside data_collection/ whose addresses are counted apart "
                             f"(default seeds/{FBI_LIST})")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    compare.run(args, Folders.of_code())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
