# Analysis: the tables of a), b) and c)

The tables of the three sub-questions and of the extension, for the 30-day networks, and the code that writes them.

- **`output/30d/`:** one CSV per table; `tables.md` shows the main tables to read first; `run_info.json` records the
  snapshots, N, L, the package versions, the seed (26) and the number of G_rnd draws (100).
- **Units in the CSV files:** every `usd` and `*_usd` column is in USD; every `share*` column is a fraction from 0
  to 1. `tables.md` shows them as millions (`m`) and percentages, `min_link_usd` in USD.
- **Rows named `all`** in a `group`, `hop` or `by` column sum up the other rows: filter them out before a figure by
  hop or group.
- **No table lists addresses.**

## Run it

From `analysis/`, with the packages of `data_collection/requirements.txt`:

| What | Command |
|---|---|
| every table, 30-day networks (about 6 minutes) | `python run_analysis.py` |
| some parts only | `python run_analysis.py --parts a b` |
| fewer draws of G_rnd, for a quick test | `python run_analysis.py --draws 20` |

- **Reads files of this repository only:** the snapshots in `data_collection/data/`, the FBI lists in
  `data_collection/seeds/`, and `BTC_PRICE_USD` and `MIN_USD_TO_EXPAND` of `data_collection/collect/config.py`; no API
  calls. Seed 26 for every random draw.
- **Every run writes into `output/<run>/`,** over the files there; `tables.md` only when all four parts run. After a
  test with `--draws` or `--parts`, `git checkout -- output/` brings back the committed tables.
- **`--run 14d`:** the 14-day networks; it needs their trace snapshots, which this repository does not hold.

## The code

| File | What it does |
|---|---|
| `run_analysis.py` | the command: loads the networks, runs the parts, writes the tables |
| `networks.py` | where the snapshots are; loading a network; the FBI lists; the transfers another party moved (`recoveries.csv`) |
| `swaps.py` | the single transfers of a joined network, the swaps between blockchains included |
| `depth.py` | a network cut to a depth, or to its links of at least an amount; a network as integer arrays for G_rnd |
| `part_a.py`, `part_b.py`, `part_c.py`, `part_x.py` | the tables of a), b), c) and the extension |
| `report.py` | writes the CSV files, `tables.md` and `run_info.json` |

## The networks

The windows: Binance 29 Oct 2026, 20:00 UTC to 28 Nov 2026, 20:00 UTC; Bybit 21 Feb 2025, 14:00 UTC to 23 Mar 2025,
14:00 UTC. The snapshots are in `data_collection/data/`; its `README.md` explains the files, the roles and the exit
types.

| Name | What | N | L |
|---|---|---|---|
| `binance_joined` | the six Binance traces below, joined by the swap links between the blockchains | 17,959 | 29,723 |
| `binance_eth` | Ethereum, from the start addresses | 1,246 | 1,315 |
| `binance_tron` | Tron, from the start addresses | 7,688 | 13,796 |
| `binance_btc` | Bitcoin, from the start addresses | 42 | 51 |
| `binance_eth_swaps` | Ethereum, from where swaps out of Tron paid out | 264 | 353 |
| `binance_btc_swaps` | Bitcoin, from where swaps out of Tron paid out | 487 | 665 |
| `binance_btc_swaps_from_eth` | Bitcoin, from where swaps out of Ethereum paid out | 8,365 | 13,853 |
| `bybit` | Ethereum, from the start addresses | 9,909 | 19,024 |

- **A swap** takes coins on one blockchain (the deposit) and pays out on another (the payout), here through
  THORChain. In `binance_joined` a swap link joins the depositor to the payout address. Swaps into Bitcoin from
  Ethereum are valued at `BTC_PRICE_USD` of `data_collection/collect/config.py`.
- **Roles** (`role` in the node files): `victim` = a drained wallet of the exchange; `seed` = a start address of the
  trace (the FBI list and public reports); `traced` = a wallet the trace reached; `funder` = paid into a seed but
  never received traced money; `exit` = a service where the trace stops (exchange, bridge, DEX, …).
- **Followed wallet:** role `seed` or `traced`, and the tracer read its outgoing transfers, so its k_out is observed.
  On Bitcoin also an address with a traced output still unspent at the end of the window (no onward payment).
- **Hop:** the step at which the trace reached an address: 0 = a start address, 1, 2, … after it, −1 = paid into a
  start address. A trace that starts after a swap counts its hops from that swap.
- **Depth** (the column `k` of the c) tables; not a degree): the network a trace of k hops would hold. It keeps the
  links paid by followed wallets of hop ≤ k − 1 and the links paid by addresses that were never followed. At depth k,
  a followed wallet is one of hop ≤ k − 1.

## a) `a_reached.csv`, `a_what_it_rests_on.csv`

`a_reached` covers `binance_eth` and `binance_joined`. `a_what_it_rests_on` covers `binance_joined` by direction,
once per `variant` and `list`: filter on `list` before a figure.

| Column | Meaning |
|---|---|
| `network`, `order` | `by direction` answers the question. `in time order [beyond course]`: a transfer counts only if the money could have reached its payer at or before the time it left; a swap leaves at its deposit and arrives at its payout (into Bitcoin: the first payout of the deposit) |
| `list` | `ethereum`, `bitcoin`, `ethereum and bitcoin`; by direction also `ethereum, the 6 with most inbound value` and `ethereum, the others` |
| `listed`, `sampled` | FBI-listed addresses on this list; those that are nodes of the network (every one of them, no sample is drawn) |
| `reached`, `share_reached` | sampled addresses with a directed path from a drained wallet (role `victim`; L01, L02) |
| `s_in_usd` | s_in summed over the sampled addresses: the observed inbound transfer value |
| `s_in_on_paths_usd`, `share_on_paths` | the part whose payer i is itself reached or drained: the link i → j lies on a path from a drained wallet |
| `s_in_at_reached_usd`, `share_at_reached` | all of s_in of the reached addresses |
| `variant` | `as built`; `no swap links`; `without the swaps into funders`; `only links of at least USD 1,000` (and 10,000, 100,000, 1,000,000); `traces cut to 1 hops` to `traces cut to 30 hops` (the depth) |

## b) `b_first_transfer.csv`

The four b) tables cover the six Binance traces and `bybit`, each on its own (not `binance_joined`). This one: the
followed wallets that received money.

| Column | Meaning |
|---|---|
| `group` | `seed, FBI-listed`; `seed, other` (a seed from public reports); `traced`; `all` |
| `hop` | the wallet's hop, or `all` |
| `received` | wallets of the row that received money |
| `paid_on`, `not_paid_on` | of these, how many paid out at or after their first receipt by the end of the window, and how many did not |
| `median_min`, `q25_min`, `q75_min` | the wait from the first receipt to the first payment out, in minutes: median and quartiles over the `paid_on` wallets (empty if none) |
| `share_within_10_min`, `share_within_1_h`, `share_within_1_d` | the share of the `paid_on` wallets that waited at most that long |
| `median_blocks` | the same wait in blocks of its blockchain (a block about every 12 s on Ethereum, 3 s on Tron, 10 min on Bitcoin) |
| `first_move_by_another_party` | `paid_on` wallets whose first payment was taken back or moved through a service (counted for `binance_eth` only, from its `recoveries.csv`: transfers of tokens with a fixed price that another party moved) |
| `paid_out_10x_what_came_in` | `paid_on` wallets that paid out at least 10 times what they received: most likely their own money |

## b) `b_where_activity_stops.csv`

Every node of the network in exactly one `where`, by `hop` (and `all`).

| Column | Meaning |
|---|---|
| `where` | `followed wallet: paid on`; `followed wallet: paid nothing` (and `…, FBI-listed`); `exit: <exit type>`; `not followed: under USD 10,000` (s_in below the amount a wallet must receive to be followed), else `not followed: last hop` (at the last hop of the trace), else `not followed: other`; `start or funder` (every other role) |
| `nodes` | nodes in the row |
| `s_in_usd` | their s_in summed |
| `kept_usd` | the sum over the nodes of max(0, s_in − s_out) |

## b) `b_activity_by_day.csv`

| Column | Meaning |
|---|---|
| `day` | 0 = the first 24 hours after the window start, 1 = the next 24 hours, …; a day with no transfer has no row (count it as 0 in a figure) |
| `transfers`, `usd`, `payers` | transfers that day, their USD, the number of different payers |
| `wallets_paying_for_the_last_time` | followed wallets whose last payment in the window was that day |

## b) `b_new_or_known_targets.csv`

Goes through the transfers in time order: a target is **new** if it is no start address (role `seed` or `victim`,
or a traced wallet at hop 0) and was in no earlier transfer.

| Column | Meaning |
|---|---|
| `level` | `transfers`: every single transfer; `links`: every pair i → j once, at the time of its first transfer |
| `by`, `value` | `all`; `hop` with the hop of the transfer (the payer's hop + 1; for a link the smallest); `hours since the start` with a range such as `24 to 72` (transfers only) |
| `n` | transfers (or links) in the row |
| `to_new`, `share_new` | of these, how many go to a new target, and the share |
| `new_exit`, `new_followed_wallet`, `new_wallet_not_followed` | the new targets by kind (a new target of another role is in none of the three) |

## c) `c_against_grnd.csv`, `c_two_networks.csv`, `c_without_small_links.csv`

`c_against_grnd`: `binance_joined` (depth 1 to 30), `binance_tron` (1 to 7), `binance_eth` (1 to 13), `bybit` (1 to 3).

| Column | Meaning |
|---|---|
| `network`, `k` | the network and the depth |
| `nodes` | `whole` = all nodes and links at that depth; `followed` = the followed wallets at that depth and the links between two of them |
| `N`, `L` | nodes and links of that network, depth and `nodes` |
| `measure` | `R`, `r`, `r_kk`, `pairs`, `pair_share` (below) |
| `version` | `G_rnd` or `hop-keeping G_rnd [beyond course]` (below) |
| `observed` | the value in the network |
| `mean`, `min`, `max`, `draws_at_or_above`, `draws_at_or_below` | over the 100 draws of G_rnd |
| `deviation` | observed minus the mean of the draws |
| `verdict` | `above all` draws, `below all` draws, or `inside` their range (`n/a` if there is no value). The lecture gives no p-values for this comparison |

| Measure or version | Meaning |
|---|---|
| `R` | L↔ / L (L02) |
| `r` | correlation over the links of k_out of the payer and k_in of the receiver |
| `r_kk` | the same with k_i = k_in + k_out at both ends and every link read in both directions; a pair linked both ways counts twice |
| `pairs` | ordered pairs i ≠ j with (A²)_ij ≥ 2: two or more paths of length 2 that leave i and meet at j (L02: (A^r)_ij counts walks) |
| `pair_share` | `pairs` divided by the ordered pairs i ≠ j with (A²)_ij ≥ 1 |
| `G_rnd` | exchange the targets of two links, 5 exchanges per link, 100 draws, each from G; k_in and k_out of every node stay |
| `hop-keeping G_rnd [beyond course]` | the same, only between targets of the same hop (in `binance_joined` also of the same trace) |

`c_two_networks` puts a Binance network (`binance_network`) and `bybit` side by side at each depth both have (1 to 3),
`G_rnd` only: `N_`, `L_`, `observed_`, `G_rnd_` (the mean of the draws), `deviation_` and `verdict_` with the suffix
`binance` or `bybit`. `same_side`: `yes` = both `above all` or both `below all`; `both inside`; `no`.

`c_without_small_links` holds `binance_joined` at depth 1 to 30, counted only on links whose weight is at least
`min_link_usd` (100 and 1,000 USD; the links below are left out after the cut to the depth). The other columns are those of
`c_against_grnd`, `G_rnd` only. Read it next to the rows of `c_against_grnd` with all links: a link of a few dollars
adds as much to k_in as a large one, and `G_rnd` keeps k_in. So small links into a wallet that pays many addresses raise
the mean of `pairs` over the draws. The comparison of the two hacks uses all links (`c_two_networks`).

To compare the two hacks at equal depth, read the rows `binance_eth`: `binance_eth` and `bybit` are both traced on
Ethereum from their start addresses. In `binance_joined` a trace that starts after a change of blockchain counts its
hops from that point, so depth k there is not k steps from the start addresses; `binance_tron` is another blockchain.

Of the links paid by followed wallets, a network cut to depth k holds those of hop ≤ k − 1. At depth 1 these are the links paid
by the start addresses, so the links that hop-1 wallets paid back into start addresses are not in it (`bybit` 42 of
3,102, `binance_eth` 16 of 933). With them, `pairs` of `bybit` at depth 1 is `above all` instead of `inside`; no
other verdict at depth 1 to 3 differs.

## Extension: `x_review_queue.csv`

At time T_0, only the network of the transfers before T_0 is known. A queue holds n of its addresses, chosen by a
score; a later transfer (from T_0 to the window end) is covered if its payer is in the queue. The scores are the
lecture's (L01, L03); the coverage count is our own measure.

| Column | Meaning |
|---|---|
| `network` | `binance_eth`, `binance_tron`, `bybit` |
| `T_0_hours` | T_0 = 6, 24 or 72 hours after the window start |
| `N_at_T_0`, `L_at_T_0` | the network of the transfers before T_0 |
| `candidates` | its nodes with role `seed` or `traced` |
| `later_transfers`, `later_usd` | the transfers from T_0 to the window end, and their USD |
| `n`, `rule` | the size of the queue and how it is filled: the n candidates with the highest `k_out`, `k_in`, `s_out`, `s_in`, `c_i^B` or `pr_i` (ties in a fixed random order, seed 26); `random choice (mean of 100)`; `every candidate` (n = all candidates) |
| `share_transfers`, `share_usd` | the share of the later transfers, and of their USD, whose payer is in the queue |
| `share_transfers_payer_or_receiver` | the share whose payer or receiver is in the queue |

- **c_i^B** is estimated from 500 start nodes (`nx.betweenness_centrality(G, k=500, normalized=False, seed=26)`);
  **pr_i** is `nx.pagerank(G, alpha=0.85)` without weights.

## When reading

- **Reached is not "the money came this way".** A path ignores amounts.
- **The share of new targets is shaped by the trace:** every address enters the trace as a target once.
- **Hop 0 means different things:** Bybit's 51 listed addresses start the trail; most of Binance's listed Ethereum
  addresses are where the money ended up. In a trace that starts after swaps, hop 0 holds the payout addresses (role
  `traced`).
- **The transfers of hop 0 go into start addresses,** so none of them goes to a new target. In the two Bitcoin traces
  that start after swaps they are the swap payouts (7,026 of the 20,572 transfers of `binance_btc_swaps_from_eth`), paid
  by vaults that are `exit: bridge` at hop −1.
- **On Bitcoin a wait of 0.0 minutes** means the payment is in the same block as the receipt, or in a later block
  that carries an earlier time.
