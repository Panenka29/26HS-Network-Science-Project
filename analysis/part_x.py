"""The extension: how much later activity a review queue of a fixed size could cover.

Replay: at time T_0 only the network of the transfers before T_0 is known. The queue holds the n candidates (nodes
with role seed or traced) with the highest score there, or n drawn at random. A later transfer (from T_0 to the window
end) is covered if its payer is in the queue (share_transfers_payer_or_receiver: its payer or its receiver). The
coverage count is our own measure; the scores k_out, k_in, s_out, s_in, c_i^B and pr_i are the lecture's (L01, L03).

Table: x_review_queue. No file is read or written. run_analysis.py calls run.
"""
from __future__ import annotations

import networkx as nx
import numpy as np
import pandas as pd

from networks import WALLET_ROLES, Network

NETWORKS = ("binance_eth", "binance_tron", "bybit")
HOURS = (6, 24, 72)             # T_0 after the window start
QUEUE_SIZES = (10, 50, 100, 500)
DRAWS = 100                     # random queues per size
PIVOTS = 500                    # start nodes for the estimate of c_i^B
TIE_STREAM, RANDOM_STREAM = 7, 8    # the second number of the seeds of the tie order and of the random queues


def run(networks: dict[str, Network], seed: int) -> dict[str, pd.DataFrame]:
    """The table of the extension: every network and T_0."""
    rows = []
    for name in NETWORKS:
        if name in networks:
            for hours in HOURS:
                rows += queue_rows(name, networks[name], hours, seed)
    return {"x_review_queue": pd.DataFrame(rows)}


def queue_rows(name: str, network: Network, hours: int, seed: int) -> list[dict]:
    """The coverage of every candidate, then for each queue size n the queues by each score and the mean of DRAWS
    random queues. Ties of a score are broken in one random order per T_0. Nothing if no transfer lies before or after
    T_0, or there is no candidate."""
    transfers = network.transfers
    T_0 = network.start + pd.Timedelta(hours=hours)
    before, later = transfers[transfers.time < T_0], transfers[transfers.time >= T_0]
    if before.empty or later.empty:
        return []
    G = graph_of(before)
    candidates = np.array(sorted(node for node in G if network.nodes.role.get(node) in WALLET_ROLES))
    if not len(candidates):
        return []
    score_values = scores(G, candidates, seed)
    payers, receivers, usd = later.src.to_numpy(), later.dst.to_numpy(), later.usd.to_numpy()
    head = {"network": name, "T_0_hours": hours, "N_at_T_0": G.number_of_nodes(), "L_at_T_0": G.number_of_edges(),
            "candidates": len(candidates), "later_transfers": len(later), "later_usd": usd.sum()}
    rows = [coverage_row(head, len(candidates), "every candidate", coverage(candidates, payers, receivers, usd))]
    tie_order = np.random.default_rng([seed, TIE_STREAM, hours]).permutation(len(candidates))
    for n in QUEUE_SIZES:
        if n >= len(candidates):
            continue
        for score, values in score_values.items():
            queue = candidates[np.lexsort((tie_order, -values))[:n]]
            rows.append(coverage_row(head, n, score, coverage(queue, payers, receivers, usd)))
        random = np.array([coverage(np.random.default_rng([seed, RANDOM_STREAM, hours, n, d]).choice(
            candidates, n, replace=False), payers, receivers, usd) for d in range(DRAWS)])
        means = (random[:, 0].mean(), random[:, 1].mean(), random[:, 2].mean())
        rows.append(coverage_row(head, n, f"random choice (mean of {DRAWS})", means))
    return rows


def graph_of(transfers: pd.DataFrame) -> nx.DiGraph:
    """The network of these transfers: a link i -> j weighted by the summed USD, added in the sorted order of the
    pairs (i, j)."""
    G = nx.DiGraph()
    for (i, j), weight in transfers.groupby(["src", "dst"]).usd.sum().items():
        G.add_edge(i, j, weight=weight)
    return G


def scores(G: nx.DiGraph, candidates: np.ndarray, seed: int) -> dict[str, np.ndarray]:
    """k_out, k_in, s_out, s_in, c_i^B and pr_i of each candidate. c_i^B is estimated by NetworkX from PIVOTS start
    nodes, unnormalised (L03); c_i^B and pr_i ignore the weights."""
    values = {"k_out": dict(G.out_degree()), "k_in": dict(G.in_degree()),
              "s_out": dict(G.out_degree(weight="weight")), "s_in": dict(G.in_degree(weight="weight"))}
    values["c_i^B"] = nx.betweenness_centrality(G, k=min(PIVOTS, len(G)), normalized=False, weight=None, seed=seed)
    values["pr_i"] = nx.pagerank(G, alpha=0.85, weight=None)
    return {score: np.array([by_node[c] for c in candidates], dtype=float) for score, by_node in values.items()}


def coverage(queue: np.ndarray, payers: np.ndarray, receivers: np.ndarray, usd: np.ndarray) -> tuple[float, float, float]:
    """The share of the transfers whose payer is in the queue, the share of their USD, and the share whose payer or
    receiver is in the queue."""
    payer_in = np.isin(payers, queue)
    either_in = payer_in | np.isin(receivers, queue)
    return payer_in.mean(), usd[payer_in].sum() / usd.sum(), either_in.mean()


def coverage_row(head: dict, n: int, rule: str, shares: tuple[float, float, float]) -> dict:
    """One row of x_review_queue."""
    return {**head, "n": n, "rule": rule, "share_transfers": shares[0], "share_usd": shares[1],
            "share_transfers_payer_or_receiver": shares[2]}
