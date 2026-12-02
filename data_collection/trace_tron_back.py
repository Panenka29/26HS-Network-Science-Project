"""One step back on Tron from the addresses whose deposits THORChain paid out to the funders (thorchain_into_eth.csv).

Usage:  python trace_tron_back.py binance                  (two steps back: the depositors, then their other senders)
        python trace_tron_back.py binance --steps 4        (two more steps, only through wallets that look private)
        python trace_tron_back.py binance --snapshot until_2026-11-04T20_fbi
        python trace_tron_back.py binance --limit 5          (test: 5 depositors; prints, writes nothing)

For each Tron depositor in thorchain_into_eth.csv (deposit_chain tron) this script downloads the TRX and USDT it
received inside the snapshot's window, up to its last THORChain deposit, from TronGrid (config.TRON_API; no key,
1.2 s between calls). Every sender of that money gets one class:
  tron_seed     a Tron attacker address of seeds.csv
  tron_victim   a drained wallet on Tron (role victim in seeds.csv)
  thorchain_vault  a THORChain vault on Tron (it received the depositors' deposits, or it has the 20 bytes of an
                Ethereum vault in thorchain_into_eth.csv): its payments are THORChain payouts, never followed back
  depositor     another of these THORChain depositors
  sender        a sender of the first step (only in the second step)
  other         anyone else
The second step does the same for every "other" sender of the first step, up to its last payment to a depositor
(column level: 1 = into a depositor, 2 = into such a sender). From step 3 on, a sender is followed further back only
if the wallet it paid has at most config.TRON_MAX_SENDERS senders (more looks like a service, where money cannot be
followed with certainty) and it sent at least TRON_MIN_EXPAND_TRX TRX or TRON_MIN_EXPAND_USDT USDT into the step
before. An address read in an earlier step is not read again. Lists are read up to config.TRON_MAX_PAGES pages.
Only direct transfers count; nothing is matched by amount or time. Transfers below config.TRON_MIN_AMOUNT (TRX or
USDT) are dropped as dust: look-alike addresses send tiny amounts (address poisoning). Downloads are cached in
<snapshot>/cache/tron_back/.

Writes into data/<case>/<snapshot>/:
  tron_inflow.csv         one row per transfer into a depositor: sender, class, asset, amount, time, hash
  tron_inflow_info.json   time of the run, TronGrid calls, totals by class
"""
import argparse
from collections.abc import Sequence

from collect import config
from collect.api.trongrid import TronGrid
from collect.folders import Folders
from collect.binance import ETHEREUM_6_DAYS
from collect.trace import tron_back


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("case", choices=list(config.CASES))
    parser.add_argument("--snapshot", default=ETHEREUM_6_DAYS)
    parser.add_argument("--limit", type=int, help="test: the first N depositors; prints, writes nothing")
    parser.add_argument("--steps", type=int, default=2, help="steps back (default 2)")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    tron_back.run(args, TronGrid(), Folders.of_code())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
