# Observed ETH-Exclusive Transaction Network: Binance Case

## 1. Scope and network definition

This report describes an **observed ETH-exclusive transaction network** extracted from the Ethereum address network assembled for the Binance incident. The observation period is **29 October 2026, 20:00 UTC to 4 November 2026, 20:00 UTC**. The source network contains **1,066 addresses and 937 directed address-to-address links**, aggregating transfers in ETH and other tokens.

- **Node:** an Ethereum address with at least one *retained* native ETH transfer link.
- **Directed edge** `i → j`: address `i` sent native ETH to address `j` during the observation period.
- **Edge attributes:** `weight` is the aggregated USD value, converted using fixed prices from 5 November 2026; `n_transfers` counts underlying transfers; `first` and `last` record the earliest and latest observed timestamps (UTC).
- **Asset definition:** only native **ETH** qualifies. **WETH, USDT, USDC, and all other ERC-20 tokens do not count as ETH**, even though they may be transferred on Ethereum.

“ETH-exclusive” is defined **relative to the transactions recorded in this dataset and time window**, not to the entire on-chain history of an address.

## 2. Filtering criteria and construction method

The method uses **strict node-level exclusion**, not merely an ETH-only edge filter. Source edges are already aggregated by ordered address pair, and their `assets` field lists all observed assets on that pair (e.g., `ETH`, `ETH|USDT`, or `USDC`).

1. **Classify each source edge.** Parse `assets` as a set of asset symbols. An edge is *pure ETH* only when the set is exactly `{ETH}`. A mixed edge (`ETH|USDT`, for example) is **not** pure ETH. An empty or unknown asset label is treated conservatively as unverified.
2. **Identify disqualified addresses.** Exclude **both endpoints** of every edge containing any non-ETH asset, whether that edge is mixed or non-ETH-only. Also exclude both endpoints of any edge with an unknown or missing asset label. Importantly, **all edges incident to a disqualified address are removed**, including its otherwise valid ETH transfers.
3. **Retain eligible transfers.** Among the pure-ETH edges, keep only links whose sender **and** receiver are not disqualified. Retain only endpoints of these surviving links, without introducing isolated nodes whose native ETH interactions cannot be confirmed from the retained graph.
4. **Rebuild and analyze the directed graph.** Export the surviving network to GraphML and CSV. Recompute in-degree, out-degree, USD-weighted in-/out-strength, and **normalized, unweighted, directed betweenness centrality** on the *filtered graph*, rather than reusing metrics from the original multi-asset network. Keep an audit table documenting why each source address was retained or excluded.

In mathematical terms, if `B` denotes addresses incident to a non-ETH or unverified edge, then the retained edge set is

`E_ETH = {(u, v) in E : assets(u, v) = {ETH}, u not in B, v not in B}`,

and the retained node set is precisely the set of endpoints of `E_ETH`.

## 3. Results

| Measure | Value |
|---|---:|
| Original nodes / directed edges | 1,066 / 937 |
| Pure-ETH source edges, before node exclusion | 715 |
| Mixed ETH + other-asset edges | 34 |
| Non-ETH-only edges | 188 |
| Edges with unknown asset labels | 0 |
| Addresses incident to a non-ETH asset edge | 179 |
| **Retained nodes / directed edges** | **849 / 625** |
| Weakly connected components (WCCs) | 224 |
| Nodes in the largest WCC | 38 (4.5% of retained nodes) |
| Directed density `L / [N(N − 1)]` | 0.000868 |

The surviving nodes have the following source-assigned roles: **608 seeds**, **233 funders**, **4 traced addresses**, and **4 exits**. These roles reflect the original collection and labeling procedure; a `funder` or `traced` node is **not automatically an attacker-controlled wallet**.

## 4. Interpretation of the two visualizations

### Figure 1 — Full ETH-exclusive network (`eth_exclusive_full.png`)

This plot contains **all 849 retained addresses and 625 directed links**. The many disconnected groups are consistent with the **224 WCCs** and the very low network density. Thus, the observed ETH-only activity does **not** form one well-connected flow network. Instead, it appears as many separate local transfer structures within this dataset.

Colors encode the original node roles: **orange = seed**, **blue = traced**, **grey-green = funder**, and **purple = exit**. Node size increases with degree and betweenness centrality; edge thickness increases with the aggregated USD value. A force-directed (spring) layout places more connected addresses closer together, but geometric distances are **not** geographic or chronological distances. To avoid visual clutter, the full PNG does **not** draw arrowheads; the underlying GraphML still preserves transaction directions. Only selected structurally prominent addresses are labeled.

**Interpretation:** this figure is useful for assessing global fragmentation and the distribution of labeled address roles. Apparent visual hubs may be driven by degree (many counterparties), and should not be interpreted as demonstrated laundering intermediaries solely from the drawing.

### Figure 2 — Largest weakly connected component (`eth_exclusive_largest_wcc.png`)

This plot isolates the **largest WCC, containing 38 addresses**, or approximately **4.5%** of the filtered network. A WCC connects nodes **when edge directions are ignored**; it does not imply that ETH can travel along a directed path between every pair of nodes. The same color and size conventions apply, and selected prominent addresses are labeled. In this smaller plot, arrowheads can be displayed, making the direction of observed transfers easier to inspect.

**Interpretation:** the component provides a more readable view of one local transfer structure, where branching, incoming funders, and potential intermediary positions can be examined. However, this component is **not representative of the whole network by size**, since 95.5% of retained nodes are elsewhere. Visual proximity or a sequence of arrows also does **not** by itself establish a time-consistent movement of the same funds.

## 5. Relevance to the research question and limitations

The filtered graph is suitable for an initial **structural analysis of observed native-ETH transfers**. In particular, betweenness and degree can help identify addresses worthy of closer investigation. In this snapshot, only the two highest-ranked addresses in the reported betweenness table have small non-zero values (approximately `0.000003` and `0.000001`); prominent high-out-degree funders can still have **zero betweenness**, so high degree should not be equated with brokerage.

Several qualifications are important:

- **Limited observation:** upstream transactions into funder nodes, many outgoing transactions from exit nodes, transactions below collection thresholds, and activity on other chains were not comprehensively observed. Therefore, an address's apparent ETH exclusivity is **not proof of lifetime ETH-only behavior**.
- **No verified temporal paths:** the `first`/`last` fields summarize transfers per aggregated edge. Adjacent edges do not necessarily correspond to causally or temporally valid paths for the same funds. Transaction-level hashes and timestamps would be needed for stronger flow tracing.
- **Filtering changes the research scope:** DEX, bridge, exchange, or token-related activity may be removed precisely because it involves other assets. This graph should **not** be used alone to estimate cross-chain exits or the full laundering process.
- **No causal or statistical claim yet:** centrality alone does not establish criminal control or show that funds concentrate through intermediaries *more than expected by chance*. That hypothesis requires a suitable degree-preserving or otherwise justified null model and a comparison with randomized networks.

## 6. Reproducibility

- `eth_exclusive.graphml` — filtered directed graph, suitable for Gephi or NetworkX.
- `eth_exclusive_nodes.csv` and `eth_exclusive_edges.csv` — retained nodes/edges and computed attributes.
- `node_filter_audit.csv` — address-level exclusion decisions and observed non-ETH assets.
- `eth_exclusive_full.png` and `eth_exclusive_largest_wcc.png` — static visualizations described above.
- `eth_exclusive_interactive.html` — optional interactive visualization with address/edge details.

**Source of counts:** the supplied Chinese results report (`report_zh.md`). **Visual encodings and plotting behavior:** the accompanying `visualize_eth_exclusive.py` implementation. These descriptions are based on the report and visualization code; the PNG figures themselves were not provided for direct visual inspection.
