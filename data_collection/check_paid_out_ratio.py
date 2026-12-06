"""How much more a followed wallet paid out than it received through the trail.

The tracer follows a wallet's payments from the moment it first received traced money, whatever their source. A wallet
that received little from the trail but paid out much more moves money that did not come through the trail. For every
followed traced wallet: ratio = USD paid out / USD received from the trail (both inside the window, fixed prices).
The payments from the end of the first 6 days on (binance.LATE_FROM, 4 Nov 2026 20:00 UTC) are counted apart.

Reads transfers.csv and addresses.csv of each snapshot folder named. Writes nothing: prints counts only, no addresses.
No API calls.

Usage (from data_collection/): python check_paid_out_ratio.py <snapshot folder of data/binance/> ...
                               python check_paid_out_ratio.py --case bybit <snapshot folder of data/bybit/> ...
"""
import argparse
from collections.abc import Sequence

from collect.binance import CASE
from collect.checks import paid_out_ratio
from collect.folders import Folders


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folders", nargs="*", help="snapshot folders inside data/<case>/")
    parser.add_argument("--case", default=CASE, help=f"the case whose snapshot folders are named (default {CASE})")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    paid_out_ratio.run(args, Folders.of_code())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
