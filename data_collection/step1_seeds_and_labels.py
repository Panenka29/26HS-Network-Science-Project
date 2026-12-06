"""Step 1: merge and check the seed addresses, and download the labels.

Usage:  python step1_seeds_and_labels.py binance        (or: bybit)
        add --no-freezes to skip the stablecoin freeze lookup
        python step1_seeds_and_labels.py binance --freezes-only   (only the freeze lookup; seeds.csv stays as it is)
Options for the freeze lookup: --days N (window length, default from config), --freezes-out <file name in data/<case>/>

What it does:
  - merges the seed files listed in config.CASES[case]["seed_files"] (missing optional files are skipped);
  - checks every Ethereum seed on-chain: contract or not, number of transactions, public labels,
    and, where a seed has an evidence transaction, whether that transaction really involves it;
  - downloads the exchange list (Dune Spellbook, pinned commit) into data/labels/exchanges.csv;
  - downloads every USDT and USDC freeze (blacklist event) in the case window into freezes.csv.
    Not every frozen address belongs to the hack: step 3 marks the ones that are in our network.

Writes data/<case>/seeds.csv and data/<case>/freezes.csv. About 2-3 API calls per seed.
"""
import argparse
from collections.abc import Sequence

from collect import config
from collect.api.blockscout import Blockscout
from collect.folders import Folders
from collect.seeds import merge


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("case", choices=list(config.CASES))
    parser.add_argument("--no-freezes", action="store_true", help="skip the USDT/USDC freeze lookup")
    parser.add_argument("--freezes-only", action="store_true",
                        help="only the freeze lookup: seeds.csv is neither checked nor written "
                             "(2 calls if nothing waits)")
    parser.add_argument("--days", type=float, help="window length in days for the freeze lookup (default: from config)")
    parser.add_argument("--freezes-out", default="freezes.csv",
                        help="file name inside data/<case>/ (default freezes.csv)")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    merge.run(args, Blockscout(), Folders.of_code())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
