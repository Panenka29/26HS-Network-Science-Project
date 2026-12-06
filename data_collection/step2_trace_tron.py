"""Step 2 for Tron: follow the stolen TRX and USDT on Tron from the Tron seeds, hop by hop.

Usage:  python step2_trace_tron.py binance --days 6            (first 6 days, comparable to the other snapshots)
        python step2_trace_tron.py binance                     (full window from config; a PREVIEW until it has ended)
        python step2_trace_tron.py binance --days 6 --hops 1   (quick test)
        python step2_trace_tron.py binance --tag x             (writes tron_until_<end>_x)

Seeds: the Tron rows of data/<case>/seeds.csv (role attacker are followed; victim and exclude as on Ethereum).
Downloads come from TronGrid (config.TRON_API; no key, 1.2 s between calls) and are cached in <snapshot>/cache/:
  outgoing TRX    GET v1/accounts/{a}/transactions?only_from=true        (TransferContract, and TRX sent with a contract
                  call as TriggerSmartContract call_value; the note is kept as memo)
  outgoing USDT   GET v1/accounts/{a}/transactions/trc20?only_from=true  (contract USDT, events of type Transfer)
  for seeds also the incoming ones (hop 0: the theft on Tron, and who funded the seeds), including TRX that
                  contracts paid them (GET v1/accounts/{a}/internal-transactions?only_to=true, e.g. swap proceeds)
  contract or not POST wallet/getcontract                               (only for addresses that would be followed)
Rules, as on Ethereum: only TRX and USDT are followed; transfers below MIN_USD_EDGE are dust (TRX at TRX_PRICE_USD,
USDT at USD 1); a wallet's payments count only from the moment it first received traced money; a plain wallet that
received at least MIN_USD_TO_EXPAND in one hop is followed in the next hop, at most MAX_EXPAND_PER_HOP per hop, the
largest first. Exits, recorded but not followed:
  exchange  a wallet of an exchange in Dune's pinned list of Tron exchange wallets (config.TRON_EXCHANGE_LIST_URL)
  bridge    a THORChain vault (known from thorchain_into_eth.csv, or the receiver of a TRX transfer whose note is a
            THORChain swap memo; such memos also go to bridge_memos.csv)
  contract  a smart contract (exchanges' contracts, SunSwap, JustLend, ...), from wallet/getcontract
  busy      an address whose outgoing list inside the window is longer than TRON_MAX_PAGES pages (a service)
Writes into data/<case>/tron_until_<end>/ the files of step 2 (transfers.csv with chain = tron, addresses.csv,
run_info.json) and bridge_memos.csv, so that  python step3_build_network.py <case> --snapshot tron_until_<end>
builds its network.
"""
import argparse
from collections.abc import Sequence

from collect import config
from collect.api.trongrid import TronGrid
from collect.folders import Folders
from collect.trace import tron


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("case", choices=list(config.CASES))
    parser.add_argument("--hops", type=int, default=config.MAX_HOPS)
    parser.add_argument("--days", type=float, help="window length in days (default: from config)")
    parser.add_argument("--tag", default="", help="suffix of the snapshot folder: --tag x writes tron_until_<end>_x")
    parser.add_argument("--cap", type=int,
                        help="wallets followed per hop at most (default: config.MAX_EXPAND_PER_HOP); "
                             "use it only together with --tag")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    tron.run(args, TronGrid(), Folders.of_code())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
