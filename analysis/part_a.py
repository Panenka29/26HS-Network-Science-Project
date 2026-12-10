"""Sub-question a): which share of the sampled FBI-listed addresses is reached by directed paths from the drained
wallets (role victim), and which share of their observed inbound transfer value arrives on those paths.

j is reached if a directed path leads to it from a drained wallet (L01, L02). A link i -> j lies on such a path if i
is reached or drained, so the inbound value on paths of j is the sum of w_ij over those payers i; s_in of j is the sum
over all payers. "Sampled" = every listed address that is a node of the network.

Tables: a_reached (by direction, and in time order [beyond course]) and a_what_it_rests_on (binance_joined by
direction, with links left out or the traces cut to a depth). No file is read or written. run_analysis.py calls run.
"""
from __future__ import annotations

import networkx as nx
import numpy as np
import pandas as pd

from depth import cut_to_depth, max_depth
from networks import FbiLists, Network, to_naive_utc

NETWORKS = ("binance_eth", "binance_joined_form", "binance_joined")
CHAINS = ("ethereum", "bitcoin")
MIN_USD = (1_000, 10_000, 100_000, 1_000_000)
TOP = 6     # the Ethereum-listed addresses with the most inbound value, shown apart from the others


def run(networks: dict[str, Network], fbi: FbiLists, joined: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """The two tables of a). joined: the single transfers of each joined network (swaps.joined_transfers)."""
    lists = {chain: fbi.binance_by_chain[chain] for chain in CHAINS}
    reached = []
    for name in NETWORKS:
        network = networks.get(name)
        if network is None:
            continue
        transfers = joined[name] if name.startswith("binance_joined") else trace_transfers(network)
        reached += [{"network": name, "order": "by direction", **row}
                    for row in rows_by_direction(network, network.links, lists)]
        reached += [{"network": name, "order": "in time order [beyond course]", **row}
                    for row in rows_in_time(network, transfers, lists)]
    joined_network = networks.get("binance_joined")
    rests_on = [] if joined_network is None else rows_it_rests_on(joined_network, lists)
    return {"a_reached": pd.DataFrame(reached), "a_what_it_rests_on": pd.DataFrame(rests_on)}


def rows_it_rests_on(network: Network, lists: dict[str, set[str]]) -> list[dict]:
    """The rows by direction with some links left out, then with the traces cut to each depth. The swaps into funders
    are the links of source thorchain_into_eth: the swaps of the first six days from Tron into Ethereum, most of whose
    receivers paid into seeds (role funder)."""
    links = network.links
    variants = [("as built", links), ("no swap links", links[links.chain != "thorchain"]),
                ("without the swaps into funders", links[links.source != "thorchain_into_eth"])]
    variants += [(f"only links of at least USD {usd:,}", links[links.weight >= usd]) for usd in MIN_USD]
    for depth in range(1, max(max_depth(network) + 1, 2)):
        variants.append((f"traces cut to {depth} hops", cut_to_depth(network, depth).links))
    return [{"variant": label, **row} for label, kept in variants for row in rows_by_direction(network, kept, lists)]


def rows_by_direction(network: Network, links: pd.DataFrame, lists: dict[str, set[str]]) -> list[dict]:
    """One row per FBI list, reached by directed paths over these links; on Ethereum also the TOP addresses with the
    most inbound value and the others."""
    drained = sorted(network.nodes.index[network.nodes.role == "victim"])
    reached = reached_from(links, drained)
    present, in_network = lists_in(network, lists)
    rows = []
    for label, listed in present.items():
        sampled = listed & in_network
        inbound = links[links.dst.isin(sampled)]
        groups = [(label, sampled, len(listed))]
        if label == "ethereum":
            by_receiver = inbound.groupby("dst").weight.sum().sort_values(ascending=False)
            top = set(by_receiver.index[:TOP])
            groups += [(f"ethereum, the {TOP} with most inbound value", top, len(top)),
                       ("ethereum, the others", sampled - top, len(sampled - top))]
        for name, group, listed_count in groups:
            into_group = inbound[inbound.dst.isin(group)]
            rows.append(reached_row(name, listed_count, group, group & reached, into_group.weight,
                            into_group.weight[into_group.src.isin(reached)],
                            into_group.weight[into_group.dst.isin(reached)]))
    return rows


def rows_in_time(network: Network, transfers: pd.DataFrame, lists: dict[str, set[str]]) -> list[dict]:
    """One row per FBI list, reached by paths in time order [beyond course]: a transfer into j counts if the money
    could have reached its payer at or before the time it left."""
    drained = sorted(network.nodes.index[network.nodes.role == "victim"])
    arrival = earliest_arrival(transfers, drained, network.start)
    present, in_network = lists_in(network, lists)
    payer_arrival = np.array([arrival.get(payer, np.datetime64("NaT")) for payer in transfers.src.values],
                             dtype="datetime64[ns]")
    on_path = payer_arrival <= transfers.leaves_at.values
    rows = []
    for label, listed in present.items():
        sampled = listed & in_network
        into_sampled = transfers.dst.isin(sampled).to_numpy()
        reached = sampled & set(arrival)
        rows.append(reached_row(label, len(listed), sampled, reached, transfers.usd[into_sampled],
                        transfers.usd[into_sampled & on_path],
                        transfers.usd[into_sampled & transfers.dst.isin(reached).to_numpy()]))
    return rows


def reached_from(links: pd.DataFrame, drained: list[str]) -> set[str]:
    """The drained wallets and every node a directed path from one of them reaches."""
    G = nx.DiGraph()
    G.add_edges_from(zip(links.src, links.dst))
    reached = set(drained)
    for wallet in drained:
        if wallet in G:
            reached |= nx.descendants(G, wallet)
    return reached


def earliest_arrival(transfers: pd.DataFrame, sources: list[str], start: pd.Timestamp) -> dict:
    """The earliest time the money from the sources can arrive at each node [beyond course: paths in time order].
    A transfer carries the money on if it reached the payer at or before leaves_at; it arrives at arrives_at. The
    pass over the transfers in time order repeats until nothing changes, so equal times work in any order."""
    transfers = transfers.sort_values(["leaves_at", "arrives_at"])
    arrival = {source: np.datetime64(start.tz_localize(None)) for source in sources}
    changed = True
    while changed:
        changed = False
        for payer, receiver, leaves, arrives in zip(transfers.src.values, transfers.dst.values,
                                                    transfers.leaves_at.values, transfers.arrives_at.values):
            at_payer = arrival.get(payer)
            if at_payer is not None and at_payer <= leaves and (receiver not in arrival or arrives < arrival[receiver]):
                arrival[receiver] = arrives
                changed = True
    return arrival


def lists_in(network: Network, lists: dict[str, set[str]]) -> tuple[dict[str, set[str]], set[str]]:
    """The FBI lists with at least one address in the network (and both together, if there are two), and the set of
    its nodes."""
    in_network = set(network.nodes.index)
    present = {chain: listed for chain, listed in lists.items() if listed & in_network}
    if len(present) > 1:
        present["ethereum and bitcoin"] = set().union(*present.values())
    return present, in_network


def reached_row(label: str, listed: int, sampled: set[str], reached: set[str], inbound: pd.Series, on_paths: pd.Series,
        at_reached: pd.Series) -> dict:
    """A row of a): counts, shares and the USD into the sampled addresses (all, on paths, at reached addresses)."""
    s_in, s_on_paths, s_at_reached = inbound.sum(), on_paths.sum(), at_reached.sum()
    return {"list": label, "listed": listed, "sampled": len(sampled), "reached": len(reached),
            "share_reached": len(reached) / len(sampled) if sampled else np.nan,
            "s_in_usd": s_in, "s_in_on_paths_usd": s_on_paths, "share_on_paths": s_on_paths / s_in if s_in else np.nan,
            "s_in_at_reached_usd": s_at_reached, "share_at_reached": s_at_reached / s_in if s_in else np.nan}


def trace_transfers(network: Network) -> pd.DataFrame:
    """The transfers of a single trace with leaves_at = arrives_at = their time."""
    transfers = network.transfers
    times = to_naive_utc(transfers.timestamp)
    return pd.DataFrame({"src": transfers.src.values, "dst": transfers.dst.values, "leaves_at": times,
                         "arrives_at": times, "usd": transfers.usd.values})
