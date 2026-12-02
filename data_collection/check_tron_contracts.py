"""What are the contracts where the Tron trace stops?

Reads the Tron snapshot (default: the newest tron_until_* of the case): run_info.json for its window, addresses.csv for
its exits and roles, network_nodes.csv (step 3) for what the trail paid each contract, and Dune's list of Tron exchange
wallets (data/labels/tron_exchanges.csv). For every exit of type `contract`, four TronGrid reads (cached in
<snapshot>/cache/contract_details/):
  the contract   POST wallet/getcontract                                   name, creator (origin_address), code_hash,
                                                                           the transaction that created it
  the account    GET  v1/accounts/{a}                                      TRX and USDT held now; the account name
                                                                           "CreatedByContract" marks a contract that
                                                                           another contract created
  USDT paid out  GET  v1/accounts/{a}/transactions/trc20?only_from=true    inside the snapshot's window
  TRX paid out   GET  v1/accounts/{a}/internal-transactions                inside the window, rows sent by the contract

Each receiver gets one class, first match wins: seed, traced, exit or another role of the snapshot; exchange (Dune's
Tron list); else `outside the snapshot`. With --blocklist (a local text file of addresses, one per line, that is not
part of this folder) the output also says which addresses are on that list.

Then, for every address that at least COLLECTOR_MIN_CONTRACTS of these contracts paid most of their money to (a
"collector"): its account, and the USDT it received and paid inside the window (two paged reads, cached).

Writes <snapshot>/contract_exits.csv (one row per contract) and contract_exits_info.json, and prints counts.

  python check_tron_contracts.py binance
  python check_tron_contracts.py binance --blocklist <list of addresses>
  python check_tron_contracts.py binance --limit 3      # test: prints, writes nothing
"""
import argparse
from collections.abc import Sequence

from collect import config
from collect.api.trongrid import TronGrid
from collect.checks import tron_contracts
from collect.folders import Folders


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("case", choices=list(config.CASES))
    parser.add_argument("--snapshot", help="Tron snapshot folder (default: the newest tron_until_*)")
    parser.add_argument("--blocklist", help="text file with one address per line; adds the column on_blocklist")
    parser.add_argument("--limit", type=int, help="test: only the first N contracts, prints and writes nothing")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    tron_contracts.run(args, TronGrid(), Folders.of_code())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
