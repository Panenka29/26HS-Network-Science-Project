"""Two runs of holdings_log.csv compared on the addresses both runs contain (compare_holdings.py). Prints counts
only, no addresses.

Reads data/<case>/holdings_log.csv and the FBI's list (--fbi-list); writes nothing. compare_holdings.py calls
run(args, folders).
"""
from __future__ import annotations

import argparse

import pandas as pd

from collect.folders import Folders


def run(args: argparse.Namespace, folders: Folders) -> None:
    """compare_holdings.py with its parsed options."""
    log = pd.read_csv(folders.case(args.case) / "holdings_log.csv")
    runs = sorted(log["checked_at"].unique())
    newest_run = runs[-1]
    older_run = next(run for run in runs if run.startswith(args.old)) if args.old else runs[-2]
    fbi = set(pd.read_csv(folders.code / args.fbi_list)["address"].str.lower())

    older = log[log["checked_at"] == older_run].set_index("address")
    newest = log[log["checked_at"] == newest_run].set_index("address")
    both = older.index.intersection(newest.index)
    print(f"runs: {older_run} ({len(older)} addresses) and {newest_run} ({len(newest)} addresses); "
          f"in both: {len(both)}")

    for chain, unit in (("ethereum", "ETH"), ("bitcoin", "BTC")):
        before = older.loc[[address for address in both if older.at[address, "chain"] == chain]]
        after = newest.loc[before.index]
        change = after["native"] - before["native"]
        print(f"\n{chain}: {len(before)} addresses in both runs")
        print(f"  {unit} held: {before['native'].sum():,.1f} -> {after['native'].sum():,.1f} "
              f"(change {change.sum():+,.4f})")
        print(f"  USD at the fixed prices: {before['usd'].sum() / 1e9:,.3f} bn -> {after['usd'].sum() / 1e9:,.3f} bn")
        print(f"  addresses holding less {unit}: {int((change < -1e-9).sum())}; more: {int((change > 1e-9).sum())}; "
              f"largest drop {change.min():+,.6f} {unit}")
        usd_change = after["usd"] - before["usd"]
        print(f"  addresses holding at least USD 1,000 less (ETH or BTC and tokens): "
              f"{int((usd_change <= -1000).sum())}; "
              f"at least USD 1,000 more: {int((usd_change >= 1000).sum())}")
        on_list = [address for address in before.index if address.lower() in fbi]
        if on_list:
            listed_change = change.loc[on_list]
            print(f"  FBI-listed addresses among them: {len(on_list)}; holding less {unit}: "
                  f"{int((listed_change < -1e-9).sum())}")
        roles = before.assign(drop=change < -1e-9).groupby("role")["drop"].agg(["size", "sum"])
        print("  by role (addresses, holding less):", {role: (int(size), int(less))
                                                       for role, (size, less) in roles.iterrows()})
        if after["n_tx"].notna().any():
            new_transactions = (after["n_tx"] - before["n_tx"]).fillna(0)
            print(f"  addresses with new transactions since the older run: {int((new_transactions > 0).sum())}")
        changed = after.loc[usd_change.abs() >= 1000]
        for address, row in changed.iterrows():
            print(f"  changed by USD 1,000 or more: role {row['role']}, on the FBI list {address.lower() in fbi}, "
                  f"USD {before.at[address, 'usd']:,.0f} -> {row['usd']:,.0f}; tokens before: "
                  f"{before.at[address, 'tokens']}; after: {row['tokens']}")

    only_newest = newest.index.difference(older.index)
    if len(only_newest):
        print(f"\naddresses only in the newest run: {len(only_newest)} "
              f"({newest.loc[only_newest, 'chain'].value_counts().to_dict()})")
