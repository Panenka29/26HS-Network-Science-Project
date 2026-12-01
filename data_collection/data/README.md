# The data: what we have and where

One folder per dataset ("snapshot"). Every snapshot was written by our collection scripts from public blockchain data
and can be rebuilt with them. The scripts follow in a separate commit, into the folder one level up. Download caches
(`cache/`) are not in git.

State: 1 Dec 2026. The final 30-day Binance run is in progress, was struggling with some IP restrictions; its folders are added here when it has been checked.

## In this repository

| Folder | Case | Blockchain | Window | Depth | N | L | What it is |
|---|---|---|---|---|---:|---:|---|
| `bybit/until_2025-03-23T14_fbi_theft_cap20000/` | Bybit | Ethereum | 30 days, 21 Feb to 23 Mar 2025, 14:00 UTC | 3 hops, no binding cap | 9,909 | 19,033 | **the comparison case named in the registration.** Final: its window closed long ago |
| `binance/joined_until_2026-11-12T20/` | Binance | Ethereum, Tron, Bitcoin, joined | 14 days, 29 Oct to 12 Nov 2026, 20:00 UTC | Ethereum 5 hops, Tron 7 hops (500 wallets per hop), Bitcoin no limit | 6,424 | 10,695 | **the Binance network named in the registration** ("preliminary counts"). A draft: the 30-day network replaces it |
| the repository's top folder and `cross_chain/` | Binance | Ethereum, Tron, joined | 6 days, 29 Oct to 4 Nov 2026 | Ethereum 3 hops, Tron 4 hops | 1,066 / 3,839 / 4,946 | 937 / 4,998 / 6,055 | the first shared networks (see the README in the top folder) |

- **Bybit, L:** 19,033 rows in `network_edges.csv`; 9 of them are self-loops (an address paying itself), so 19,024
  links between different addresses.
- **"No binding cap":** the tracer follows at most a set number of wallets per hop (the ones that received the most).
  Here the limit was 20,000 and was never reached, so every wallet that received at least USD 10,000 was followed.
- **The 14-day joined network** was built from five single-chain traces that are not in this repository. Its
  `joined_info.json` names them and holds the counts.

## Files in a trace folder (one blockchain)

| File | Rows | What |
|---|---|---|
| `transfers.csv` | one per transfer | the raw data: transaction, time, sender, receiver, asset, amount, USD at fixed prices, hop |
| `addresses.csv` | one per address | role, label, hop, `expanded` (True: the tracer downloaded this address's outgoing transfers) |
| `network_edges.csv` | one per link i → j | `weight` (USD summed over the transfers), `n_transfers`, `first`, `last`, `assets` |
| `network_nodes.csv` | one per node | role, exit type, hop, k_in, k_out, s_in, s_out |
| `network.graphml` | | the same network for `nx.read_graphml` (a DiGraph) |
| `run_info.json` | | window, settings, number of API calls, counts |
| `skipped_tokens.csv` | one per token | tokens left out (fake tokens, address poisoning) |

The columns of the two network files are explained in the README of the top folder. `transfers.csv`: `tx_hash`, `idx`
(position inside the transaction), `kind` (`native`, `internal` or `token`), `timestamp`, `block`, `src`, `dst`,
`token` (contract address, empty for ETH), `symbol`, `amount`, `usd`, `hop`, `via`.

## Files in a joined folder (several blockchains)

| File | What |
|---|---|
| `joined_edges.csv` | the columns of `network_edges.csv`, plus `chain` (`ethereum`, `tron`, `bitcoin`, or `thorchain` for a swap link) and `source` (the trace or link file the row comes from) |
| `joined_nodes.csv` | `address`, `chain`, `role`, `exit_type`, `label`, `hop`, `hop_trace` (the trace the hop was counted in), `followed`, `held_only`, k_in, k_out, s_in, s_out, `fbi_listed`, `from_theft`, `from_theft_in_time` |
| `joined.graphml` | the same network |
| `joined_info.json` | the inputs, the rules of the join, and every count |

- **A swap link** stands for one swap through THORChain: from the address that paid the deposit to the address that
  received the payout on the other blockchain.
- **Filter by `source` or `chain`** to take a part out again, for example only the Ethereum links.
- **`followed`:** True if we downloaded the address's outgoing transfers. If False, k_out = 0 can simply mean that we
  did not look.
- **`from_theft`:** a directed path leads from one of Binance's drained wallets to this address.
- **`from_theft_in_time`:** the same with every step later in time. Paths in time order are not a lecture topic
  (`[beyond course]`); the column is there for a check and is not needed for the registered question.

## Loading

```python
import networkx as nx
import pandas as pd

G = nx.read_graphml("bybit/until_2025-03-23T14_fbi_theft_cap20000/network.graphml")
nodes = pd.read_csv("bybit/until_2025-03-23T14_fbi_theft_cap20000/network_nodes.csv")
edges = pd.read_csv("binance/joined_until_2026-11-12T20/joined_edges.csv")
```

## Good to know

- **A traced network is connected by construction.** It grows outward from the start addresses, so "more connected
  than chance" needs a comparison with G_rnd.
- **`hop` is counted per trace.** Hop 0 is a start address; on Bybit all 51 FBI-listed addresses are start addresses.
- **USD is rough.** Prices are fixed, and a coin that moves twice is counted on both links: do not add up USD across
  hops.
- **Wording.** Only addresses on the FBI list or in a seed file are "attacker" addresses. Everything else is "traced".

## Collected, not in this repository yet

| What | State |
|---|---|
| Binance, 30 days (29 Oct to 28 Nov 2026): Ethereum, Tron, Bitcoin, the swaps between them, the joined network | the final dataset; run started 1 Dec, comes next |
| Binance, 14 days: single traces of Ethereum (3 and 5 hops), Tron (4, 5, 7 and 8 hops), Bitcoin | tests of depth and cap; the 30-day run replaces them |
| What the parked wallets hold (checked on 5, 6, 9, 13, 15 and 18 Nov), stablecoin freezes | logs |
| A first look at six other EVM blockchains and Solana | counts only; outside the registered dataset |
