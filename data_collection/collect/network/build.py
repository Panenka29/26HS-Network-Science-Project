"""Step 3 (step3_build_network.py): the network of one snapshot from its transfers, the files it writes and the
summary it prints. A node is an address; a link i -> j means i paid j at least once, weighted by the summed USD.

Reads transfers.csv and addresses.csv of the snapshot, freezes.csv of the case and the thorchain_vaults.csv of every
snapshot; writes network_edges.csv, network_nodes.csv and network.graphml into the snapshot folder (with the suffix of
the options in their names). step3_build_network.py calls run(args, folders).
"""
from __future__ import annotations

import argparse
from pathlib import Path

import networkx as nx
import pandas as pd

from collect import config
from collect.folders import Folders
from collect.snapshots import load_vaults, newest_snapshot


def load(case_folder: Path, args: argparse.Namespace) -> tuple[Path, pd.DataFrame, pd.DataFrame, dict[str, str]]:
    """The snapshot folder (--snapshot, else the newest until_* with a transfers.csv), its transfers and addresses, and
    the issuers that froze each address (freezes.csv of the case, if there is one)."""
    newest = newest_snapshot(case_folder, "until", need="transfers.csv")
    if args.snapshot:
        snapshot = case_folder / args.snapshot
    elif newest:
        snapshot = newest
    else:
        raise SystemExit(f"no snapshot yet: run  python step2_trace.py {args.case}")
    transfers = pd.read_csv(snapshot / "transfers.csv", dtype={"idx": str, "via": str}).fillna({"via": ""})
    addresses = pd.read_csv(snapshot / "addresses.csv", dtype=str).fillna("")
    freezes = case_folder / "freezes.csv"
    frozen = (pd.read_csv(freezes).groupby("address")["issuer"].agg(lambda issuers: "|".join(sorted(set(issuers))))
              .to_dict() if freezes.exists() else {})
    return snapshot, transfers, addresses, frozen


def build(transfers: pd.DataFrame, addresses: pd.DataFrame, frozen: dict[str, str]) -> tuple[nx.DiGraph, pd.DataFrame]:
    """The network G of the transfers: one link per pair src -> dst with the summed USD as weight, the number of
    transfers, the first and last time and the assets; each node with its role, exit type, label, hop, the issuers that
    froze it, and whether it looks like an exchange deposit address. Returns G and the table of its links."""
    edges = (transfers.groupby(["src", "dst"])
             .agg(weight=("usd", "sum"), n_transfers=("usd", "size"), first=("timestamp", "min"),
                  last=("timestamp", "max"),
                  assets=("symbol", lambda symbols: "|".join(sorted(set(map(str, symbols))))))
             .reset_index())
    G = nx.DiGraph()
    for link in edges.itertuples(index=False):
        G.add_edge(link.src, link.dst, weight=float(link.weight), n_transfers=int(link.n_transfers),
                   first=link.first, last=link.last, assets=link.assets)
    by_address = addresses.set_index("address").to_dict("index")
    exchanges = set(addresses.address[addresses.exit_type == "exchange"])
    for node in G:
        row = by_address.get(node, {})
        role = row.get("role", "")
        G.nodes[node].update(role=role, exit_type=row.get("exit_type", ""), label=row.get("label", ""),
                             hop=int(row["hop"]) if row.get("hop", "") != "" else -9, frozen=frozen.get(node, ""))
        # Exchange deposit addresses are not public, but they behave alike: a wallet that pays only exchanges.
        G.nodes[node]["deposit_like"] = bool(role == "traced" and G.out_degree(node) > 0
                                             and all(successor in exchanges for successor in G.successors(node)))
    return G, edges


def node_table(G: nx.DiGraph) -> pd.DataFrame:
    """One row per node: its attributes, its degrees k_in, k_out and its strengths s_in, s_out (USD)."""
    return pd.DataFrame([{"address": node, **attributes, "k_in": G.in_degree(node), "k_out": G.out_degree(node),
                          "s_in": G.in_degree(node, weight="weight"), "s_out": G.out_degree(node, weight="weight")}
                         for node, attributes in G.nodes(data=True)])


def thorchain_routers(addresses: pd.DataFrame) -> set[str]:
    """The routers of config.THORCHAIN_ROUTERS that the snapshot holds as exits of another type than bridge."""
    return set(router.lower() for router in config.THORCHAIN_ROUTERS) & set(
        addresses.address[(addresses.role == "exit") & (addresses.exit_type != "bridge")])


def thorchain_as_bridge_exits(transfers: pd.DataFrame, addresses: pd.DataFrame, vaults: set[str],
                              routers: set[str]) -> pd.DataFrame:
    """THORChain counted as a bridge: its routers and vaults become exits of type bridge in `addresses` (changed in
    place) and the vaults' own transfers are dropped. Returns the transfers that stay."""
    addresses.loc[addresses.address.isin(routers), "exit_type"] = "bridge"
    if routers:
        print(f"THORChain-style routers counted as bridge exits (config.THORCHAIN_ROUTERS): {', '.join(sorted(routers))}")
    was_wallet = int((addresses.address.isin(vaults) & (addresses.role != "exit")).sum())
    addresses.loc[addresses.address.isin(vaults),
                  ["role", "exit_type", "label"]] = ["exit", "bridge", "THORChain vault"]
    from_vaults = transfers.src.isin(vaults)
    print(f"THORChain vaults: {len(vaults)} addresses counted as bridge exits ({was_wallet} were wallets in "
          f"addresses.csv); their own {int(from_vaults.sum())} transfers (USD {transfers.usd[from_vaults].sum():,.0f}) "
          f"dropped; --keep-vaults keeps the network as step 2 wrote it")
    return transfers[~from_vaults]


def selected_transfers(transfers: pd.DataFrame, addresses: pd.DataFrame, until: str | None, no_via: bool,
                       wallets_only: bool) -> tuple[pd.DataFrame, str]:
    """The transfers that the options keep, and what the options add to the names of the files: --until keeps the
    transfers before that time, --no-via drops the payments through a contract (kind via_...), --wallets-only keeps
    the transfers between seeds and traced wallets."""
    suffix = ""
    if until:
        transfers, suffix = transfers[transfers.timestamp < until], suffix + f"_until-{until}"
    if no_via:
        transfers, suffix = transfers[~transfers.kind.str.startswith("via")], suffix + "_no-via"
    if wallets_only:
        keep = set(addresses.address[addresses.role.isin(["seed", "traced"])])
        transfers, suffix = transfers[transfers.src.isin(keep) & transfers.dst.isin(keep)], suffix + "_wallets-only"
    return transfers, suffix


def top(series: pd.Series, addresses: pd.DataFrame, count: int = 8) -> None:
    """Prints the `count` largest values of a series by address, with the role and label of each address."""
    by_address = addresses.set_index("address").to_dict("index")
    for address, value in series.sort_values(ascending=False).head(count).items():
        row = by_address.get(address, {})
        print(f"    {address}  {value:>16,.4g}  {row.get('role', ''):8} {row.get('label', '')[:40]}")


def print_structure(G: nx.DiGraph, nodes: pd.DataFrame, addresses: pd.DataFrame) -> None:
    """The components of the network and its largest nodes by strength, degree, PageRank and betweenness."""
    N = G.number_of_nodes()
    largest_weak = max(nx.weakly_connected_components(G), key=len)
    largest_strong = max(nx.strongly_connected_components(G), key=len)
    on_cycles = sum(len(component) for component in nx.strongly_connected_components(G) if len(component) > 1)
    print(f"  weakly connected components: {nx.number_weakly_connected_components(G)} (largest {len(largest_weak)}); "
          f"largest strongly connected component: {len(largest_strong)}; addresses on a cycle: {on_cycles}")
    print("  addresses by role: " + ", ".join(f"{role} {count}" for role, count in nodes.role.value_counts().items()))
    by_address = nodes.set_index("address")
    print("  largest s_out (USD paid out):"); top(by_address.s_out, addresses)
    print("  largest k_out (number of addresses paid):"); top(by_address.k_out, addresses)
    pagerank = pd.Series(nx.pagerank(G, alpha=0.85, weight="weight"))
    print("  largest PageRank pr_i (alpha 0.85, USD-weighted):"); top(pagerank, addresses)
    betweenness = pd.Series(nx.betweenness_centrality(G, k=min(500, N), seed=1))
    print(f"  largest betweenness c_i^B (sampled from {min(500, N)} sources, unweighted):"); top(betweenness, addresses)


def print_exits(nodes: pd.DataFrame) -> None:
    """The USD paid into exits by type, the frozen addresses, and the wallets that look like exchange deposits."""
    exits = nodes[nodes.role == "exit"]
    print("  USD paid into exits, by type (a coin is counted again each time it moves):")
    for exit_type, usd in exits.groupby("exit_type").s_in.sum().sort_values(ascending=False).items():
        print(f"    {exit_type:10} {usd:>18,.0f}  ({(exits.exit_type == exit_type).sum()} addresses)")
    frozen = nodes[nodes.frozen != ""]
    print(f"  frozen by Tether/Circle and in this network: {len(frozen)} ("
          + ", ".join(f"{role} {count}" for role, count in frozen.role.value_counts().items()) + ")")
    deposit_like = nodes[nodes.deposit_like]
    print(f"  traced wallets that pay only exchanges (likely exchange deposit addresses): {len(deposit_like)}, "
          f"receiving USD {deposit_like.s_in.sum():,.0f}")


def run(args: argparse.Namespace, folders: Folders) -> None:
    """step3_build_network.py with its parsed options."""
    snapshot, transfers, addresses, frozen = load(folders.case(args.case), args)
    suffix = ""
    vaults = load_vaults(folders.data) & set(addresses.address)
    routers = thorchain_routers(addresses)
    if (vaults or routers) and args.keep_vaults:
        suffix += "_keep-vaults"
    elif vaults or routers:
        transfers = thorchain_as_bridge_exits(transfers, addresses, vaults, routers)
    transfers, selected = selected_transfers(transfers, addresses, args.until, args.no_via, args.wallets_only)
    suffix += selected
    G, edges = build(transfers, addresses, frozen)

    nodes = node_table(G)
    edges.to_csv(snapshot / f"network{suffix}_edges.csv", index=False)
    nodes.to_csv(snapshot / f"network{suffix}_nodes.csv", index=False)
    nx.write_graphml(G, snapshot / f"network{suffix}.graphml")

    N, L = G.number_of_nodes(), G.number_of_edges()
    print(f"{snapshot.name}{suffix}: {len(transfers)} transfers -> N = {N} addresses, L = {L} edges, "
          f"<k_out> = {L / max(N, 1):.2f}")
    if N == 0:
        return
    print_structure(G, nodes, addresses)
    print_exits(nodes)
    print(f"wrote network{suffix}_edges.csv, network{suffix}_nodes.csv, network{suffix}.graphml in {snapshot}")
