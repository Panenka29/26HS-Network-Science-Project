"""Link THORChain swaps from Ethereum to Bitcoin.

Usage:  python link_thorchain.py bybit                                  (newest until_* snapshot of the case)
        python link_thorchain.py bybit --snapshot until_2025-03-23T14
        python link_thorchain.py bybit --deposit 0xc4de71ed             (test one deposit: prints, writes nothing)
        python link_thorchain.py bybit --limit 30                       (test the first 30 deposits: prints, writes nothing)

A deposit into THORChain carries a memo, for example
    =:BTC.BTC:15btjCPN4UUwdeSTFTbhnFQJCZcvDHoAdp:0/10/0
which asks THORChain to swap the deposit into BTC and pay it to that address. On Ethereum a deposit is either a
call of a THORChain router (config.THORCHAIN_ROUTERS; the memo is a parameter of the call) or ETH sent straight
to a THORChain vault (the memo is the transaction's input data, as text). THORChain's payout on Bitcoin has an
OP_RETURN output "OUT:<deposit hash>"; a refund on Ethereum carries "REFUND:<deposit hash>" in the router call
that pays it. Both sides are on the chains, so every link is an exact match, not a guess by amount or time.

THORChain's vaults are plain addresses. They pay out other users' swaps by calling the router with memos such
as OUT:<hash>, REFUND:<hash> or MIGRATE:<height>. Such calls are not deposits: they are counted apart, and the
vaults are listed. A vault is an address named as the vault in a router deposit, or the sender of such a memo.

Reads the snapshot's run_info.json (its window), transfers.csv (the transfers into a router or a vault) and
addresses.csv (the roles of the vaults).

Steps (downloads are cached in <snapshot>/cache/thorchain/, so an interrupted run continues where it stopped):
  1. Memos (Blockscout): the own transactions of every address that sent money into a router or a vault, 50 per
     call, with their decoded call data and input text. A transfer not found there is read alone (its
     transaction, else the router's Deposit event).
  2. Payouts (Bitcoin API, config.BITCOIN_API): for each payout address on a followed chain (config.THORCHAIN_FOLLOW_CHAINS), its
     transactions back to its first deposit; one whose OP_RETURN is OUT:<deposit hash> pays that deposit.
     Several such transactions for one deposit are added up.
  3. Refunds (Blockscout): the depositors' incoming transfers from a router inside the window; the memo of the
     router call (REFUND:<deposit hash>) names the deposit. An OUT:<hash> memo there is a payout on Ethereum.

Writes into data/<case>/<snapshot>/:
  thorchain_links.csv     one row per deposit: memo, target, payout address, status, payouts, refunds
  thorchain_payouts.csv   one row per Bitcoin output paid by a matched payout, the start of a Bitcoin trace:
                          python step2_trace_bitcoin.py <case> --start-from <snapshot>/thorchain_payouts.csv --tag thorchain
  thorchain_vaults.csv    the vaults: how they were recognised, their role in the snapshot, what they sent
  thorchain_info.json     time of the run, API calls, counts by status, the vaults' own transfers, settings
Status of a deposit: linked, linked_and_refund, refunded, no_payout_found, payout_history_incomplete,
not_a_bitcoin_address (e.g. a THORName), target_not_followed, stays_on_thorchain (synth, trade or secured
asset), not_a_swap (another memo type), no_memo.
"""
import argparse
from collections.abc import Sequence

from collect import config
from collect.api.bitcoin import BitcoinApis
from collect.api.blockscout import Blockscout
from collect.folders import Folders
from collect.thorchain import eth_to_bitcoin


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("case", choices=list(config.CASES))
    parser.add_argument("--snapshot", help="folder inside data/<case>/, default: the newest until_*")
    parser.add_argument("--deposit",
                        help="test: one deposit (the start of its transaction hash); prints, writes nothing")
    parser.add_argument("--limit", type=int, help="test: the first N deposits; prints, writes nothing")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    eth_to_bitcoin.run(args, Blockscout(), BitcoinApis(), Folders.of_code())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
