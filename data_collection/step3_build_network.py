"""Step 3: build the network of one snapshot from its transfers and print a first summary.

Usage:  python step3_build_network.py binance                      (the newest until_* snapshot of the case)
        python step3_build_network.py binance --snapshot until_2026-11-04T20
        python step3_build_network.py binance --snapshot tron_until_<end>_<tag>     (a Tron or Bitcoin snapshot)
Options: --until 2026-11-01   use only transfers before this time (replay the hack day by day)
         --wallets-only       keep only seeds and traced wallets (drop exchanges, contracts, victims, funders)
         --no-via             drop the links found through contracts (kind via_..., config.FOLLOW_THROUGH_CONTRACTS)
         --keep-vaults        keep THORChain vaults as step 2 classified them (see below)

Reads transfers.csv and addresses.csv of the snapshot (Ethereum, Tron or Bitcoin), freezes.csv of the case (the
addresses that Tether or Circle froze) and the thorchain_vaults.csv of every snapshot. No API calls.

Network: a node is an address; a directed link i -> j means i paid j at least once; the weight is the summed USD
value at the fixed prices; each link also carries the number of transfers, the first and last time, and the assets.
Each node carries its role, exit type, label and hop, the issuers that froze it, deposit_like (a traced wallet that
pays only exchanges), k_in, k_out, s_in and s_out. Writes into the snapshot folder:
  network_edges.csv, network_nodes.csv, network.graphml (for networkx, Gephi or Cytoscape)
Files of an option run get a suffix, e.g. network_wallets-only_edges.csv. Prints N, L, the components and the largest
nodes by strength, degree, PageRank and betweenness, and the USD paid into exits.

THORChain vaults (the addresses in any thorchain_vaults.csv, from link_thorchain.py) count as exits of type bridge,
and their own transfers (THORChain's payouts to other users) are dropped. The routers in config.THORCHAIN_ROUTERS
count as bridges too, whatever type step 2 gave them by their name. A snapshot traced before link_thorchain.py found
its vaults holds them as traced wallets; --keep-vaults builds the network as step 2 wrote it.
"""
import argparse
from collections.abc import Sequence

from collect.folders import Folders
from collect.network import build


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("case")
    parser.add_argument("--snapshot", help="folder name inside data/<case>/, default: the newest")
    parser.add_argument("--until", help="only transfers before this time, e.g. 2026-11-01 or 2026-10-30T06")
    parser.add_argument("--wallets-only", action="store_true")
    parser.add_argument("--no-via", action="store_true")
    parser.add_argument("--keep-vaults", action="store_true")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    build.run(args, Folders.of_code())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
