"""Record what the attacker addresses and the biggest traced wallets on Tron hold right now, to see over time when money
moves. The Tron counterpart of watch_holdings.py (Ethereum and Bitcoin).

Usage:  python watch_holdings_tron.py binance              (run it every few days; each run adds one row per address)
        python watch_holdings_tron.py binance --list-only  (the groups and their sizes; no TronGrid calls)
        python watch_holdings_tron.py binance --summary    (the newest run in the log against the one before; no calls)
        python watch_holdings_tron.py binance --limit 3    (test: the first 3 addresses; prints, writes nothing)
        python watch_holdings_tron.py binance --snapshot tron_until_2026-11-12T20 --edge-snapshot tron_until_..._hops7

Watched, in three groups (an address that two groups name stays in the first of them):
  seed     the Tron attacker addresses of data/<case>/seeds.csv
  traced   traced wallets that received at least MIN_USD_TRACED through the trail (transfers with hop >= 1) in the main
           Tron snapshot (snapshots.newest_snapshot(case folder, "tron_until"), or --snapshot)
  edge     traced wallets of the deeper snapshot --edge-snapshot (binance.TRON_14_DAYS_7_HOPS) that were not followed
           (expanded False) and received at least MIN_USD_EDGE_GROUP through the trail
A higher MIN_USD_TRACED or MIN_USD_EDGE_GROUP gives a shorter list. If the list is longer than MAX_WATCHED, the script
stops before calling TronGrid.

One TronGrid call per address (v1/accounts/{address}, through TronGrid.pages of collect/api/trongrid.py: no key,
DELAY seconds between calls). From the answer: the TRX balance; the TRX staked (frozenV2) or being unstaked
(unfrozenV2); the USDT balance (the TRC-20 contract TRON_USDT, 6 decimals); and last_activity, the latest of the
account's fields latest_opration_time, latest_consume_time, latest_consume_free_time and
account_resource.latest_consume_time_for_energy.
Tron sets these when the account itself sends a transaction and uses bandwidth or energy for it; receiving money leaves
them unchanged. The fields can be one block (BLOCK_SECONDS) earlier than the block that holds the transaction; the check
of last_activity allows for that.
An account TronGrid does not know is logged with zeros and an empty last_activity.
USD = (TRX + TRX staked) * config.TRX_PRICE_USD + USDT * 1.

Freezes: for every address that holds at least 1 USDT, one more call asks Tether's USDT contract on Tron whether the
address is blacklisted (wallet/triggerconstantcontract, isBlackListed(address), read only). The answers are appended to
data/<case>/freezes_tron.csv. --freezes-only does this for the addresses of the newest run in the log, without reading
balances again.

Appends to data/<case>/holdings_log_tron.csv. Prints the totals per group, the biggest holders (addresses shortened to
10 characters), the addresses active from ACTIVE_AFTER on and after the end of the main snapshot's window (with their
last payment out and the USD they paid out from ACTIVE_AFTER on in the snapshots), a check of last_activity against
those payments, and every address that holds at least DROP_USD less than in the previous run of this script.
"""
import argparse
from collections.abc import Sequence

from collect import config
from collect.api.trongrid import TronGrid
from collect.binance import TRON_14_DAYS_7_HOPS
from collect.folders import Folders
from collect.holdings import tron


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("case", choices=list(config.CASES))
    parser.add_argument("--snapshot", help="main Tron snapshot folder (default: the newest tron_until_* of the case)")
    parser.add_argument("--edge-snapshot", default=TRON_14_DAYS_7_HOPS,
                        help=f"deeper Tron snapshot for the edge group (default {TRON_14_DAYS_7_HOPS})")
    parser.add_argument("--limit", type=int, help="test: check only the first N addresses; prints, writes nothing")
    parser.add_argument("--list-only", action="store_true", help="print the groups and stop; no TronGrid calls")
    parser.add_argument("--summary", action="store_true",
                        help="the newest run in the log against the one before; no calls")
    parser.add_argument("--freezes-only", action="store_true",
                        help="only the USDT freeze check, for the newest run in the log")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    tron.run(args, TronGrid(), Folders.of_code())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
