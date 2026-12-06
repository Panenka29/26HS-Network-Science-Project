"""Which nodes of a network the money from a set of start nodes can reach: along the direction of the links (reach),
and along links taken in time order (reach_in_time). Functions of a table of links, used by step 4 (join.py); no
file is read or written."""
from __future__ import annotations

import heapq

import networkx as nx
import pandas as pd


def reach_in_time(links: pd.DataFrame, victims: list[str], start: pd.Timestamp) -> set[str]:
    """Earliest arrival from the drained wallets, starting at `start`, the window start [beyond course: paths in time
    order].
    A link can carry the money on if the money reached its source no later than the link's last transfer;
    it then arrives at the target at max(arrival at the source, first transfer of the link).
    Link level, so it is generous: an upper bound for 'every step later in time'."""
    links_from = {}
    for src, dst, first, last in zip(links.src, links.dst, pd.to_datetime(links["first"], utc=True),
                                     pd.to_datetime(links["last"], utc=True)):
        links_from.setdefault(src, []).append((dst, first, last))
    arrival = {victim: start for victim in victims}
    queue = [(start, i, victim) for i, victim in enumerate(victims)]
    heapq.heapify(queue)
    count = len(queue)
    while queue:
        arrived, _, node = heapq.heappop(queue)
        if arrived > arrival[node]:
            continue
        for target, first, last in links_from.get(node, []):
            if arrived <= last:
                arrives = max(arrived, first)
                if target not in arrival or arrives < arrival[target]:
                    arrival[target] = arrives
                    count += 1
                    heapq.heappush(queue, (arrives, count, target))
    return set(arrival)


def reach(G: nx.DiGraph, victims: list[str]) -> set[str]:
    """The drained wallets and every node that a directed path from one of them reaches."""
    reached = set(victims)
    for victim in victims:
        reached |= nx.descendants(G, victim)
    return reached
