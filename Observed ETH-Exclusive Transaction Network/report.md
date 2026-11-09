# ETH-Exclusive Transaction Network — Binance Case

## 1. Goal and data

We built a smaller network based on David's original Binance-related Ethereum transaction network. As we discussed today, the goal is to focus on **native ETH transfers only**, without addresses that were also involved in other crypto assets in our dataset.

Same as original data, the data covers **29 October–4 November 2026** (20:00 UTC to 20:00 UTC).

- **Node:** an Ethereum address.
- **Directed edge (A → B):** address A sent ETH to address B.
- **Edge weight:** total transfer value in USD, based on fixed prices from 5 November 2026.

## 2. How is the network filtered

We applied a **strict node-level filter**, not just an edge filter:

1. **Check the asset type of each edge.** We keep an edge only if its asset label is exactly `ETH`. For example, `ETH` qualifies, but `ETH|USDT`, `USDT`, and `WETH` do not.
2. **Remove addresses involved in other assets.** If an address appears on *any* recorded edge involving a non-ETH asset, we remove that entire address — including its ETH transfers. Unknown asset labels also lead to exclusion.
3. **Keep only valid ETH connections.** Both ends of a retained edge must pass the filter. Addresses with no remaining ETH connection are not included.
4. **Build the new directed network** and recalculate network measures such as degree and betweenness centrality.

**Important:** “ETH-exclusive” means *ETH-only in the transactions we collected*. It does **not** mean that these addresses have never used other assets outside our data or time period.

## 3. Original vs. ETH-exclusive network

| Measure | Original network | ETH-exclusive network | Change |
|---|---:|---:|---:|
| Nodes (addresses) | 1,066 | **849** | −217 (−20.4%) |
| Directed edges | 937 | **625** | −312 (−33.3%) |
| Weakly connected components | 218 | **224** | +6 |
| Average degree (`2L/N`) | 1.76 | **1.47** | −16.4% |
| Network density | 0.000825 | **0.000868** | Slightly higher |

Before removing nodes, the original data contained **715 ETH-only edges**, **34 mixed-asset edges**, and **188 non-ETH edges**. **179 addresses** were marked for exclusion because of non-ETH activity. In total, **217 addresses** are absent from the final network, including those left with no valid ETH edges.

The largest weakly connected component in the filtered network has **38 nodes** (about **4.5%** of its nodes).

## 4. What the two visualizations show

### Figure 1 — Full ETH-exclusive network (`eth_exclusive_full.png`)

This figure shows **all 849 nodes and 625 ETH transfer links**. The network is split into many separate groups. Colors indicate address roles: **orange = seed**, **grey-green = funder**, **blue = traced**, and **purple = exit**. Larger nodes indicate more connections and/or higher betweenness; thicker edges indicate higher USD transfer values. Arrows are hidden to make the image clearer.

**Main point:** ETH-only activity appears in many small groups. This figure shows the overall pattern, not individual money routes.

### Figure 2 — Largest connected group (`eth_exclusive_largest_wcc.png`)

This figure shows the **largest weakly connected component (38 nodes)**. It is easier to spot branches and possible intermediate addresses. “Weakly connected” means connected *if we ignore the direction of transfers*.

**Main point:** It helps us inspect one part of the network, but this group contains only **4.5%** of all retained addresses.

## 5. Why does the ETH-exclusive network look so different from the original?

There are three possible reasons:

1. **We remove whole addresses, not just non-ETH edges.** If a highly connected address used both ETH and USDT, all its ETH links are also removed. This can change the network structure a lot.
2. **More edges are removed than nodes.** We lose **33.3% of edges** but only **20.4% of nodes**.
3. **The layouts are different.** The plotting algorithm moves nodes when the graph changes. For a fair visual comparison, we should use the same node positions in both graphs.

The original image has many overlapping lines. The filter removes connections, but **visual appearance alone is not enough** to measure the change. For example, network density actually increases slightly because the total number of nodes is smaller.

## 6. Limits and next steps

This network covers only the transactions collected in this time window. Some transfers and activity on other blockchains are missing. The filter also removes many addresses involved in exchanges, swaps, or bridges. As edges combine multiple transfers, a path in the graph does not prove that the same funds followed that route in time.

Next, we can compare **degree and betweenness centrality** across both networks to find potentially important addresses. To test our research hypothesis, we would also need to check transaction timestamps and compare results with a random-network baseline.
