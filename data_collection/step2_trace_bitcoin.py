"""Step 2 for Bitcoin: follow the stolen bitcoins from the seeds, output by output.

Usage:  python step2_trace_bitcoin.py binance              (full window from config)
        python step2_trace_bitcoin.py binance --days 6     (first 6 days only)
        python step2_trace_bitcoin.py binance --tag fbi    (writes bitcoin_until_<end>_fbi)
        python step2_trace_bitcoin.py bybit --start-from until_2025-03-23T14/thorchain_payouts.csv --tag thorchain
                                                           (start from given outputs instead of the seeds)

Needs data/<case>/seeds.csv from step 1 (its Bitcoin rows). Downloads come from the free Bitcoin API in
config.BITCOIN_API (fallback config.BITCOIN_API_FALLBACK) and are cached in <snapshot>/cache/, so an interrupted run continues where it
stopped. If the window has not ended yet, the run stops at the current hour and is marked as a PREVIEW.

How the money is followed:
  A Bitcoin transaction spends whole outputs of earlier transactions (its inputs) and creates outputs of its
  own. The API tells for every output which later transaction spent it, so the tracer follows the stolen coins
  themselves instead of whole address histories.
  - Start: every output paid to an attacker seed inside the window counts as fully stolen.
    With --start-from <csv> (path inside data/<case>/; columns txid, vout, optional source_label) the start
    is those outputs instead, for example THORChain's payouts of swaps from Ethereum (link_thorchain.py).
    Their addresses count as traced, not as seeds; the addresses that paid them get role exit, exit type
    bridge and the label from source_label (THORChain-style memo if one of them also received stolen value in an
    exit output), unless the seed files give them a role. Transactions already downloaded by link_thorchain.py (in
    <folder of the csv>/cache/thorchain/btc_tx/) are read from there.
  - Stolen share: when a transaction spends stolen and other inputs, each output gets the stolen
    share of the inputs:  stolen_o = value_o * (stolen input value) / (total input value).
    The shares are computed in time order over all downloaded transactions, so coins that meet
    again later (in the same block, too) are added up correctly.
  - Edges: input address a -> output address b carries value_b * (stolen value of a's inputs) / (total input value).
    An address paying itself (change) gives no edge. Hop 0 = the transactions that paid a seed.
  - Followed: an output with a stolen value of at least MIN_USD_TO_EXPAND, spent inside the window,
    at an address that is not an exit.
  - Exits, not followed: CoinJoin-like spending transactions (they become one node "coinjoin:<txid>"),
    busy addresses (more than BUSY_TRANSACTIONS transactions in total: exchanges and services) and
    the receiving address of a transaction with a THORChain-style memo (a bridge).
  - Held: stolen outputs that were not spent before the end of the window.

Writes into data/<case>/bitcoin_until_<end>/:
  transfers.csv     the columns of step 2 plus chain, change and memo; read it with
                    python step3_build_network.py <case> --snapshot bitcoin_until_<end>
  addresses.csv     every address with role, exit type, hop, received and held BTC
  outputs.csv       every stolen output: value, stolen value, when created and spent, state
  clusters.csv      addresses spent together in one transaction (common-input rule: probably one owner)
  bridge_memos.csv  transactions with a THORChain-style memo, with the asset and address on the other chain
  run_info.json     settings, time of the run, counts and API calls
"""
import argparse
from collections.abc import Sequence

from collect import config
from collect.api.bitcoin import BitcoinApis
from collect.folders import Folders
from collect.trace import bitcoin


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("case", choices=list(config.CASES))
    parser.add_argument("--days", type=float, help="window length in days (default: from config)")
    parser.add_argument("--tag", default="",
                        help="suffix of the snapshot folder: --tag fbi writes bitcoin_until_<end>_fbi")
    parser.add_argument("--start-from",
                        help="csv inside data/<case>/ with txid, vout of the start outputs (instead of the seeds)")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    bitcoin.run(args, BitcoinApis(), Folders.of_code())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
