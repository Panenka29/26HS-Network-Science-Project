from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd
from matplotlib.patches import Patch

SEED = 26
HERE = Path(__file__).resolve().parent
ROLE_COL = {"seed": "#ca7854", "funder": "#8ba5a2", "traced": "#557ab6", "exit": "#946db1",
            "victim": "#33363d", "excluded": "#b5b8bd"}
BG, LINK, INK = "#fcfcfb", "#c9ced2", "#1c2430"
N_LABELS = 10


def short(a):
    return a[:8] + "..." + a[-4:]


def packed(G):
    # every component gets its own layout inside a circle of radius ~ sqrt(its size), the largest twice that;
    # the circles are placed largest first, each at the first free spot along a spiral from the middle
    rng = np.random.default_rng(SEED)
    comps = sorted(nx.weakly_connected_components(G), key=len, reverse=True)
    placed, pos = [], {}
    for i, c in enumerate(comps):
        r, t = (2 if i == 0 else 1) * (0.9 * np.sqrt(len(c)) + 0.4), 0.0
        while True:
            x, y = 0.3 * t * np.cos(t), 0.3 * t * np.sin(t)
            if all(np.hypot(x - px, y - py) >= r + pr for px, py, pr in placed):
                break
            t += 0.05
        placed.append((x, y, r))
        H = G.subgraph(c).to_undirected()
        if len(c) == 2:
            # a pair is drawn at a random angle
            a = rng.uniform(0, np.pi)
            p = dict(zip(H, [np.array([np.cos(a), np.sin(a)]), -np.array([np.cos(a), np.sin(a)])]))
        else:
            p = nx.kamada_kawai_layout(H, weight=None)
        for n, q in p.items():
            pos[n] = np.array([x, y]) + 0.85 * r * q
    return pos


def draw(G, V, pos, title, sub, out, labelled, arrows, base=34, step=7, lw=1.0):
    fig, ax = plt.subplots(figsize=(12.6, 9.77), facecolor=BG)
    ax.set_facecolor(BG)
    k = dict(G.degree())
    size = [base + step * k[n] for n in G]
    # link width grows with log10 of the USD on the link: at lw = 1, USD 1 => 0.5, USD 1 m => 2.3, USD 100 m => 2.9
    width = [lw * (0.5 + 0.3 * np.log10(max(d["weight"], 1))) for _, _, d in G.edges(data=True)]
    if arrows:
        nx.draw_networkx_edges(G, pos, ax=ax, edge_color=LINK, width=width, arrows=True, arrowsize=11, arrowstyle="-|>",
                               connectionstyle="arc3,rad=0.06", node_size=size)
    else:
        nx.draw_networkx_edges(G, pos, ax=ax, edge_color=LINK, width=width, arrows=False)
    nx.draw_networkx_nodes(G, pos, ax=ax, node_size=size, node_color=[ROLE_COL[V.role[n]] for n in G],
                           edgecolors=BG, linewidths=0.8)
    for n in labelled:
        ax.annotate(short(n), pos[n], xytext=(6, 5), textcoords="offset points", fontsize=7.5, color=INK)
    roles = V.role.loc[list(G)].value_counts().sort_index()
    ax.legend(handles=[Patch(color=ROLE_COL[r], label=f"{r} ({c})") for r, c in roles.items()],
              loc="lower left", bbox_to_anchor=(-0.02, -0.06), ncol=3, frameon=False, fontsize=10)
    fig.suptitle(title, fontsize=18, fontweight="bold", color="black", y=0.985)
    ax.set_title(sub, fontsize=11.5, color=INK, pad=18)
    ax.axis("off")
    fig.subplots_adjust(left=0.03, right=0.97, top=0.88, bottom=0.07)
    fig.savefig(out, dpi=200, facecolor=BG)
    plt.close(fig)
    print("wrote", out)


def main():
    E = pd.read_csv(HERE / "network_eth_edges.csv")
    V = pd.read_csv(HERE / "network_eth_nodes.csv", keep_default_na=False).set_index("address")
    G = nx.DiGraph()
    G.add_weighted_edges_from(E[["src", "dst", "weight"]].itertuples(index=False))
    N, L = G.number_of_nodes(), G.number_of_edges()
    k = pd.Series(dict(G.degree()))
    c_B = pd.Series(nx.betweenness_centrality(G, normalized=False))

    draw(G, V, packed(G), "Observed ETH-only network · Binance case",
         f"N = {N} addresses · L = {L} directed ETH transfer links",
         HERE / "network_eth_full.png", list(k.nlargest(N_LABELS).index), arrows=False, base=16, step=4, lw=0.55)

    wcc = max(nx.weakly_connected_components(G), key=len)
    H = G.subgraph(wcc)
    pos = nx.kamada_kawai_layout(H.to_undirected(), weight=None)
    cyc = sum(len(c) for c in nx.strongly_connected_components(H) if len(c) > 1)
    print(f"largest WCC: N = {len(H)}, L = {H.number_of_edges()}, nodes with c_B > 0: {int((c_B[list(H)] > 0).sum())}, "
          f"on a directed cycle: {cyc}, USD m on links: {sum(d['weight'] for _, _, d in H.edges(data=True)) / 1e6:,.0f}")
    draw(H, V, pos, "Largest weakly connected component · ETH-only",
         f"N = {len(H)} addresses · L = {H.number_of_edges()} directed ETH transfer links",
         HERE / "network_eth_largest_wcc.png", list(c_B[list(H)].nlargest(N_LABELS).index), arrows=True)


if __name__ == "__main__":
    main()
