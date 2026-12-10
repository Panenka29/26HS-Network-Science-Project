# FBI-seeded Ethereum network, Binance hack (first 6 days)

**The final data (30 days, three blockchains) and the code are in `data_collection/`.** Start with
`data_collection/data/README.md`: what data there is and how to load it. `data_collection/README.md` explains the
pipeline and how to run it. **The tables of a), b) and c) are in `analysis/`:** start with
`analysis/output/30d/tables.md`. This page describes the first networks we shared (29 Oct to 4 Nov 2026).

## What I have found so far

- **Window:** 29 Oct 2026, 20:00 UTC to 4 Nov 2026, 20:00 UTC.
- **Start:** 629 seed addresses: the FBI's 608 Ethereum addresses (alert of 31 Oct) plus 22 attacker
  addresses from public write-ups (1 is on both lists). 622 of them appear in the network.
- **Tracing:** from each seed, the money is followed hop by hop. A wallet is followed if it received at
  least USD 10,000 from traced addresses (at most 500 per hop). For seeds, their incoming transfers are
  downloaded too, so the wallets that paid them appear.
- **Transfers:** ETH and 89 real tokens (USDT, USDC, Aave tokens, …), at least USD 1 each. Fake tokens
  are skipped.
- **Network:** a node is an address; a directed link i → j means i paid j at least once in the window.
  N = 1,066, L = 937, 218 weakly connected components.
- **Nodes by role:** 622 seed, 257 funder, 149 exit, 33 traced, 3 victim, 2 excluded.

## Loading

```python
import networkx as nx
import pandas as pd

G = nx.read_graphml("network.graphml")      # a DiGraph; node ids are the addresses
nodes = pd.read_csv("network_nodes.csv")
edges = pd.read_csv("network_edges.csv")
fbi = pd.read_csv("fbi_coverage.csv")
```

`network.graphml` holds the same links and attributes as the two CSV files, except the degree and
strength columns (k_in, k_out, s_in, s_out), which are only in `network_nodes.csv`.

## `network_edges.csv` (937 rows, one per link)

| Column | Meaning |
|---|---|
| `src` | address that paid |
| `dst` | address that received |
| `weight` | total USD of all transfers src → dst in the window, at fixed prices of 5 Nov 2026 |
| `n_transfers` | number of single transfers behind the link |
| `first`, `last` | time of the first and last transfer (UTC) |
| `assets` | what was sent, e.g. `ETH` or `ETH\|USDT` (several assets joined by `\|`) |

## `network_nodes.csv` (1,066 rows, one per address)

| Column | Meaning |
|---|---|
| `address` | Ethereum address |
| `role` | `seed`: starting address (FBI list or public write-ups) · `traced`: plain wallet that received traced money · `funder`: paid into a seed but never received traced money · `exit`: a service, not followed (see `exit_type`) · `victim`: Binance's drained wallets · `excluded`: known non-attacker address from the seed file |
| `exit_type` | for exits: `dex` (DEX pool or router), `busy` (bot or swap solver, more than 5,000 transactions), `lending` (e.g. Aave), `bridge`, `exchange`, `token` (token contract), `contract` (unnamed contract), `named` (labelled service), `burn` (the address 0x000…000) |
| `label` | public name from Blockscout or Dune's exchange list, e.g. `PoolManager`; empty for most wallets |
| `hop` | −1: paid into a seed · 0: seed · 1, 2: steps after a seed |
| `frozen` | stablecoin frozen at this address in the window: `USDT` (by Tether), `USDC` (by Circle), or both; empty if none (15 nodes have one) |
| `deposit_like` | True for a traced wallet that pays only exchanges (probably an exchange deposit address); none in this snapshot |
| `k_in`, `k_out` | in- and out-degree (number of addresses that paid it / that it paid) |
| `s_in`, `s_out` | in- and out-strength: USD received / paid, summed over its links |

## `fbi_coverage.csv` (608 rows, one per FBI Ethereum address)

| Column | Meaning |
|---|---|
| `address` | the FBI-listed address |
| `chain` | always `ethereum` |
| `in_baseline` | its role in the network traced from the 22 public addresses only: `seed`, `traced`, or empty if that trace never reached it (602 empty, 5 traced, 1 seed) |
| `in_fbi_network` | True if it appears in this network (all 608) |
| `connected_to_public_seeds` | True if it sits in the same weakly connected component as a public address (6 of 608) |
| `k_in`, `k_out`, `s_in`, `s_out` | as in `network_nodes.csv` (USD rounded) |
| `c_B_rank` | rank of its betweenness c_i^B among all 1,066 nodes (1 = highest; tied nodes share the lowest number). c_i^B is unnormalised, as in the lecture, on the unweighted directed network |
| `senders` | what kind of address paid it: `funder`, `public seed`, `traced`, `dex`, `exchange`, `named` (several joined by `\|`) |

## ETH-only network: `network_eth_edges.csv`, `network_eth_nodes.csv`, `network_eth.graphml`

- **Rule:** every native-ETH transfer is kept. Token transfers are left out (also WETH and WBETH).
  No address is removed for having touched a token.
- **Network:** N = 926, L = 749, 218 weakly connected components, the largest with 97 nodes.
- **Columns:** as in the two files above. `weight`, `s_in` and `s_out` count ETH only (in USD, at
  2,390 per ETH), `assets` is always `ETH`, and the degrees are recomputed.
- **Two more node columns:** `other_assets` lists the tokens the address sent or received in our data
  (joined by `|`, empty if none). `other_usd` is their USD, received and sent added.
- **Strict version:** keeping only nodes with an empty `other_assets` gives the ETH-exclusive network
  again (N = 849, L = 625).
- **Built by:** `python build_eth_network.py`, from `transfers.csv` in this folder.
- **`transfers.csv`** (3,403 rows, one per transfer in the window): `tx_hash` · `idx` (position inside the
  transaction) · `kind` (`native`, `internal` or `token`) · `timestamp` · `block` · `src` · `dst` · `token`
  (contract address, empty for ETH) · `symbol` · `amount` (in units of the asset) · `usd` (at the fixed prices) ·
  `hop` · `via`. The network files sum these transfers per pair `src` → `dst`.
- **Figures:** `python draw_eth_network.py` draws `network_eth_full.png` and `network_eth_largest_wcc.png`.

## Good to know for the team imo

- **Zeros by construction:** the incoming transfers of funders and the outgoing transfers of exits were not
  downloaded. So all 257 funders have k_in = 0 and most exits have k_out = 0 because of how the data was
  collected, not because of what happened.
- **The FBI addresses barely send:** 607 of the 608 have k_out = 0 in the window. So 607 share
  `c_B_rank` 41 (c_i^B = 0); only 40 nodes in the whole network have c_i^B > 0.
- **Not every node is a wallet:** for a wallet-only network, keep `role` in `seed` and `traced`.
- **USD is rough:** prices are fixed (5 Nov 2026). A coin that moves twice is counted on both links, so
  don't add up USD across hops.
- **Wording:** only seeds (FBI list or public write-ups) count as attacker addresses; everything else
  is "traced". You guys have to decide if we agree with traced.

## Across chains: `cross_chain/`

- **What:** the Tron network, the THORChain swaps that carry money from Tron into Ethereum, and all three
  joined into one network.
- **Window:** the same first 6 days. On Tron the money is followed for 4 hops from Binance's drained Tron wallet.
- **Joined network:** N = 4,946, L = 6,055, 161 weakly connected components, the largest with 4,199 nodes.
- **Path from the theft:** 272 of the 608 FBI addresses have a path from one of Binance's 4 drained wallets
  (on Ethereum alone: 6).

| File | What it is |
|---|---|
| `tron_edges.csv`, `tron_nodes.csv` | The Tron network (N = 3,839, L = 4,998). Same columns as `network_edges.csv` and `network_nodes.csv`. The assets are USDT and TRX. |
| `thorchain_links.csv` | 120 links, one per pair (Tron address that paid into a THORChain swap → Ethereum address the swap paid out to). `weight`: USD paid out · `n_transfers`: number of swaps (1,340 in all) · `first`: first deposit · `last`: last payout. |
| `joined_edges.csv`, `joined_nodes.csv`, `joined.graphml` | The joined network. |
| `followed.csv` | The addresses the tracer followed, on both chains. |
| `build_joined_network.py` | Builds the three joined files from the files in this repository: `python cross_chain/build_joined_network.py`. |
| `draw_chains.py`, `network_tron_full.png`, `network_joined_full.png` | Two figures: `python cross_chain/draw_chains.py`. Middle = the drained wallets, ring = number of links from them (direction ignored). |

**Columns of the joined files, beyond those above**

| Column | Meaning |
|---|---|
| `chain` (edges) | `ethereum`, `tron`, or `thorchain` for a swap link from Tron into Ethereum |
| `chain` (nodes) | `ethereum` or `tron` |
| `role` | as above, plus `depositor`: a Tron address that paid into a swap but is not in our Tron network (41 of them) |
| `k_in`, `k_out`, `s_in`, `s_out` | recomputed on the joined network |
| `followed` | True if the tracer downloaded this address's outgoing transfers. If False, k_out = 0 can simply mean that we did not look |
| `from_theft` | True if a chain of links in the right direction leads from a drained wallet to this address |

**Good to know**

- **`hop` is counted on each chain separately.** A hop on Tron and a hop on Ethereum are not the same step.
- **A path is not proof.** `from_theft` checks direction only, not amounts and not time order.
- **USD on swap links is rough.** A swap with several depositors is counted once for each of them.
