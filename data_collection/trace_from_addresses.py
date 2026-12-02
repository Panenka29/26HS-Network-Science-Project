"""Step 2 from given Ethereum addresses: the payout addresses of THORChain swaps out of Tron.

Usage:  python trace_from_addresses.py binance --days 14 --tag tron_swaps --list-only   (the start list; no API calls)
        python trace_from_addresses.py binance --days 14 --tag tron_swaps --cache-from until_2026-11-12T20_fbi_theft
        python trace_from_addresses.py binance --days 14 --tag tron_swaps --summary     (numbers of the finished run;
                                                         one cached call per THORChain deposit of the trail, for its memo)
Options: --memos    a bridge_memos.csv inside data/<case>/ (default tron_until_2026-11-12T20_hops5/bridge_memos.csv)
         --not-in   a snapshot whose addresses are left out of the start list (default until_2026-11-12T20_fbi_theft)
         --hops     as in step 2 (default config.MAX_HOPS)
         --cache-from  a snapshot of the same window whose cache/ is copied before the first run (fewer API calls)
         --elliptic    for --summary: Elliptic's list of addresses, one per line, a local file that is not part of this
                       folder (default: external/<binance.ELLIPTIC_LIST>; without it the summary says file not found)
         --funders-back  for --summary: a funders_back.csv of the funders of the FBI's addresses, one row per funder
                       (default in until_2026-11-04T20_fbi; without it no payer of a seed is matched to a row)

Start list: the Ethereum destinations of the swap memos in --memos (asset code e or ETH.<asset>, a 0x address; the
refund part after "/" cut off, lower case) that are neither in <--not-in>/addresses.csv nor in seeds.csv.

The trace is step 2's Tracer (collect/trace/ethereum.py), started at the start list (Tracer.start_list_at_hop_0):
  hop 0   the start addresses' transfers from a THORChain router (config.THORCHAIN_ROUTERS) or vault
          (snapshots.load_vaults()) inside the window. A start address is followed from the first of these transfers,
          as step 2 follows a theft recipient, if it received at least MIN_USD_TO_EXPAND that way, rules.classify calls
          it a plain wallet (traced) and it is not busy (BUSY_TRANSACTIONS, BUSY_TOKEN_TRANSFERS).
  hop 1+  the walk and the rules of step 2. Seeds that the trail reaches keep the role seed and are not followed.
After the walk, each hop-0 transfer is linked to its deposit: THORChain's router call carries the memo
OUT:<deposit hash> (one Blockscout call per transaction, cached), and the hash is looked up in --memos.

Writes into data/<case>/until_<end>_<tag>/ (refuses a folder made by another script):
  transfers.csv, addresses.csv, skipped_tokens.csv   as step 2
  start_list.csv           one row per start address: its memos, what THORChain paid it, whether it was followed
  thorchain_out_links.csv  one row per hop-0 transfer: the router call's memo and the Tron deposit it names
  run_info.json            window, settings, the start list and its source files, counts and API calls
"""
import argparse
from collections.abc import Sequence

from collect import config
from collect.api.blockscout import Blockscout
from collect.binance import ELLIPTIC_LIST, ETHEREUM_6_DAYS, ETHEREUM_14_DAYS, TRON_14_DAYS_5_HOPS
from collect.folders import Folders
from collect.trace import start_list

DEFAULT_MEMOS = f"{TRON_14_DAYS_5_HOPS}/bridge_memos.csv"
ELLIPTIC = Folders.of_code().code / "external" / ELLIPTIC_LIST


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("case", choices=list(config.CASES))
    parser.add_argument("--tag", required=True,
                        help="suffix of the snapshot folder: --tag tron_swaps writes until_<end>_tron_swaps")
    parser.add_argument("--days", type=float, help="window length in days (default: from config)")
    parser.add_argument("--hops", type=int, default=config.MAX_HOPS)
    parser.add_argument("--memos", default=DEFAULT_MEMOS)
    parser.add_argument("--not-in", default=ETHEREUM_14_DAYS)
    parser.add_argument("--cache-from",
                        help="snapshot of the same window whose cache/ is copied first into a snapshot folder "
                             "without one")
    parser.add_argument("--list-only", action="store_true", help="print the start list; no API calls, writes nothing")
    parser.add_argument("--summary", action="store_true",
                        help="print the numbers of the finished run; API calls only for the memos of the trail's "
                             "THORChain deposits")
    parser.add_argument("--elliptic", default=str(ELLIPTIC))
    parser.add_argument("--funders-back", default=f"{ETHEREUM_6_DAYS}/funders_back.csv",
                        help="for --summary: funders_back.csv, one row per funder of the FBI's addresses, to compare "
                             "the payers of the seeds with")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    start_list.run(args, Blockscout(), Folders.of_code())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
