# The data: what we have and where

One folder per dataset ("snapshot"). Every snapshot was written by our collection scripts (the folder one level up)
from public blockchain data and can be rebuilt with them. Their README says what each file holds (section 3) and
how to read the network (section 6). Download caches (`cache/`) are not in git.

State: 8 Dec 2026. The final 30-day Binance dataset is complete.

## In this repository

| Folder | Case | Blockchain | Window | Depth | N | L | What it is |
|---|---|---|---|---|---:|---:|---|
| `binance/joined_until_2026-11-28T20/` | Binance | Ethereum, Tron, Bitcoin, joined | 30 days, 29 Oct to 28 Nov 2026, 20:00 UTC | the six traces below | 17,959 | 29,723 | **the final Binance network.** It replaces the 14-day draft |
| `bybit/until_2025-03-23T14_fbi_theft_cap20000/` | Bybit | Ethereum | 30 days, 21 Feb to 23 Mar 2025, 14:00 UTC | 3 hops, no binding cap | 9,909 | 19,033 | **the comparison case named in the registration.** Final: its window closed long ago |
| `binance/joined_until_2026-11-12T20/` | Binance | Ethereum, Tron, Bitcoin, joined | 14 days, 29 Oct to 12 Nov 2026, 20:00 UTC | Ethereum 5 hops, Tron 7 hops (500 wallets per hop), Bitcoin no limit | 6,424 | 10,695 | the Binance network named in the registration ("preliminary counts"); a draft |
| the repository's top folder and `cross_chain/` | Binance | Ethereum, Tron, joined | 6 days, 29 Oct to 4 Nov 2026 | Ethereum 3 hops, Tron 4 hops | 1,066 / 3,839 / 4,946 | 937 / 4,998 / 6,055 | the first shared networks (see the README in the top folder) |

- **`bybit/until_2025-03-23T14/`** holds only `thorchain_vaults.csv`: the THORChain vaults found in an earlier Bybit
  trace (the rest of that trace is not in the repository). Every network build reads the `thorchain_vaults.csv` of all
  `until_*` folders and counts those addresses as bridge exits, so the file stays.

**The six traces of the final Binance network** (in `binance/`, all in the 30-day window):

| Folder | Blockchain | Starts from | Depth | N | L |
|---|---|---|---|---:|---:|
| `until_2026-11-28T20_fbi_theft/` | Ethereum | the 3 drained wallets and 629 seed addresses | up to 20 hops, at most 500 wallets per hop | 1,246 | 1,315 |
| `tron_until_2026-11-28T20_hops7_cap2000/` | Tron | the drained wallet and 3 seed addresses | 7 hops, at most 2,000 wallets per hop | 7,688 | 13,796 |
| `bitcoin_until_2026-11-28T20_fbi/` | Bitcoin | the drained wallet and 25 seed addresses (51 outputs) | no hop limit; at most 5,000 followed transactions (not reached) | 42 | 51 |
| `bitcoin_until_2026-11-28T20_tron_swaps/` | Bitcoin | the payouts of the swaps from Tron into Bitcoin (150 outputs) | no hop limit; at most 5,000 followed transactions (not reached) | 487 | 665 |
| `until_2026-11-28T20_tron_swaps/` | Ethereum | the 76 addresses paid by swaps from Tron into Ethereum | 3 hops | 264 | 353 |
| `bitcoin_until_2026-11-28T20_eth_swaps/` | Bitcoin | the payouts of the swaps from Ethereum into Bitcoin (7,046 outputs) | no hop limit; at most 50,000 followed transactions (not reached) | 8,365 | 13,853 |

**Also in `binance/`:**

| File | What |
|---|---|
| `seeds.csv` | the 677 addresses of the seed lists (646 on Ethereum, 26 on Bitcoin, 4 on Tron, 1 on Solana), with chain, role, source (the FBI's alert of 31 Oct, public reports) and evidence: 658 with the role `attacker`, 5 drained wallets (`victim`), 2 attacker contracts and 12 excluded addresses |
| `freezes.csv` | every USDT and USDC freeze on Ethereum in the 30-day window (124), by the two issuers; not only freezes of addresses in our networks |
| `freezes_tron.csv` | whether a watched Tron wallet is on USDT's blacklist, checked on 5 days (13 Nov to 4 Dec) |
| `holdings_log.csv` | what the seeds and the biggest traced wallets on Ethereum and Bitcoin held, checked on 8 days (5 Nov to 4 Dec) |
| `holdings_log_tron.csv` | the same on Tron, checked on 5 days (13 Nov to 4 Dec) |
| `until_2026-11-04T20_fbi/thorchain_into_eth.csv` | the payouts of swaps into Ethereum in the first 6 days, with their deposits: an input of both joined networks |

- **Bybit, L:** 19,033 rows in `network_edges.csv`; 9 of them are self-loops (an address paying itself), so 19,024
  links between different addresses.
- **Followed wallets and the cap (Ethereum and Tron):** a wallet is followed (its outgoing transfers downloaded) when
  it received at least USD 10,000 from the trail, at most the cap per hop (the ones that received the most). "No
  binding cap" on Bybit: the cap was 20,000 and was never reached.
- **The 14-day joined network** was built from five single-chain traces that are not in this repository. Its
  `joined_info.json` names them and holds the counts.

## Files in a trace folder (one blockchain)

| File | Rows | What |
|---|---|---|
| `transfers.csv` | one per transfer | the raw data: transaction, time, sender, receiver, asset, amount, USD at fixed prices, hop |
| `addresses.csv` | one per address | role, label, hop, `expanded` (True: the tracer downloaded this address's outgoing transfers), as the tracer saw them; the network files also mark the THORChain vaults known when they were built as bridge exits (3 vaults of `until_2026-11-28T20_tron_swaps/` are `busy` in its `addresses.csv` only) |
| `network_edges.csv` | one per link i → j | `weight` (USD summed over the transfers), `n_transfers`, `first`, `last`, `assets` |
| `network_nodes.csv` | one per node | role, exit type, hop, k_in, k_out, s_in, s_out |
| `network.graphml` | | the same network for `nx.read_graphml` (a DiGraph) |
| `run_info.json` | | window, settings, number of API calls, counts |
| `skipped_tokens.csv` | one per token | Ethereum only: tokens left out (fake tokens, address poisoning) |

The columns of the two network files are explained in the README of the top folder. `transfers.csv`: `tx_hash`, `idx`
(position inside the transaction), `kind` (`native`, `internal` or `token`), `timestamp`, `block`, `src`, `dst`,
`token` (contract address, empty for ETH), `symbol`, `amount`, `usd`, `hop`, `via`. The folders of the final run hold
more files (the swaps, the Bitcoin outputs, the Tron contract exits, the recoveries): see the scripts' README,
section 3.

## Files in a joined folder (several blockchains)

| File | What |
|---|---|
| `joined_edges.csv` | the columns of `network_edges.csv`, plus `chain` (`ethereum`, `tron`, `bitcoin`, or `thorchain` for a swap link) and `source` (the trace or link file the row comes from) |
| `joined_nodes.csv` | `address`, `chain`, `role`, `exit_type`, `label`, `hop`, `hop_trace` (the trace the hop was counted in), `followed`, `held_only`, k_in, k_out, s_in, s_out, `fbi_listed`, `from_theft`, `from_theft_in_time` |
| `joined.graphml` | the same network |
| `joined_info.json` | the inputs, the rules of the join, and every count |

- **A swap link** joins the address that paid a deposit into THORChain to the address that received the payout on the
  other blockchain. Several swaps between the same two addresses make one link.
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

G = nx.read_graphml("binance/joined_until_2026-11-28T20/joined.graphml")
nodes = pd.read_csv("binance/joined_until_2026-11-28T20/joined_nodes.csv")
edges = pd.read_csv("bybit/until_2025-03-23T14_fbi_theft_cap20000/network_edges.csv")
```

## Good to know

- **A traced network hangs together by construction.** It grows outward from the start addresses, so "more connected
  than chance" needs a comparison with G_rnd. It is not one piece: the 30-day joined network has 150 weakly connected
  components, and the largest holds 17,449 of the 17,959 nodes.
- **N of the joined network.** The six traces have 18,092 nodes in sum. 139 addresses are in two traces and count
  once; 14 THORChain vaults on Bitcoin drop out, as their only links are payouts, which the swap links carry; 20
  depositors come in with the swap links: 18,092 − 139 − 14 + 20 = 17,959. `addresses_in_two_traces` in
  `joined_info.json` (133) counts only those of the 139 that are nodes of the joined network.
- **`hop` is counted per trace.** Hop 0 is a start address; on Bybit all 51 FBI-listed addresses are start addresses.
- **USD is rough.** Prices are fixed, and a coin that moves twice is counted on both links: do not add up USD across
  hops.
- **A swap counts twice in a sender's s_out.** The joined network keeps the deposit into THORChain (a link into a
  bridge exit) and adds the swap link to the payout address, and both carry the same money (218 of the 249 swap
  senders, USD 446.9 m). For s_out or any sum of USD, compute it from `joined_edges.csv` without the links with
  `chain` = `thorchain`.
- **Wording.** Only addresses with the role `attacker` in a seed file (the FBI's list and public reports, each with
  its source) are "attacker" addresses. Everything else is "traced".
