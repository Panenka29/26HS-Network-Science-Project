import argparse
from pathlib import Path

import networkx as nx
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SNAP = ROOT.parent / "data_collection" / "data" / "binance"
EDGE_COLS = ["src", "dst", "weight", "n_transfers", "first", "last", "assets"]


def refresh(snap):
    # copies the Tron network, and turns the THORChain payouts into one link per pair (Tron depositor -> Ethereum recipient)
    tron = snap / "tron_until_2026-11-04T20"
    eth = snap / "until_2026-11-04T20_fbi"
    pd.read_csv(tron / "network_edges.csv").to_csv(HERE / "tron_edges.csv", index=False)
    pd.read_csv(tron / "network_nodes.csv", keep_default_na=False).to_csv(HERE / "tron_nodes.csv", index=False)
    TH = pd.read_csv(eth / "thorchain_into_eth.csv")
    TH = TH[TH.deposit_chain == "tron"]
    L = TH.assign(src=TH.deposit_senders.astype(str).str.split(r"[|;, ]+")).explode("src").rename(columns={"recipient": "dst"})
    L = (L.groupby(["src", "dst"]).agg(weight=("usd", "sum"), n_transfers=("usd", "size"), first=("deposit_time", "min"), last=("timestamp", "max"))
         .reset_index().round({"weight": 2}).assign(assets="ETH"))
    L[EDGE_COLS].to_csv(HERE / "thorchain_links.csv", index=False)
    A = pd.concat([pd.read_csv(f / "addresses.csv", dtype=str)[["address", "expanded"]] for f in (eth, tron)])
    A[A.expanded == "True"][["address"]].sort_values("address").to_csv(HERE / "followed.csv", index=False)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--from-snapshots", action="store_true", help="first rebuild tron_*.csv, thorchain_links.csv and followed.csv from data_collection")
    args = p.parse_args()
    if args.from_snapshots:
        refresh(SNAP)

    parts = {"ethereum": (ROOT / "network_edges.csv", ROOT / "network_nodes.csv"), "tron": (HERE / "tron_edges.csv", HERE / "tron_nodes.csv")}
    E = [pd.read_csv(e).assign(chain=c) for c, (e, _) in parts.items()]
    E.append(pd.read_csv(HERE / "thorchain_links.csv").assign(chain="thorchain"))
    E = pd.concat(E)[EDGE_COLS + ["chain"]]
    V = pd.concat([pd.read_csv(v, keep_default_na=False).assign(chain=c) for c, (_, v) in parts.items()])
    V = V[["address", "chain", "role", "exit_type", "label", "hop"]]

    G = nx.DiGraph()
    G.add_weighted_edges_from(E[["src", "dst", "weight"]].itertuples(index=False))
    # a Tron depositor that the Tron trace did not reach is in no node file; it gets role depositor
    extra = sorted(set(G) - set(V.address))
    V = pd.concat([V, pd.DataFrame({"address": extra, "chain": "tron", "role": "depositor", "exit_type": "", "label": "", "hop": ""})])
    for col, deg in [("k_in", G.in_degree()), ("k_out", G.out_degree()), ("s_in", G.in_degree(weight="weight")), ("s_out", G.out_degree(weight="weight"))]:
        V[col] = V.address.map(dict(deg))
    V = V.round({"s_in": 2, "s_out": 2})
    V["followed"] = V.address.isin(set(pd.read_csv(HERE / "followed.csv").address))
    # from_theft: a chain of links in the right direction leads from one of Binances drained wallets to this address
    drained = list(V.address[V.role == "victim"])
    reached = set(drained).union(*(nx.descendants(G, d) for d in drained))
    V["from_theft"] = V.address.isin(reached)

    E.to_csv(HERE / "joined_edges.csv", index=False)
    V.to_csv(HERE / "joined_nodes.csv", index=False)
    for r in E.itertuples(index=False):
        G.edges[r.src, r.dst].update(n_transfers=int(r.n_transfers), first=r.first, last=r.last, assets=r.assets, chain=r.chain)
    for r in V.itertuples(index=False):
        G.nodes[r.address].update(chain=r.chain, role=r.role, exit_type=r.exit_type, label=r.label, hop=str(r.hop),
                                  followed=bool(r.followed), from_theft=bool(r.from_theft))
    nx.write_graphml(G, HERE / "joined.graphml")

    wcc = sorted(nx.weakly_connected_components(G), key=len, reverse=True)
    fbi = set(pd.read_csv(ROOT / "fbi_coverage.csv").address)
    print(f"joined: N = {len(G):,}, L = {G.number_of_edges():,}, {len(wcc)} weakly connected components (largest {len(wcc[0]):,})")
    print("links by chain:", E.chain.value_counts().to_dict(), "| nodes by chain:", V.chain.value_counts().to_dict())
    print("nodes by role:", V.role.value_counts().to_dict())
    print(f"drained wallets: {len(drained)} | addresses with a path from the theft: {len(reached):,} | "
          f"FBI addresses among them: {len(fbi & reached)} of {len(fbi)} | followed by the tracer: {int(V.followed.sum()):,}")


if __name__ == "__main__":
    main()
