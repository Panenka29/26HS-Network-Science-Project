"""The values that are specific to the Binance case (config.CASES["binance"]). The scripts and modules that work on this
case only, or take it as their default, read them here: the case and the start of its window, the FBI's list, the
snapshots read when none is named, the time from which transfers count as late, Elliptic's list, and two addresses
that tokens taken back out of the trail went to. No file is read or written here.

A script that works on this case only refuses another case (refuse_other_case): find_recoveries.py,
trace_from_addresses.py --summary and watch_holdings_tron.py.
"""
from pathlib import Path

from collect import config

CASE = "binance"
START = config.CASES[CASE]["start"]     # the start of the window of the case, 29 Oct 2026 20:00 UTC

# ---------- the FBI's list ----------

FBI_LIST_DATE = "2026-10-31"                    # the date of the FBI's alert
# the addresses of the alert as a seed file in seeds/ (written by step 0): the second seed file of the case
FBI_LIST = Path(config.CASES[CASE]["seed_files"][1]).name
FBI_ALERT = "https://www.fbi.gov/investigate/cyber/alerts/2026/north-korea-responsible-for-6-billion-binance-attack"
FBI_LIST_SIZE = {"ethereum": 608, "bitcoin": 19, "solana": 1}     # the addresses per chain the alert is reported to list

# ---------- snapshots read when none is named (folders in data/binance/) ----------

ETHEREUM_6_DAYS = "until_2026-11-04T20_fbi"             # Ethereum, the first 6 days, from the FBI's addresses
ETHEREUM_14_DAYS = "until_2026-11-12T20_fbi_theft"      # Ethereum, the first 14 days, from the seeds and the theft
TRON_14_DAYS_5_HOPS = "tron_until_2026-11-12T20_hops5"                 # Tron, the first 14 days, 5 hops
TRON_14_DAYS_7_HOPS = "tron_until_2026-11-12T20_hops7_cap2000"         # Tron, the first 14 days, 7 hops, cap 2,000

# A time counts as late from this moment on, the moment itself included, in every step that counts late transfers or
# late activity apart: the end of the first 6 days (ETHEREUM_6_DAYS)
LATE_FROM = "2026-11-04T20:00:00Z"

# Elliptic's list of the addresses of the case, one per line: an optional local file in external/ next to the code,
# not part of the repository
ELLIPTIC_LIST = "elliptic_binance_blocklist_2026-11-12.csv"

# ---------- two addresses on Ethereum ----------

# Where tokens taken back out of the trail went (find_recoveries.py). Their labels are our reading of the public
# transfers of the two addresses, not entries of a label list.
COLLECTOR = "0xd45e232819045d9d34fd107d19b594170515580e"     # 0xd45e..., most likely Binance's collection address
HOT_WALLET = "0x690c3eebf6ee237f00fc96f9766282f096c191cc"    # 0x690c3e..., where 0xd45e... paid the tokens on to


def refuse_other_case(case: str, script: str) -> None:
    """Stops `script` (a script, or one of its options, made for this case only) when it is given another case."""
    if case != CASE:
        raise SystemExit(f"{script} works on the case {CASE} only, not on {case}")
