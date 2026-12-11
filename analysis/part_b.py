"""Sub-question b): how long until addresses first transfer funds onward, where activity stops by the end of the window,
and whether later transfers go to addresses first observed in the trace or to addresses already in it.

Tables, for each single trace: b_first_transfer (the wait of each followed wallet from its first receipt to its first
payment out), b_where_activity_stops (every node by where its activity ends), b_activity_by_day, and
b_new_or_known_targets. No file is read or written. run_analysis.py calls run.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from networks import WALLET_ROLES, FbiLists, Network

NETWORKS = ("binance_eth", "binance_tron", "binance_btc", "binance_eth_swaps", "binance_btc_swaps",
            "binance_btc_swaps_from_eth", "bybit")
PERIODS = ((0, 6), (6, 24), (24, 72), (72, 168), (168, 336), (336, 720))   # hours since the window start
PAID_OUT_RATIO = 10     # paid out at least this many times what came in: most likely the wallet's own money
SECONDS_PER_DAY = 86400


def run(networks: dict[str, Network], fbi: FbiLists, moved_by_another_party: pd.MultiIndex,
        min_usd_followed: int) -> dict[str, pd.DataFrame]:
    """The four tables of b). moved_by_another_party: transfers (tx_hash, src) of binance_eth that another party moved
    (networks.load_moved_by_another_party); min_usd_followed: the USD a wallet must receive to be followed."""
    waits, stops, days, targets = [], [], [], []
    for name in NETWORKS:
        network = networks.get(name)
        if network is None:
            continue
        listed = fbi.listed(network.case)
        moved = moved_by_another_party if name == "binance_eth" else pd.MultiIndex.from_arrays([[], []])
        waits += wait_rows(network, first_transfers(network, moved, listed))
        stops += stop_rows(network, listed, min_usd_followed)
        days += day_rows(network)
        targets += new_target_rows(network)
    return {"b_first_transfer": pd.DataFrame(waits), "b_where_activity_stops": pd.DataFrame(stops),
            "b_activity_by_day": pd.DataFrame(days), "b_new_or_known_targets": pd.DataFrame(targets)}


def first_transfers(network: Network, moved: pd.MultiIndex, listed: set[str]) -> pd.DataFrame:
    """One row per followed wallet that received money: the wait from its first receipt to its first payment out at or
    after it, in minutes and blocks (empty if it did not pay out by the window end), whether another party made that
    payment, whether it paid out PAID_OUT_RATIO times what came in, its group and its hop. A payment in a later block
    counts as after the receipt whatever its time: on Bitcoin a later block can carry an earlier time, and such a wait
    is 0 minutes."""
    transfers, nodes = network.transfers, network.nodes
    followed = nodes.index[nodes.followed]
    received, paid = transfers[transfers.dst.isin(followed)], transfers[transfers.src.isin(followed)]
    first_receipt = received.groupby("dst").agg(received_at=("time", "min"), received_block=("block", "min"))
    first_payment = paid.merge(first_receipt, left_on="src", right_index=True)
    first_payment = first_payment[(first_payment.time >= first_payment.received_at)
                                  | (first_payment.block > first_payment.received_block)]
    first_payment = first_payment.sort_values("time", kind="stable").drop_duplicates("src").set_index("src")
    wallets = pd.DataFrame(index=first_receipt.index)
    wallets["wait_minutes"] = ((first_payment.time - first_payment.received_at).dt.total_seconds() / 60).clip(lower=0)
    wallets["wait_blocks"] = first_payment.block - first_payment.received_block
    if len(moved):
        by_another_party = pd.MultiIndex.from_arrays([first_payment.tx_hash, first_payment.index]).isin(moved)
    else:
        by_another_party = np.zeros(len(first_payment), bool)
    wallets["by_another_party"] = (pd.Series(by_another_party, index=first_payment.index)
                                   .reindex(wallets.index, fill_value=False))
    usd_in = received.groupby("dst").usd.sum()
    usd_out = paid.groupby("src").usd.sum().reindex(usd_in.index).fillna(0)
    wallets["paid_out_much_more"] = (usd_out / usd_in.replace(0, np.nan)) >= PAID_OUT_RATIO
    wallets["group"] = wallet_groups(wallets.index, nodes, listed)
    wallets["hop"] = nodes.hop.reindex(wallets.index).astype(int)
    return wallets


def wallet_groups(wallets: pd.Index, nodes: pd.DataFrame, listed: set[str]) -> np.ndarray:
    """seed, FBI-listed (any FBI-listed wallet, whatever its role); seed, other (a seed from public reports); or
    traced."""
    is_seed = nodes.role.reindex(wallets) == "seed"
    return np.where(wallets.isin(listed), "seed, FBI-listed", np.where(is_seed, "seed, other", "traced"))


def wait_rows(network: Network, wallets: pd.DataFrame) -> list[dict]:
    """The waits of all wallets, by group, by hop, and by group and hop."""
    rows = [wait_row(network, "all", "all", wallets)]
    rows += [wait_row(network, group, "all", part) for group, part in wallets.groupby("group")]
    rows += [wait_row(network, "all", int(hop), part) for hop, part in wallets.groupby("hop")]
    rows += [wait_row(network, group, int(hop), part) for (group, hop), part in wallets.groupby(["group", "hop"])]
    return rows


def wait_row(network: Network, group: str, hop: int | str, wallets: pd.DataFrame) -> dict:
    """Counts, the median and quartiles of the wait in minutes, the shares within 10 minutes, 1 hour and 1 day (over the
    wallets that paid on), the median wait in blocks, and the two flags."""
    waits = wallets.wait_minutes.dropna()
    nan = pd.Series({.25: np.nan, .5: np.nan, .75: np.nan})
    quartiles = waits.quantile([.25, .5, .75]) if len(waits) else nan
    paid_on = wallets.wait_minutes.notna()
    return {"network": network.name, "group": group, "hop": hop, "received": len(wallets), "paid_on": len(waits),
            "not_paid_on": len(wallets) - len(waits), "median_min": quartiles[.5], "q25_min": quartiles[.25],
            "q75_min": quartiles[.75],
            "share_within_10_min": (waits <= 10).mean() if len(waits) else np.nan,
            "share_within_1_h": (waits <= 60).mean() if len(waits) else np.nan,
            "share_within_1_d": (waits <= 1440).mean() if len(waits) else np.nan,
            "median_blocks": wallets.wait_blocks.dropna().median(),
            "first_move_by_another_party": int(wallets.by_another_party.sum()),
            "paid_out_10x_what_came_in": int(wallets.paid_out_much_more[paid_on].sum())}


def where_activity_stops(network: Network, listed: set[str], min_usd_followed: int) -> pd.Series:
    """For every node, where its activity ends. The rules run in this order and a later one overwrites an earlier one:
    start or funder (every node), exit, followed wallet (paid nothing, paid nothing and FBI-listed, paid on),
    not followed (other, last hop, under the USD for being followed)."""
    nodes = network.nodes
    last_hop = network.info.get("hops")
    wallet = nodes.role.isin(WALLET_ROLES)
    followed, not_followed = wallet & nodes.followed, wallet & ~nodes.followed
    where = pd.Series("start or funder", index=nodes.index, dtype=object)
    exits = nodes.role == "exit"
    where[exits] = "exit: " + nodes.exit_type[exits].replace("", "?")
    where[followed & (nodes.k_out == 0)] = "followed wallet: paid nothing"
    where[followed & (nodes.k_out == 0) & nodes.index.isin(listed)] = "followed wallet: paid nothing, FBI-listed"
    where[followed & (nodes.k_out > 0)] = "followed wallet: paid on"
    where[not_followed] = "not followed: other"
    if last_hop:
        where[not_followed & (nodes.hop >= last_hop)] = "not followed: last hop"
    where[not_followed & (nodes.s_in < min_usd_followed)] = f"not followed: under USD {min_usd_followed:,}"
    return where


def stop_rows(network: Network, listed: set[str], min_usd_followed: int) -> list[dict]:
    """Nodes, s_in and kept = the sum of max(0, s_in - s_out), by where activity stops, for all hops and by hop."""
    nodes = network.nodes.assign(kept=(network.nodes.s_in - network.nodes.s_out).clip(lower=0),
                                 stop=where_activity_stops(network, listed, min_usd_followed))
    groups = [(("all", where), part) for where, part in nodes.groupby("stop")] + list(nodes.groupby(["hop", "stop"]))
    return [{"network": network.name, "hop": hop if hop == "all" else int(hop), "where": where, "nodes": len(part),
             "s_in_usd": part.s_in.sum(), "kept_usd": part.kept.sum()} for (hop, where), part in groups]


def day_rows(network: Network) -> list[dict]:
    """Per day since the window start (day 0 = the first 24 hours; days without a transfer have no row): transfers,
    USD, payers, and the followed wallets whose last payment in the window was that day."""
    transfers = network.transfers
    followed = network.nodes.index[network.nodes.followed]
    per_day = transfers.groupby(day_of(transfers.time, network.start)).agg(
        transfers=("usd", "size"), usd=("usd", "sum"), payers=("src", "nunique"))
    last_payment = transfers[transfers.src.isin(followed)].groupby("src").time.max()
    last_day = day_of(last_payment, network.start).value_counts()
    per_day["wallets_paying_for_the_last_time"] = last_day.reindex(per_day.index).fillna(0).astype(int)
    return [{"network": network.name, "day": int(day), **values} for day, values in per_day.to_dict("index").items()]


def day_of(times: pd.Series, start: pd.Timestamp) -> pd.Series:
    """The day since start of each time: 0 for the first 24 hours."""
    return ((times - start).dt.total_seconds() // SECONDS_PER_DAY).astype(int)


def new_target_rows(network: Network) -> list[dict]:
    """New or known targets: over the transfers (all, by hop, by hours since the start), then over the links (all, by
    hop). A transfer's hop is the step of the trace that read it; a link's time and hop are those of its first
    transfer and its smallest hop."""
    transfers = network.transfers.sort_values(["time", "hop"], kind="stable")
    start = start_addresses(network.nodes)
    new = new_targets(transfers.src.values, transfers.dst.values, start)
    kind = target_kind(network.nodes, transfers.dst.values)
    rows = [count_row(network, "transfers", "all", "all", new, kind)]
    rows += rows_by_hop(network, "transfers", transfers.hop.values, new, kind)
    hours = (transfers.time - network.start).dt.total_seconds().to_numpy() / 3600
    for first, last in PERIODS:
        in_period = (hours >= first) & (hours < last)
        if in_period.any():
            rows.append(count_row(network, "transfers", "hours since the start", f"{first} to {last}",
                                  new[in_period], kind[in_period]))
    links = transfers.groupby(["src", "dst"], sort=False).agg(first_time=("time", "min"), hop=("hop", "min"))
    links = links.reset_index().sort_values(["first_time", "hop"], kind="stable")
    new = new_targets(links.src.values, links.dst.values, start)
    kind = target_kind(network.nodes, links.dst.values)
    rows.append(count_row(network, "links", "all", "all", new, kind))
    rows += rows_by_hop(network, "links", links.hop.values, new, kind)
    return rows


def rows_by_hop(network: Network, level: str, hops: np.ndarray, new: np.ndarray, kind: np.ndarray) -> list[dict]:
    """One count row per hop, in the order of the hops."""
    rows = []
    for hop in sorted(np.unique(hops)):
        at_hop = hops == hop
        rows.append(count_row(network, level, "hop", int(hop), new[at_hop], kind[at_hop]))
    return rows


def start_addresses(nodes: pd.DataFrame) -> set[str]:
    """The addresses a trace starts from: seeds, drained wallets, and traced wallets at hop 0."""
    return set(nodes.index[nodes.role.isin(["seed", "victim"]) | ((nodes.hop == 0) & (nodes.role == "traced"))])


def new_targets(payers: np.ndarray, receivers: np.ndarray, start: set[str]) -> np.ndarray:
    """Goes through the transfers in their order: True where the receiver is no start address and was in no earlier
    transfer, as payer or receiver."""
    seen, new = set(start), np.zeros(len(payers), bool)
    for i, (payer, receiver) in enumerate(zip(payers, receivers)):
        seen.add(payer)
        if receiver not in seen:
            new[i] = True
            seen.add(receiver)
    return new


def target_kind(nodes: pd.DataFrame, receivers: np.ndarray) -> np.ndarray:
    """exit, followed wallet, wallet not followed, or other (any other role)."""
    role = nodes.role.reindex(receivers).to_numpy()
    followed = nodes.followed.reindex(receivers).to_numpy()
    return np.where(role == "exit", "exit", np.where(followed, "followed wallet",
                    np.where(np.isin(role, list(WALLET_ROLES)), "wallet not followed", "other")))


def count_row(network: Network, level: str, by: str, value: int | str, new: np.ndarray, kind: np.ndarray) -> dict:
    """How many of n transfers (or links) go to a new target, and the new targets by kind."""
    return {"network": network.name, "level": level, "by": by, "value": value, "n": len(new), "to_new": int(new.sum()),
            "share_new": new.mean() if len(new) else np.nan,
            "new_exit": int((new & (kind == "exit")).sum()),
            "new_followed_wallet": int((new & (kind == "followed wallet")).sum()),
            "new_wallet_not_followed": int((new & (kind == "wallet not followed")).sum())}
