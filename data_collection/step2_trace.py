"""Step 2: follow the stolen funds outward from the seeds and save every transfer on the way.

Usage:  python step2_trace.py binance                 (full window from config, default 3 hops)
        python step2_trace.py binance --hops 1        (quick test)
        python step2_trace.py binance --days 7        (first 7 days only)
        python step2_trace.py binance --tag fbi       (writes until_<end>_fbi, so runs with other seeds stay apart)

Needs data/<case>/seeds.csv from step 1. Also reads tokens.csv (the followed tokens and their fixed prices), Dune's
list of exchange wallets (data/labels/exchanges.csv, downloaded on first use) and the THORChain vaults that
link_thorchain.py found in any snapshot (thorchain_vaults.csv). Every download from Blockscout is cached in
<snapshot>/cache/, so an interrupted run continues where it stopped when you start it again with the same options.
If the window has not ended yet, the run stops at the current hour and is marked as a PREVIEW.

Hop 0 holds the seeds (and, with config.THEFT_RECIPIENTS, the plain wallets that received a victim's money in a
transaction sent by a seed). The rules of the walk are in collect/rules.py, its settings in collect/config.py.

Writes into data/<case>/<snapshot>/, where <snapshot> is "until_<end of window>":
  transfers.csv       every followed transfer, one row each (hop 0 = paid into a seed)
  addresses.csv       every address in transfers.csv with its role, hop and labels
  skipped_tokens.csv  tokens that were seen but not followed (not in tokens.csv): check the big ones
  run_info.json       settings, time of the run, counts and API calls
"""
import argparse
from collections.abc import Sequence

from collect import config
from collect.api.blockscout import Blockscout
from collect.folders import Folders
from collect.trace import ethereum


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("case", choices=list(config.CASES))
    parser.add_argument("--hops", type=int, default=config.MAX_HOPS)
    parser.add_argument("--days", type=float, help="window length in days (default: from config)")
    parser.add_argument("--tag", default="", help="suffix of the snapshot folder: --tag fbi writes until_<end>_fbi")
    parser.add_argument("--cap", type=int,
                        help="wallets followed per hop at most (default: config.MAX_EXPAND_PER_HOP); "
                             "use it only together with --tag")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    ethereum.run(args, Blockscout(), Folders.of_code())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
