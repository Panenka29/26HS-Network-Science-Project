"""Final run: rebuild every Binance dataset of one window with one command (from 29 Nov 2026: the final 30 days).

Usage (from data_collection/):
  python final_run.py                 the window of collect/config.py (30 days, ends 2026-11-28T20:00Z)
  python final_run.py --dry-run       print the commands, run nothing, write nothing
  python final_run.py --from-step 6   resume: steps 1 to 5 are not run again
  python final_run.py --days 14 --suffix rehearsal14 --swap-cache-from until_2026-11-12T20_tron_swaps
                                                      a rehearsal on the 14-day window; every tag gets _rehearsal14

Options:
  --days N            window length in days (default: collect/config.py). A window that has not ended is refused:
                      the tracers would write a PREVIEW named after the current hour.
  --suffix S          appended to every tag and to the joined folder (a rehearsal). With a suffix, the freeze lookup
                      writes freezes_S.csv instead of freezes.csv, and steps 10 and 11 (holdings) are skipped.
  --from-step K       start at step K. Every step resumes from its cache, so a step that stopped can be started again.
  --to-step K         stop after step K (--from-step 1 --to-step 1: only the freeze lookup)
  --swap-cache-from F the snapshot whose cache/ trace_from_addresses.py copies before step 6 (default: the Ethereum
                      snapshot of step 2, same window)
  --dry-run           print the commands only

Steps (E = <end of window>, S = _<suffix> or nothing):
   1 freezes      step1_seeds_and_labels.py --freezes-only                      -> freezes.csv (step 3 reads it)
   2 ethereum     step2_trace.py --hops 20 --tag fbi_theft (it stops at the hop where no wallet is left to follow);
                  step 3                                                        -> until_E_fbi_theftS
   3 tron         step2_trace_tron.py --hops 7 --cap 2000 --tag hops7_cap2000; step 3  -> tron_until_E_hops7_cap2000S
   4 bitcoin      step2_trace_bitcoin.py --tag fbi; step 3                      -> bitcoin_until_E_fbiS
   5 tron->btc    link_tron_to_bitcoin.py on the Tron snapshot; step2_trace_bitcoin.py --start-from its
                  tron_to_bitcoin_payouts.csv --tag tron_swaps; step 3          -> bitcoin_until_E_tron_swapsS
   6 tron->eth    trace_from_addresses.py --tag tron_swaps --memos <Tron>/bridge_memos.csv --not-in <Ethereum>
                  --cache-from <Ethereum>; step 3                               -> until_E_tron_swapsS
   7 eth->btc     link_thorchain.py on the Ethereum snapshot (the swaps into Bitcoin through THORChain); step 3 again
                  on the Ethereum snapshot, which then counts the vaults found as exits; step2_trace_bitcoin.py
                  --start-from its thorchain_payouts.csv --tag eth_swaps; step 3  -> bitcoin_until_E_eth_swapsS
                  (the Bitcoin trace is skipped when no swap was paid out in the window)
   8 checks       check_tron_contracts.py on the Tron snapshot; find_recoveries.py on the Ethereum snapshot
   9 joined       step4_join_chains.py with the snapshots above                 -> joined_until_ES
  10 holdings     watch_holdings.py; compare_holdings.py                        (skipped with --suffix)
  11 holdings     watch_holdings_tron.py --snapshot <Tron> --edge-snapshot <Tron> (skipped with --suffix)
  12 ratio        check_paid_out_ratio.py <Tron>                                (prints only)
  13 analysis     ../analysis/run_analysis.py --run 30d                         -> ../analysis/output/30d (only the
                  final 30-day run: skipped with --days or --suffix; the analysis is not part of this folder)

Before every command that calls TronGrid (the Tron trace, check_tron_contracts.py, watch_holdings_tron.py) the run waits
until no other TronGrid job runs (a python process whose command line names one of TRONGRID_JOBS in
collect/final_run/jobs.py; checked every 60 s), because TronGrid answers one job at a time. link_tron_to_bitcoin.py
reads the Tron hashes from bridge_memos.csv and calls only the Bitcoin API.

Every command runs as a process of its own in this folder, with the interpreter of a .venv two folders above the code
if there is one, else with the interpreter that runs final_run.py. A run that is not a dry run records the commit of
the code (git rev-parse) in its log.

Before it starts, the run checks every output folder of the steps it will run: a folder whose run_info.json (or
joined_info.json) was made with another tag, other hops, another cap or other inputs is never overwritten; the run
stops instead. A folder without run_info.json (an interrupted run, or a cache copied in) is used and resumed.

Writes data/binance/final_run_<E>[_<suffix>].log (one line per event, UTC times, calls, rows, N and L) and
data/binance/final_run_<E>[_<suffix>]_output.log (everything the commands printed). Both are appended to.
"""
import argparse
from collections.abc import Sequence

from collect.final_run import runner
from collect.final_run.plan import STEP_NAMES
from collect.folders import Folders


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--days", type=float, help="window length in days (default: collect/config.py)")
    parser.add_argument("--suffix", default="",
                        help="appended to every tag, e.g. rehearsal14; skips the holdings steps")
    parser.add_argument("--from-step", type=int, default=1, choices=sorted(STEP_NAMES), help="start at this step")
    parser.add_argument("--to-step", type=int, default=max(STEP_NAMES), choices=sorted(STEP_NAMES),
                        help="stop after this step (with --from-step: one step alone)")
    parser.add_argument("--swap-cache-from",
                        help="snapshot whose cache/ step 6 copies first (default: the Ethereum snapshot)")
    parser.add_argument("--dry-run", action="store_true", help="print the commands only")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return runner.run(args, Folders.of_code())


if __name__ == "__main__":
    raise SystemExit(main())
