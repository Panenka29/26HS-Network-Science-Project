"""Token transfers out of wallets on our trail, and who made each one: the wallet itself, another party, or a mint.
Also everything that reached 0xd45e... (most likely Binance's collection address) since the window start.

Candidates (one row each in recoveries.csv, column `source`):
  transfers.csv        every token transfer in transfers.csv whose src is a seed or a traced wallet (listed tokens only,
                       because step 2 keeps only tokens in tokens.csv), plus every transfer into 0xd45e... or 0x690c3e...
  cache, not listed    every token transfer out of the same wallets in step 2's download cache
                       (<snapshot>/cache/<address>_from.json.gz) whose token is not in tokens.csv
  0xd45e (Blockscout)  the ERC-20 transfers of 0xd45e... in and out since the window start, from up to --pages pages of
                       addresses/{a}/token-transfers (newest first; also after the window end, see column in_window)

Who sent each transaction (columns tx_sender, called, method):
  1. the seeds' own transactions in step 2's cache (<snapshot>/cache/<address>_sent.json.gz);
  2. the traced wallets' own transactions inside the window (addresses/{a}/transactions?filter=from, all pages),
     cached as <snapshot>/cache/recovery/<address>_sent.json.gz;
  3. every other transaction from transactions/{hash}, cached as <snapshot>/cache/recovery/tx/<hash>.json.gz.
  Lookups stop when --max-calls is reached; the rows left get mover "not looked up". A re-run reads the caches and
  continues.

Column `mover`:
  the holder itself         the transaction was sent by the address the tokens left
  the holder's contract     the transaction called that address (a multisig or delegated wallet executing its own
                            transfer, sent by an owner or a relayer)
  another party             neither
  mint                      the tokens came from the zero address
  not judged                the holder is a contract that is not a Safe (a pool or service: others move its tokens
                            in normal trades)

Column `kind` (the first rule that fits):
  minted                          a mint
  not judged, not looked up       as for `mover`
  returned after a take-back      the holder itself or the holder's contract, and the holder had received the same
                                  token in an earlier row of kind "taken back" (the second leg of a take-back)
  own transfer                    the holder itself or the holder's contract, the holder on our trail
  sent in from outside our trail  the holder itself or the holder's contract, the holder not on our trail, into
                                  0xd45e... or 0x690c3e...
  address poisoning (fake token)  another party, and the token has a look-alike symbol, or the transaction's sender or
                                  called contract also moved a look-alike token (unlisted tokens only)
  moved by a wallet of the trail  another party, the transaction sent by a seed, a traced wallet, an FBI-listed address
                                  or an address in the seed file
  taken back                      another party, and the transaction called the token contract itself or a Safe
  moved through a service         another party, and the called contract is named as a service (config.SERVICE_WORDS)
                                  or a transfer of the same transaction went to an exit of the snapshot (not a burn)
  other party, other              another party, none of the above
  Tokens that are not in tokens.csv are marked in `token_note` ("NOT LISTED"; "look-alike symbol" when the symbol
  copies a listed or well-known symbol or holds non-ASCII characters): fake tokens can show transfers out of any
  address.

`usd` uses the fixed prices of tokens.csv (empty for tokens not in it). `usd_blockscout_now` is amount times
Blockscout's current exchange rate (tokens/{address}, read once per token for the unlisted tokens of rows of kind taken
back, minted, returned after a take-back, sent in from outside our trail or not judged that start on our trail or end
at 0xd45e.../0x690c3e...; filled in for those rows and for every row of that token into or out of 0xd45e... or
0x690c3e...); it is not the fixed price. `src_tags` and `called_tags` are Blockscout's name and tags
(from the snapshot, the 0xd45e pages or the transaction). The summary also compares with the USDT and USDC frozen by
Tether and Circle (freezes.csv and the newest Ethereum run of holdings_log.csv; 1 token = 1 USD).

Reads the snapshot's run_info.json, transfers.csv, addresses.csv and step 2's cache/; the seed files of the case (the
FBI's list and the public reports); the addresses.csv of every other until_* snapshot of the case, for the roles the
summary shows; and freezes.csv and holdings_log.csv of the case folder. Works on the case binance only (the two
addresses and the FBI's list are those of collect/binance.py) and refuses another case.

Writes recoveries.csv and recoveries_info.json into the snapshot folder and prints a summary. recoveries_info.json
keeps the list of earlier runs (runs) and adds this one.

  python find_recoveries.py binance                                   # snapshot until_2026-11-12T20_fbi_theft
  python find_recoveries.py binance --max-calls 1500 --pages 2 --refresh
"""
import argparse
from collections.abc import Sequence

from collect.api.blockscout import Blockscout
from collect.binance import ETHEREUM_14_DAYS
from collect.checks import recoveries
from collect.folders import Folders


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("case")
    parser.add_argument("--snapshot", default=ETHEREUM_14_DAYS,
                        help=f"folder under data/<case>/ (default {ETHEREUM_14_DAYS})")
    parser.add_argument("--max-calls", type=int, default=1500,
                        help="Blockscout calls at most in this run (default 1500)")
    parser.add_argument("--pages", type=int, default=2, help="pages of 0xd45e's token transfers (50 each, default 2)")
    parser.add_argument("--refresh", action="store_true", help="read 0xd45e's token transfers again")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    recoveries.run(args, Blockscout(), Folders.of_code())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
