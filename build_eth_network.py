import argparse
from pathlib import Path

import networkx as nx
import pandas as pd
#Lazy handling just paste everything at root
HERE = Path(__file__).resolve().parent
TRANSFERS = HERE / "transfers.csv"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--transfers", type=Path, default=TRANSFERS)
    args = p.parse_args()

    T = pd.read_csv(args.transfers, dtype={"idx": str, "via": str})
    V = pd.read_csv(HERE / "network_nodes.csv", keep_default_na=False)
    eth, tokens = T[T.symbol == "ETH"], T[T.symbol != "ETH"]

    # one link per pair src -> dst, summed over its native-ETH transfers only
    edges = (eth.groupby(["src", "dst"])
             .agg(weight=("usd", "sum"), n_transfers=("usd", "size"), first=("timestamp", "min"), last=("timestamp", "max"))
             .reset_index().round({"weight": 2}).assign(assets="ETH"))
    G = nx.DiGraph()
    for r in edges.itertuples(index=False):
        G.add_edge(r.src, r.dst, weight=r.weight, n_transfers=int(r.n_transfers), first=r.first, last=r.last, assets=r.assets)

    # per address: which tokens it sent or received, and their USD, both directions added
    ends = pd.concat([tokens[["src", "symbol", "usd"]].set_axis(["address", "symbol", "usd"], axis=1),
                      tokens[["dst", "symbol", "usd"]].set_axis(["address", "symbol", "usd"], axis=1)])
    other = ends.groupby("address").agg(other_assets=("symbol", lambda s: "|".join(sorted(set(s)))), other_usd=("usd", "sum"))

    nodes = V[V.address.isin(set(G))].drop(columns=["k_in", "k_out", "s_in", "s_out"]).join(other, on="address")
    nodes = nodes.fillna({"other_assets": "", "other_usd": 0.0}).round({"other_usd": 2})
    for col, deg in [("k_in", G.in_degree()), ("k_out", G.out_degree()),
                     ("s_in", G.in_degree(weight="weight")), ("s_out", G.out_degree(weight="weight"))]:
        nodes[col] = nodes.address.map(dict(deg))
    nodes = nodes.round({"s_in": 2, "s_out": 2})
    first = ["address", "role", "exit_type", "label", "hop", "frozen", "deposit_like", "k_in", "k_out", "s_in", "s_out"]
    nodes = nodes[first + ["other_assets", "other_usd"]]
    for r in nodes.itertuples(index=False):
        G.nodes[r.address].update(role=r.role, exit_type=r.exit_type, label=r.label, hop=int(r.hop), frozen=r.frozen,
                                  deposit_like=bool(r.deposit_like), other_assets=r.other_assets, other_usd=float(r.other_usd))

    edges.to_csv(HERE / "network_eth_edges.csv", index=False)
    nodes.to_csv(HERE / "network_eth_nodes.csv", index=False)
    nx.write_graphml(G, HERE / "network_eth.graphml")

    N, L = G.number_of_nodes(), G.number_of_edges()
    wcc = sorted(nx.weakly_connected_components(G), key=len, reverse=True)
    print(f"{len(eth)} of {len(T)} transfers are native ETH -> N = {N}, L = {L}, "
          f"{len(wcc)} weakly connected components (largest {len(wcc[0])})")
    print("nodes by role:", nodes.role.value_counts().to_dict())
    print(f"nodes with no other asset in the data: {int((nodes.other_assets == '').sum())}; "
          f"with other assets under USD 100: {int(((nodes.other_assets != '') & (nodes.other_usd < 100)).sum())}")
    print("wrote network_eth_edges.csv, network_eth_nodes.csv, network_eth.graphml in", HERE)


if __name__ == "__main__":
    main()
