"""A network cut to a tracing depth or to its links of at least an amount, and a network as integer arrays for the
comparison with G_rnd.

The depth of a trace is the number of hops it follows. The network a trace of depth k would hold keeps the links paid
by followed wallets of hop <= k - 1 and the links paid by addresses that were never followed. No file is read or
written. Used by part_a.py and part_c.py.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from networks import Network


@dataclass(frozen=True, slots=True, eq=False)
class IndexedLinks:
    """A network as integers: node i is position i of the sorted addresses; link l goes from source[l] to target[l];
    hop_class[i] numbers the hop class of node i (the hop, or the trace and the hop in a joined network)."""
    N: int
    source: np.ndarray
    target: np.ndarray
    hop_class: np.ndarray


def cut_to_depth(network: Network, depth: int) -> Network:
    """The network a trace of this depth would hold; at that depth a followed wallet is one of hop <= depth - 1.
    The node columns k_in, k_out, s_in and s_out stay those of the whole network; the transfers are not carried over."""
    nodes, links = network.nodes, network.links
    payer_followed = nodes.followed.reindex(links.src).to_numpy()
    payer_hop = nodes.hop.reindex(links.src).to_numpy()
    kept_links = links[~payer_followed | (payer_hop <= depth - 1)].reset_index(drop=True)
    kept_nodes = nodes.loc[sorted(set(kept_links.src) | set(kept_links.dst))].copy()
    kept_nodes["followed"] = kept_nodes.followed & (kept_nodes.hop <= depth - 1)
    return Network(network.name, network.case, network.folder, kept_nodes, kept_links, network.start, network.end,
                   network.info)


def links_of_at_least(network: Network, usd: float) -> Network:
    """The network of the links whose weight is at least usd, with the nodes at their ends. The node columns stay those
    of the network given; the transfers are not carried over."""
    kept_links = network.links[network.links.weight >= usd].reset_index(drop=True)
    kept_nodes = network.nodes.loc[sorted(set(kept_links.src) | set(kept_links.dst))].copy()
    return Network(network.name, network.case, network.folder, kept_nodes, kept_links, network.start, network.end,
                   network.info)


def max_depth(network: Network) -> int:
    """The depth of the whole trace: the highest hop of a followed wallet, plus one."""
    hops = network.nodes.hop[network.nodes.followed]
    return int(hops.max()) + 1


def indexed_links(network: Network, nodes_kind: str) -> IndexedLinks:
    """The network as integer arrays. nodes_kind "whole": all nodes and links; "followed": the followed wallets and
    the links between two of them."""
    nodes, links = network.nodes, network.links
    if nodes_kind == "followed":
        followed = set(nodes.index[nodes.followed])
        links = links[links.src.isin(followed) & links.dst.isin(followed)]
        addresses = sorted(followed)
    else:
        addresses = sorted(nodes.index)
    position = pd.Series(np.arange(len(addresses)), index=addresses)
    source = position.reindex(links.src).to_numpy()
    target = position.reindex(links.dst).to_numpy()
    hop_class = pd.factorize(nodes.hop_class.reindex(addresses))[0]
    return IndexedLinks(len(addresses), source, target, hop_class)
