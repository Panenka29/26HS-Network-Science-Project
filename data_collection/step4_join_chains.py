"""Step 4: join the Binance traces of all chains into one network (Ethereum, Tron, Bitcoin and the swap links between them).

Usage (from data_collection/, with the repo's .venv; final_run.py calls it):
  python step4_join_chains.py --eth F --eth-swaps F --tron F --btc F --btc-swaps F --into-eth PATH --out F
                              [--to-btc F] [--btc-eth-swaps F]

Inputs (folder names inside data/binance/):
  --eth            Ethereum trace from the seeds (step 2 and 3)
  --eth-swaps      Ethereum trace from the swaps out of Tron, with thorchain_out_links.csv (trace_from_addresses.py)
  --tron           Tron trace, with bridge_memos.csv
  --btc            Bitcoin trace from the seeds
  --btc-swaps      Bitcoin trace from the swaps out of Tron
  --to-btc         Tron snapshot with tron_to_bitcoin_links.csv (link_tron_to_bitcoin.py); default: the --tron folder
  --btc-eth-swaps  optional: Bitcoin trace from the swaps out of Ethereum. With it, the links of
                   <--eth>/thorchain_links.csv (link_thorchain.py) are added: Ethereum sender -> Bitcoin payout address.
                   A folder without network files (no such swap in the window) is left out
  --into-eth       thorchain_into_eth.csv, path inside data/binance/ (swaps into the funders, first 6 days)
  --out            output folder
The window end is the end in the --eth snapshot's run_info.json.

How the network is put together:
  - one link per pair src -> dst; weight = summed USD at the fixed prices; first, last = first and last transfer;
  - a swap is one link with chain = thorchain, from the sender of the deposit to the recipient of the payout;
    the THORChain payouts themselves (out of a vault) are left out, because the swap link stands for them;
  - the columns chain (links, nodes), source (links) and hop_trace (nodes) say which trace or link file a row
    comes from, so any part can be filtered out again;
  - an address in two traces gets the first role of ROLE_ORDER and the hop of the first trace in the order of the
    inputs above (collect/network/join.py).

Reads only files of this repository. No downloads. Writes data/binance/<--out>/: joined_edges.csv, joined_nodes.csv,
joined.graphml, joined_info.json (inputs, rules, counts). Prints counts only, never an address.
"""
import argparse
from collections.abc import Sequence

from collect.folders import Folders
from collect.network import join


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ["--eth", "--eth-swaps", "--tron", "--btc", "--btc-swaps", "--into-eth", "--out"]:
        parser.add_argument(name, required=True)
    parser.add_argument("--to-btc")
    parser.add_argument("--btc-eth-swaps")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    join.run(args, Folders.of_code())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
