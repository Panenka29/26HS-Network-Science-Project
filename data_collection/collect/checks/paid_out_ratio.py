"""How much more a followed wallet paid out than it received through the trail (check_paid_out_ratio.py): for every
followed traced wallet of a snapshot, USD paid out / USD received from the trail, both inside the window at the fixed
prices. Prints counts only, no addresses. The payments from binance.LATE_FROM on are counted apart, for any case.

Reads transfers.csv and addresses.csv of each snapshot folder named; writes nothing. check_paid_out_ratio.py calls
run(args, folders).
"""
from __future__ import annotations

import argparse

import numpy as np
import pandas as pd

from collect.binance import LATE_FROM
from collect.folders import Folders

CUT = pd.Timestamp(LATE_FROM)      # payments from this time on are counted as "after 4 Nov"


def run(args: argparse.Namespace, folders: Folders) -> None:
    """check_paid_out_ratio.py with its parsed options: one paragraph per snapshot folder of the case."""
    for snapshot in args.folders:
        folder = folders.case(args.case) / snapshot
        transfers = pd.read_csv(folder / "transfers.csv", low_memory=False)
        transfers["time"] = pd.to_datetime(transfers["timestamp"], utc=True)
        addresses = (pd.read_csv(folder / "addresses.csv", low_memory=False).drop_duplicates("address")
                     .set_index("address"))
        followed = addresses.index[(addresses["role"] == "traced") & (addresses["expanded"].astype(str) == "True")]
        received = transfers[transfers["dst"].isin(followed)].groupby("dst")["usd"].sum().reindex(followed).fillna(0)
        paid = transfers[transfers["src"].isin(followed)].groupby("src")["usd"].sum().reindex(followed).fillna(0)
        late = (transfers[(transfers["src"].isin(followed)) & (transfers["time"] >= CUT)].groupby("src")["usd"].sum()
                .reindex(followed).fillna(0))
        ratio = paid / received.replace(0, np.nan)
        print(f"\n{snapshot}: {len(followed):,} followed traced wallets; USD paid out {paid.sum() / 1e6:,.1f} m, "
              f"received from the trail {received.sum() / 1e6:,.1f} m")
        for factor in (2, 10, 100):
            selected = ratio >= factor
            print(f"  paid out at least {factor} times what they received from the trail: {int(selected.sum()):,} "
                  f"wallets, USD {(paid[selected] - received[selected]).sum() / 1e6:,.1f} m more than received; "
                  f"of it after 4 Nov USD {late[selected].sum() / 1e6:,.1f} m")
        print(f"  USD paid after 4 Nov by all followed wallets: {late.sum() / 1e6:,.2f} m; by those with a ratio of 10 "
              f"or more: {late[ratio >= 10].sum() / 1e6:,.2f} m")
