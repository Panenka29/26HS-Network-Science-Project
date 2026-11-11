import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D
from matplotlib.patches import Circle

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from draw_eth_network import BG, INK, LINK, ROLE_COL, SEED

COL = {**ROLE_COL, "depositor": "#d9c27a"}
THOR = "#bb1144"
RING = 6.0


def graph(E):
    G = nx.DiGraph()
    G.add_weighted_edges_from(E[["src", "dst", "weight"]].itertuples(index=False))
    return G


def radial(G, roots):
    # breadth-first tree from the roots, over the links without their direction; ring = number of links from a root;
    # every node gets a slice of its parent's angle, as wide as its share of the leaves below that parent
    U = G.to_undirected()
    U.add_edges_from(("root", r) for r in roots)
    depth = nx.single_source_shortest_path_length(U, "root")
    children = {}
    for p, c in nx.bfs_edges(U, "root"):
        children.setdefault(p, []).append(c)
    leaves = {}
    for n in sorted(depth, key=depth.get, reverse=True):
        leaves[n] = sum(leaves[c] for c in children.get(n, [])) or 1
    off = 0.0 if len(roots) == 1 else 0.45
    pos, span = {}, {"root": (0.0, 2 * np.pi)}
    for n in sorted(depth, key=depth.get):
        a0, a1 = span[n]
        mid = (a0 + a1) / 2
        pos[n] = (depth[n] - 1 + off) * RING * np.array([np.cos(mid), np.sin(mid)])
        a = a0
        for c in sorted(children.get(n, []), key=leaves.get, reverse=True):
            w = (a1 - a0) * leaves[c] / leaves[n]
            span[c] = (a, a + w)
            a += w
    del pos["root"]
    tree = {frozenset((p, c)) for p, cs in children.items() for c in cs}
    return pos, max(depth.values()) - 1, off, span, tree


def halo(G, comps, r0):
    # the components outside the tree sit on circles around it, largest first, each at the first free spot
    rng = np.random.default_rng(SEED)
    placed, pos = [], {}
    for c in comps:
        r = 0.9 * np.sqrt(len(c)) + 0.4
        rho, spot = r0 + r, None
        while spot is None:
            for a in np.arange(0, 2 * np.pi, 0.5 / rho):
                x, y = rho * np.cos(a), rho * np.sin(a)
                if all(np.hypot(x - px, y - py) >= r + pr for px, py, pr in placed):
                    spot = (x, y)
                    break
            rho += 0.5
        placed.append((*spot, r))
        H = G.subgraph(c).to_undirected()
        if len(c) == 2:
            a = rng.uniform(0, np.pi)
            p = dict(zip(H, [np.array([np.cos(a), np.sin(a)]), -np.array([np.cos(a), np.sin(a)])]))
        else:
            p = nx.kamada_kawai_layout(H, weight=None)
        for n, q in p.items():
            pos[n] = np.array(spot) + 0.85 * r * q
    return pos


def draw(G, role, pos, title, sub, out, rings, off, tree, thor=(), notes=()):
    fig, ax = plt.subplots(figsize=(12.6, 9.77), facecolor=BG)
    ax.set_facecolor(BG)
    for d in range(1, rings + 1):
        ax.add_patch(Circle((0, 0), (d + off) * RING, fill=False, ec="#e3e5e8", lw=0.7, zorder=0))
        ax.text((d + off) * RING, 0, str(d), fontsize=7, color="#8a9099", ha="center", va="center", zorder=5,
                bbox=dict(boxstyle="round,pad=0.15", fc=BG, ec="none"))
    thor = set(thor)
    # a link of the breadth-first tree is drawn darker than a link that joins two branches of it
    placed = set().union(*tree)
    rest = [(u, v) for u, v in G.edges if (u, v) not in thor]
    cross = [(u, v) for u, v in rest if u in placed and v in placed and frozenset((u, v)) not in tree]
    cross_set = set(cross)
    ax.add_collection(LineCollection([(pos[u], pos[v]) for u, v in cross], colors="#e2e5e8", linewidths=0.25, zorder=1))
    ax.add_collection(LineCollection([(pos[u], pos[v]) for u, v in rest if (u, v) not in cross_set],
                                     colors="#b3bac1", linewidths=0.4, zorder=1.5))
    ax.add_collection(LineCollection([(pos[u], pos[v]) for u, v in thor], colors=THOR, linewidths=0.6, alpha=0.75, zorder=2))
    k = dict(G.degree())
    nodes = sorted(G, key=k.get)
    xy = np.array([pos[n] for n in nodes])
    ax.scatter(xy[:, 0], xy[:, 1], s=[min(4.5 + 0.9 * k[n], 170) for n in nodes], c=[COL[role[n]] for n in nodes],
               edgecolors=BG, linewidths=0.25, zorder=3)
    R = np.abs(xy).max()
    for text, p in notes:
        a = np.arctan2(p[1], p[0])
        ax.annotate(text, p, xytext=1.07 * R * np.array([np.cos(a), np.sin(a)]), fontsize=8.5, color=INK, zorder=6,
                    ha="left" if np.cos(a) >= 0 else "right", va="center",
                    arrowprops=dict(arrowstyle="-", color="#6b7280", lw=0.7, shrinkB=2))
    counts = role.loc[list(G)].value_counts().sort_index()
    handles = [Line2D([], [], marker="o", ls="", ms=7, color=COL[r], label=f"{r} ({c:,})") for r, c in counts.items()]
    handles.append(Line2D([], [], color="#b3bac1", lw=1.4, label="link on a shortest way from the middle"))
    handles.append(Line2D([], [], color="#e2e5e8", lw=1.4, label=f"link between two branches ({len(cross):,})"))
    if thor:
        handles.append(Line2D([], [], color=THOR, lw=1.6, label=f"THORChain swap link ({len(thor):,})"))
    ax.legend(handles=handles, loc="lower left", bbox_to_anchor=(-0.02, -0.07), ncol=4, frameon=False, fontsize=9)
    fig.suptitle(title, fontsize=18, fontweight="bold", color="black", y=0.985)
    ax.set_title(sub, fontsize=10.5, color=INK, pad=14)
    ax.set_aspect("equal")
    ax.autoscale()
    ax.margins(0.12, 0.03)
    ax.axis("off")
    fig.subplots_adjust(left=0.02, right=0.98, top=0.89, bottom=0.08)
    fig.savefig(out, dpi=200, facecolor=BG)
    plt.close(fig)
    print("wrote", out)


def polar(r, a):
    return r * np.array([np.cos(a), np.sin(a)])


def main():
    V = pd.read_csv(HERE / "joined_nodes.csv", keep_default_na=False).set_index("address")
    E = pd.read_csv(HERE / "joined_edges.csv")
    role = V.role
    drained = V.index[V.role == "victim"]
    vic_tr, vic_e = [a for a in drained if V.chain[a] == "tron"], [a for a in drained if V.chain[a] == "ethereum"]

    Gtr = graph(E[E.chain == "tron"])
    pos, rings, off, _, tree = radial(Gtr, vic_tr)
    wcc = nx.number_weakly_connected_components(Gtr)
    draw(Gtr, role, pos, "Binance on Tron \u00b7 first 6 days",
         f"N = {len(Gtr):,} addresses \u00b7 L = {Gtr.number_of_edges():,} directed links \u00b7 {wcc} weakly connected component\n"
         "Middle: Binance's drained Tron wallet. Ring = number of links from it, direction ignored.",
         HERE / "network_tron_full.png", rings, off, tree)

    M = graph(E)
    thor = list(E[E.chain == "thorchain"][["src", "dst"]].itertuples(index=False, name=None))
    comps = sorted(nx.weakly_connected_components(M), key=len, reverse=True)
    inside = [c for c in comps if c & set(drained)]
    outside = [c for c in comps if not c & set(drained)]
    pos, rings, off, span, tree = radial(M.subgraph(set().union(*inside)), vic_e + vic_tr)
    pos.update(halo(M, outside, (rings + off) * RING + 2))
    eth_tree = [n for c in inside for n in c if V.chain[n] == "ethereum" and c & set(vic_e)]
    funders = [v for _, v in thor]
    notes = [("Tron, traced\nfrom the theft", polar(2.5 * RING, np.mean(span[vic_tr[0]]))),
             (f"Ethereum, traced\nfrom the theft\n({len(eth_tree)} addresses)", np.mean([pos[n] for n in eth_tree], axis=0)),
             ("THORChain swaps into\nfunders on Ethereum,\nwhich pay FBI addresses", pos[max(set(funders), key=funders.count)]),
             (f"no path to the\ntheft yet ({len(outside)} pieces,\n{sum(map(len, outside))} addresses)", pos[next(iter(outside[0]))])]
    draw(M, role, pos, "Ethereum + Tron + THORChain links \u00b7 Binance case",
         f"N = {len(M):,} addresses \u00b7 L = {M.number_of_edges():,} directed links \u00b7 {len(comps)} weakly connected components, "
         f"the largest with {len(comps[0]):,}\nMiddle: Binance's drained wallets. Ring = number of links from them, direction ignored.",
         HERE / "network_joined_full.png", rings, off, tree, thor, notes)


if __name__ == "__main__":
    main()
