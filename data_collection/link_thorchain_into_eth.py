"""Link THORChain payouts into Ethereum back to their deposits on Bitcoin or Tron.

Usage:  python link_thorchain_into_eth.py binance                          (payouts into the funders of the FBI addresses)
        python link_thorchain_into_eth.py binance --snapshot until_2026-11-04T20_fbi --transfers funders_inflow.csv
        python link_thorchain_into_eth.py binance --limit 20               (test: the first 20 payouts; prints, writes nothing)
        python link_thorchain_into_eth.py bybit --from-bitcoin bitcoin_until_2025-03-23T14_thorchain_maya
                                     (the other way round: swaps from Bitcoin in bridge_memos.csv to their ETH payouts)

THORChain pays a swap into ETH from a vault through its router: the vault calls the router with the memo
OUT:<deposit hash>, and the router pays the ETH (an internal transfer). The deposit hash names the deposit on the
other chain: on Bitcoin a transaction whose OP_RETURN memo (e.g. =:e:0x...) names the ETH address that was paid,
on Tron a TRX or TRC-20 (e.g. USDT) transfer to a THORChain vault with the memo in its note. So each link is an
exact match. The hash is looked up on Bitcoin first (config.BITCOIN_API), then on Tron (config.TRON_API; the time
of a Tron deposit is when its sender signed it, within seconds of its block). A memo REFUND:<hash> instead pays
back a deposit made on Ethereum.

Input: the transfers from a router (config.THORCHAIN_ROUTERS) in a CSV of the snapshot folder; the receiver is
its column dst, or funder in funders_inflow.csv. Downloads are cached in <snapshot>/cache/thorchain_into_eth/.

Writes into data/<case>/<snapshot>/:
  thorchain_into_eth.csv        one row per payout: memo, deposit hash, the deposit (chain, senders, amount, asset, memo, time)
  thorchain_into_eth_info.json  time of the run, API calls, counts by status, settings
With --from-bitcoin the start is a Bitcoin snapshot's bridge_memos.csv (deposits into THORChain whose memo names an
Ethereum address): the payout is the transfer from a router into that address whose router call has the memo
OUT:<Bitcoin txid>. Writes thorchain_to_eth.csv into that Bitcoin snapshot (one row per deposit, with the role of
the Ethereum address in the case's newest until_* snapshot).
Status: from_bitcoin or from_tron (the deposit's memo names the paid address), from_bitcoin_other_address or
from_tron_other_address (found, but its memo names another address), deposit_not_found (another chain), refund,
no_memo.
"""
import argparse
from collections.abc import Sequence

from collect import config
from collect.api.bitcoin import BitcoinApis
from collect.api.blockscout import Blockscout
from collect.api.trongrid import TronGrid
from collect.folders import Folders
from collect.binance import ETHEREUM_6_DAYS
from collect.thorchain import into_ethereum


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("case", choices=list(config.CASES))
    parser.add_argument("--snapshot", default=ETHEREUM_6_DAYS)
    parser.add_argument("--transfers", default="funders_inflow.csv",
                        help="CSV in the snapshot folder with the router's payouts")
    parser.add_argument("--limit", type=int, help="test: the first N payouts; prints, writes nothing")
    parser.add_argument("--from-bitcoin",
                        help="a Bitcoin snapshot folder: link its swaps to ETH (bridge_memos.csv) to their payouts")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    into_ethereum.run(args, Blockscout(), BitcoinApis(), TronGrid(), Folders.of_code())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
