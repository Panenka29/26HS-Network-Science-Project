"""Record what the seeds and the biggest traced wallets hold right now, to see over time when parked money moves.

Usage:  python watch_holdings.py binance      (run it every few days; each run adds one row per address)

Watched: the case's attacker seeds on Ethereum and Bitcoin (data/<case>/seeds.csv) plus the traced
wallets that received at least USD 1 million in the newest Ethereum snapshot (until_*) and in the newest
Bitcoin snapshot (bitcoin_until_*), plus the plain addresses that received at least MIN_ETH_RECEIVER from a watched
address that moved, if the case folder holds such lists of moved ETH (data/<case>/moved_after_*.csv, one row per
transfer). Ethereum balances come from the free Blockscout API (2 calls per address), Bitcoin balances from the free
Bitcoin APIs of collect/api/bitcoin.py (1 call). Only ETH, BTC and the tokens in tokens.csv count; spam tokens are
ignored.

Appends to data/<case>/holdings_log.csv and prints the biggest holders and every address whose
holdings changed since the previous check. The log is itself data: it shows when the money moved.

Each row is written as soon as its address is read, so a stopped run keeps what it has. An address that gets no
answer is skipped, asked again after the others, and if it still fails it is listed as NOT CHECKED and has no row
in this run. compare_holdings.py compares only addresses that both runs contain.
"""
import argparse
from collections.abc import Sequence

from collect import config
from collect.api.bitcoin import BitcoinApis
from collect.api.blockscout import Blockscout
from collect.folders import Folders
from collect.holdings import ethereum_bitcoin


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("case", choices=list(config.CASES))
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    ethereum_bitcoin.run(args, Blockscout(), BitcoinApis(), Folders.of_code())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
