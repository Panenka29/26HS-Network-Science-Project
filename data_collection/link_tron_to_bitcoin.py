"""Link THORChain swaps from Tron into Bitcoin: each swap deposit on Tron to its payout on Bitcoin.

Usage:  python link_tron_to_bitcoin.py binance --snapshot tron_until_2026-11-12T20_hops5
        python link_tron_to_bitcoin.py binance --snapshot tron_until_2026-11-12T20_hops5 --limit 5
                                                    (test: the first 5 swaps; prints, writes nothing)

Input: <snapshot>/bridge_memos.csv of a Tron snapshot (step2_trace_tron.py): one row per transfer into a THORChain
vault, with its note, the memo. A memo such as =:b:bc1q...:576955062/0/2201:sto:0 asks THORChain to swap the
deposit into BTC.BTC (short code b) and pay that Bitcoin address. THORChain's payout on Bitcoin has an OP_RETURN
output OUT:<deposit hash>; for a deposit made on Tron the hash is the Tron transaction id. So each link is an exact
match on the two chains, not a guess by amount or time.

For each payout address the script reads its Bitcoin transactions, newest first, back to one hour before its first
deposit (Linker.payout_history in collect/thorchain/linker.py: config.BITCOIN_API, fallback
config.BITCOIN_API_FALLBACK; cached in <snapshot>/cache/thorchain/btc/, the full payout transactions in
<snapshot>/cache/thorchain/btc_tx/, where step2_trace_bitcoin.py --start-from reads them). A transaction whose memo is OUT:<hash of a deposit to that address>
pays that deposit; several such transactions for one deposit are added up. The amount is what the outputs to the
payout address carry. No Tron API is called: a refund is a vault's transfer back to the sender on Tron (memo
REFUND:<hash>), so refunds are not looked for here.

Writes into data/<case>/<snapshot>/:
  tron_to_bitcoin_links.csv          one row per swap into Bitcoin: deposit, memo, payout address, status, payouts,
                                     BTC paid, delay from the deposit to the first payout
  tron_to_bitcoin_payouts.csv        one row per Bitcoin output paid by a matched payout (txid, vout, ...,
                                     source_label), the start of a Bitcoin trace:
                                     python step2_trace_bitcoin.py <case> --days 14 --start-from <snapshot>/tron_to_bitcoin_payouts.csv --tag tron_swaps
  tron_to_bitcoin_payouts_late.csv   the same, only for the swaps made at or after --late-after
  tron_to_bitcoin_info.json          time of the run, API calls, counts by status and group, settings
Status of a swap: linked, no_payout_found (no OUT: memo for it in the address's history; a refund on Tron is
possible and not checked), payout_history_incomplete (config.MAX_PAGES reached), not_a_bitcoin_address,
stays_on_thorchain (synth, trade or secured asset).
Group of a swap: early (before --late-after) or late.
"""
import argparse
from collections.abc import Sequence

from collect import config
from collect.api.bitcoin import BitcoinApis
from collect.api.blockscout import Blockscout
from collect.binance import LATE_FROM
from collect.folders import Folders
from collect.thorchain import tron_to_bitcoin


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("case", choices=list(config.CASES))
    parser.add_argument("--snapshot", required=True,
                        help="a Tron snapshot folder inside data/<case>/, with bridge_memos.csv")
    parser.add_argument("--late-after", default=LATE_FROM,
                        help="swaps at or after this time form the group 'late' "
                             "(default: the end of the 6-day window)")
    parser.add_argument("--limit", type=int, help="test: the first N swaps; prints, writes nothing")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    tron_to_bitcoin.run(args, Blockscout(), BitcoinApis(), Folders.of_code())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
