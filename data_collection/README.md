# Data collection: the money of two exchange hacks as networks

## 1. What this folder does

The scripts in this folder follow the money stolen in two exchange hacks from address to address, on Ethereum, Tron
and Bitcoin, and turn what they find into directed, weighted networks:

- a node is an address: a wallet, a contract, an exchange;
- a link i → j means that i paid j at least once inside the time window of the case;
- a link carries the USD it moved (its weight), and every transfer on it has a time.

The main case is the theft from Binance's hot wallets on 29 Oct 2026 (`binance`); the theft from Bybit's cold wallet
on 21 Feb 2025 (`bybit`) is the comparison case. All data comes from public blockchains through free APIs.

## 2. The method

The exact rules are in `collect/rules.py`; every threshold, cap, price and window is a setting in `collect/config.py`.

**Start addresses.** A trace starts at the seeds: the addresses of the seed files in `seeds/`. Only these addresses
are attacker addresses. Every other address that the money reaches is *traced*.

| Seed file | What it holds |
|---|---|
| `seeds/binance_fbi_2026-10-31.csv` | the 628 addresses that the FBI attributes to the Binance hack: 608 on Ethereum, 19 on Bitcoin, 1 on Solana (not traced) |
| `seeds/binance_public_reports.csv` | addresses from public analyses of the Binance hack, each with its source: attacker addresses on Ethereum, Bitcoin and Tron, Binance's drained wallets (role `victim`) and addresses to leave out (role `exclude`) |
| `seeds/bybit_fbi_2025-02-26.csv` | the 51 Ethereum addresses that the FBI attributes to the Bybit hack |

Step 1 merges the seed files of a case into `data/<case>/seeds.csv`. On Ethereum, hop 0 also holds every plain wallet
that received a victim's money in a transaction sent by a seed, a part of the theft itself (`THEFT_RECIPIENTS`). Such
a wallet is followed like a seed, but it stays *traced*.

**Hops.** Hop 0 holds the seeds and the transfers into them: the theft, and who paid the seeds. Hop 1 holds what the
seeds paid, hop 2 what the wallets followed in hop 1 paid, and so on. A wallet that paid a seed but received no traced
money is a *funder* (hop −1) and is not followed.

**Who is followed in the next hop.** After each hop, the candidates are the traced wallets that received at least
USD 10,000 (`MIN_USD_TO_EXPAND`) in that hop and were not followed before. The largest amount goes first (ties by
address), and at most 500 of them per hop are followed (`MAX_EXPAND_PER_HOP`, or `--cap`). A candidate that turns out
to be busy (Ethereum) or a contract (Tron) becomes an exit and takes no place. No wallet is followed twice. In every
hop:

- only the payments that a wallet made after it first received traced money count;
- only ETH and the 89 tokens of `tokens.csv` are followed on Ethereum, TRX and USDT on Tron; other tokens, mostly
  fakes such as "ЕТН" written with Cyrillic letters, are only counted in `skipped_tokens.csv`;
- a transfer worth less than USD 1 (`MIN_USD_EDGE`) is dropped as dust (mostly address poisoning).

**Exits.** An exit is an address where the trace records the money and stops. The column `exit_type` of
`addresses.csv` names the kind; `collect/domain.py` explains every value. A Safe multisig wallet without other tags
than Safe's own, and a wallet with delegated code (EIP-7702), count as wallets, not as contracts.

| `exit_type` | What it is |
|---|---|
| `exchange` | a wallet of an exchange: in Dune's list of exchange wallets, or tagged Exchange by Blockscout |
| `bridge` | a THORChain router or vault, or a contract named as a bridge; on Bitcoin the receiver of a THORChain deposit |
| `dex`, `lending`, `mixer`, `staking`, `bot`, `token` | a contract or named address whose name or tags say which service it is |
| `contract`, `named`, `burn` | any other contract (on Tron every contract that the trail pays), a plain address with a public name, a burn address |
| `busy` | too active for a person: more than 5,000 transactions or 50,000 token transfers in its history (Ethereum; Bitcoin counts transactions), more than 10 pages of transfers in the window (Tron) |
| `coinjoin` | Bitcoin: a transaction with at least 5 inputs and at least 5 outputs of the same value, one node `coinjoin:<txid>` |

**Time window.** Each case has a fixed window of 30 days from its start (`CASES` in `collect/config.py`): Binance from
29 Oct 2026 20:00 UTC to 28 Nov 2026 20:00 UTC, Bybit from 21 Feb 2025 14:00 UTC to 23 Mar 2025 14:00 UTC. `--days N`
takes the first N days. No transfer outside the window is used. A run before the end of its window stops at the
current hour and writes a preview folder named after that hour.

**Bitcoin.** Bitcoin has no balances: a transaction spends whole outputs of earlier transactions and creates outputs
of its own. The Bitcoin tracer therefore follows outputs, not wallets. Every output paid to a seed in the window
counts as stolen (with `--start-from`, every output of the start list). When a transaction spends stolen and other
inputs, each output gets the stolen share of the inputs: stolen_o = value_o × (stolen input value) / (total input
value). A link a → b carries the stolen share of a's inputs in the output to b. An output is followed if its stolen
value reaches `MIN_USD_TO_EXPAND`, it was spent inside the window and its address is not an exit. There is no hop
limit; a run follows at most 50,000 spending transactions (`BTC_MAX_TXS`). `clusters.csv` groups the addresses spent
together in one transaction (common-input rule).

**Swaps between blockchains.** THORChain swaps coins between blockchains. A deposit carries a memo that names the
target chain and the address to pay, and THORChain's payout carries `OUT:<hash of the deposit>`. A deposit and its
payout are therefore an exact match on the two chains, never a guess by amount or time.

| Swap | Linked by | Used for |
|---|---|---|
| Tron → Bitcoin | `link_tron_to_bitcoin.py` | a Bitcoin trace from the payouts (`--start-from`) |
| Tron → Ethereum | `trace_from_addresses.py` | an Ethereum trace from the addresses that THORChain paid |
| Ethereum → Bitcoin | `link_thorchain.py` | a Bitcoin trace from the payouts |
| Bitcoin or Tron → Ethereum | `link_thorchain_into_eth.py` | the swaps from Tron into the funders of the FBI's addresses, in the joined network |

Step 4 joins the traces of all chains. Each swap becomes one link from the sender of the deposit to the receiver of the
payout, with `chain = thorchain`, the USD of the payout as weight, the deposit as first time and the payout as last.
THORChain's own payouts out of its vaults are left out: the swap link stands for them.

**From transfers to a network (step 3).** All transfers from i to j in a snapshot become one link: its weight is the
summed USD, and it carries the number of transfers, the first and last time and the assets. `network_nodes.csv` gives
each node its role, exit type, label and hop, whether Tether or Circle froze it, whether it looks like an exchange
deposit address (`deposit_like`: a traced wallet that pays only exchanges), and k_in, k_out, s_in and s_out. Step 3
prints N and L.

## 3. What a run writes

Everything goes into `data/<case>/`. A trace writes a snapshot folder named after its chain, the end of its window and
an optional tag: `until_<end>[_<tag>]` (Ethereum), `tron_until_...`, `bitcoin_until_...`; step 4 writes
`joined_until_<end>`. `data/README.md` lists the snapshots and the columns of their files.

| File | Written by | What it holds |
|---|---|---|
| `transfers.csv` | step 2 (each chain) | one row per followed transfer: sender `src`, receiver `dst`, asset, amount, USD, time, hop |
| `addresses.csv` | step 2 | one row per address seen: role, exit type, label, hop, followed or not (`expanded`), complete or not |
| `skipped_tokens.csv` | step 2, Ethereum | the tokens seen but not followed, with counts |
| `bridge_memos.csv` | step 2, Tron and Bitcoin | the trail's deposits into THORChain, with their memos |
| `outputs.csv`, `clusters.csv` | step 2, Bitcoin | every stolen output and what became of it; the addresses spent together |
| `run_info.json` | step 2 | the window, the options, the settings, the seed files, the counts and the API calls |
| `network_edges.csv`, `network_nodes.csv`, `network.graphml` | step 3 | the network of the snapshot: one row per link, one row per node |
| `thorchain_links.csv`, `thorchain_payouts.csv`, `thorchain_vaults.csv`, `thorchain_info.json` | `link_thorchain.py` | one row per deposit from Ethereum into THORChain; the Bitcoin outputs paid out; the vaults |
| `tron_to_bitcoin_links.csv`, `tron_to_bitcoin_payouts.csv`, `tron_to_bitcoin_payouts_late.csv`, `tron_to_bitcoin_info.json` | `link_tron_to_bitcoin.py` | one row per swap from Tron into Bitcoin; the Bitcoin outputs paid out |
| `start_list.csv`, `thorchain_out_links.csv` | `trace_from_addresses.py` | the addresses paid by swaps out of Tron; each payout with its deposit |
| `thorchain_into_eth.csv`, `thorchain_into_eth_info.json`, `thorchain_to_eth.csv` | `link_thorchain_into_eth.py` | one row per payout into Ethereum with its deposit on Bitcoin or Tron |
| `tron_inflow.csv`, `tron_inflow_info.json` | `trace_tron_back.py` | the TRX and USDT that the Tron depositors received, step by step back |
| `contract_exits.csv`, `contract_exits_info.json` | `check_tron_contracts.py` | one row per contract where the Tron trace stops |
| `recoveries.csv`, `recoveries_info.json` | `find_recoveries.py` | the token transfers out of the trail, and who moved them |
| `joined_edges.csv`, `joined_nodes.csv`, `joined.graphml`, `joined_info.json` | step 4 | the joined network of all chains |
| `cache/` | every script that downloads | the stored API answers |

The case folder also holds `seeds.csv` and `freezes.csv` (step 1), the holdings logs (`holdings_log.csv`,
`holdings_log_tron.csv`, `freezes_tron.csv`) and the logs of the final run; `data/labels/` holds Dune's lists of
exchange wallets.

## 4. How to run it

**Setup**, once, with Python 3.12 or newer:

```bash
cd data_collection
python3.12 -m venv .venv           # Windows: py -3.12 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

No account or key is needed; a personal Blockscout key in the environment variable `BLOCKSCOUT_API_KEY` raises the
rate limit. Every script explains itself: `python <script> --help`.

**One step on one snapshot.** Step 3 needs no download, so it works on any snapshot in `data/` right away:

```bash
python step3_build_network.py binance --snapshot <snapshot folder>
python step2_trace.py binance --days 6 --hops 1 --tag test       # a short trace of its own: a few minutes
```

**The final run** rebuilds every Binance dataset of the 30-day window with one command, and is refused before the
window has ended. E stands for the end of the window, `2026-11-28T20`:

```bash
python final_run.py --dry-run          # prints the commands; runs and writes nothing
python final_run.py                    # the run; it takes hours
```

| Step | What runs | Writes |
|---|---|---|
| 1 | `step1_seeds_and_labels.py --freezes-only`: the stablecoin freezes in the window | `freezes.csv` |
| 2 | `step2_trace.py --hops 20 --tag fbi_theft` (it stops when no wallet is left to follow), step 3 | `until_E_fbi_theft` |
| 3 | `step2_trace_tron.py --hops 7 --cap 2000 --tag hops7_cap2000`, step 3 | `tron_until_E_hops7_cap2000` |
| 4 | `step2_trace_bitcoin.py --tag fbi`, step 3 | `bitcoin_until_E_fbi` |
| 5 | `link_tron_to_bitcoin.py`, a Bitcoin trace from its payouts, step 3 | `bitcoin_until_E_tron_swaps` |
| 6 | `trace_from_addresses.py` with the swap memos of step 3, step 3 | `until_E_tron_swaps` |
| 7 | `link_thorchain.py` on the snapshot of step 2, step 3 again, a Bitcoin trace from its payouts, step 3 | `bitcoin_until_E_eth_swaps` |
| 8 | `check_tron_contracts.py`, `find_recoveries.py` | `contract_exits.csv`, `recoveries.csv` |
| 9 | `step4_join_chains.py` with the snapshots above | `joined_until_E` |
| 10 | `watch_holdings.py`, `compare_holdings.py` | `holdings_log.csv` |
| 11 | `watch_holdings_tron.py` | `holdings_log_tron.csv` |
| 12 | `check_paid_out_ratio.py` on the Tron snapshot | prints only |
| 13 | the analysis of the project, which is not part of this folder | |

The run logs one line per step in `data/binance/final_run_E.log` (UTC times, API calls, rows, N and L) and everything
printed in `final_run_E_output.log`. It never overwrites a folder made with another tag, other hops, another cap or
other inputs, and it checks this before anything runs. Steps that call TronGrid wait until no other TronGrid job runs.
`--days 14 --suffix <word>` rehearses the run on the first 14 days.

**A stopped run resumes.** Every download is stored in the `cache/` folder of its snapshot. Start the same command
again: it reads what is stored and asks the API only for the rest. A final run resumes with `--from-step K`;
`--to-step K` stops after step K.

Three scripts are not part of the final run: `step0_import_fbi_list.py` turns the FBI's alert, saved by hand from a
browser, into its seed file (`raw_pages/` holds the saved page); `link_thorchain_into_eth.py` and `trace_tron_back.py`
link the swaps into the funders of the FBI's addresses and look back on Tron from their deposits.

## 5. Layout

The scripts in this folder are the commands: each one parses its options and calls `run` of a module in `collect/`.
Next to them are `seeds/`, `raw_pages/`, `tokens.csv` (the followed tokens and their fixed prices),
`requirements.txt`, `tests/`, and the sources of the addresses: `FINDING_ADDRESSES.md`, `data_sources_binance.txt`.

| Module or folder | What it holds |
|---|---|
| `collect/config.py` | the settings of the method: windows, seed files, thresholds, caps, prices, API addresses |
| `collect/binance.py` | the values that only the Binance case has: the FBI's list, named snapshots, two addresses |
| `collect/rules.py` | the tracing rules: role of an address, busy, who is followed next, the expansion policy, Bitcoin exits |
| `collect/domain.py` | roles and exit types (each value explained), units, time formats, Tron and Bitcoin addresses |
| `collect/fields.py` | the columns of every csv file, in order |
| `collect/folders.py` | the code folder and the data folder |
| `collect/snapshots.py` | windows, seeds, the snapshot taken when none is named, the THORChain vaults found |
| `collect/labels.py` | the followed tokens, the lists of exchange wallets, the kind of service a name says |
| `collect/csv_files.py` | reading and writing csv files |
| `collect/cache.py` | the stores of downloads: one gzip or json file per entry, one json file for all, in memory |
| `collect/api/` | `transport.py` (pause, retries, counters, User-Agent) and one client per API: `blockscout.py`, `bitcoin.py`, `trongrid.py`, `label_lists.py` |
| `collect/records/` | the APIs' answers made into records: `ethereum.py`, `tron.py`, `bitcoin.py` |
| `collect/seeds/` | step 1: `merge.py` (seed files, checks on-chain), `freezes.py` (USDT and USDC freezes) |
| `collect/trace/` | the tracers: `ethereum.py`, `tron.py`, `bitcoin.py`, `start_list.py` (a trace from given addresses), `tron_back.py` |
| `collect/network/` | `build.py` (step 3), `join.py` (step 4), `reach.py` (which nodes the money can reach) |
| `collect/thorchain/` | `memos.py`, `linker.py` (cached reads), and the linkers `eth_to_bitcoin.py`, `tron_to_bitcoin.py`, `into_ethereum.py` |
| `collect/checks/` | checks of a finished snapshot: `tron_contracts.py`, `recoveries.py`, `paid_out_ratio.py` |
| `collect/reports/` | the long printed summaries: `recoveries.py`, `start_list.py` |
| `collect/holdings/` | what the seeds and the largest traced wallets hold over time: `ethereum_bitcoin.py`, `tron.py`, `compare.py` |
| `collect/final_run/` | the final run: `plan.py` (steps, checks), `jobs.py` (TronGrid), `outputs.py` (log lines), `runner.py` |

## 6. Limits of the data

- **The edge of a trace.** Only followed wallets have their payments downloaded. For a traced wallet that was not
  followed (too little received, beyond the cap, or in the last hop) and for an exit, nobody looked: k_out = 0 does not
  mean it paid nobody. Such a node still has links out where a payment was stored for another reason: a payment into a
  seed, a swap link, on Bitcoin a transaction that also spends a followed output, and the THORChain payouts at the
  start of a trace from the swaps (left out of the joined network). `addresses.csv` marks the followed ones
  (`expanded`), `joined_nodes.csv` has `followed`. On Bitcoin an output still unspent at the end of the window is seen
  to be held (`held_only`).
- **Wallets, not coins.** On Ethereum and Tron a followed wallet passes on all its payments after it first received
  traced money, whatever money it paid with, so a link can carry more than came in through the trail
  (`check_paid_out_ratio.py` counts such wallets). On Bitcoin the stolen share of an output is a rule of proportion,
  not a fact about which coin went where.
- **Fixed prices.** Each asset has one price: ETH USD 2,390, BTC USD 79,500, TRX USD 0.32, USDT USD 1 on Tron, and
  each token on Ethereum its price in `tokens.csv` (USDT there USD 0.999408). The prices rank and filter; they are not the value on the day. A coin that moves three times
  is counted three times in a sum of weights or of s_in over hops.
- **Labels.** Exchange wallets come from Dune's pinned lists (4,957 EVM addresses, 149 Tron addresses) and from
  Blockscout's tags. An exchange wallet in neither counts as traced and can be followed. Bitcoin has no free list, so
  exchanges show up there only as busy addresses. Labels are public names that this folder does not check, and
  `deposit_like` is a rule of thumb.
- **Addresses an API did not answer for.** A download that reached its page cap or failed after all retries marks the
  address as incomplete (`complete = False` in `addresses.csv`, counted as `incomplete_addresses` in `run_info.json`):
  some of its transfers may be missing. A Bitcoin run says in `run_info.json` whether it reached its cap.
  - Ethereum: when one endpoint of an address does not answer, the answers of the others are stored as they are and
    the address counts as incomplete. A later run reads the stored download and does not ask again unless its file in
    the snapshot's `cache/` is removed.
  - Tron: a traced address that TronGrid did not answer for becomes an exit of type `busy`, with the label of an
    address over the page cap, until a later run gets an answer (`exits_by_type` and `incomplete_addresses` in
    `run_info.json` count both kinds together). An address whose contract lookup got no answer is stored in
    `cache/contracts.json` as not a contract and is followed as a wallet; no file counts these.
- **THORChain vaults on Tron.** The Tron tracer and `trace_tron_back.py` take the vaults on Tron from the
  `thorchain_into_eth.csv` of every `until_*` snapshot of the case: the Tron form of its Ethereum vaults, and the
  receivers of its Tron deposits, read from that snapshot's `cache/thorchain_into_eth/tron/`. The cache folders are not
  part of the repository, so without them those receivers are not known as vaults (`thorchain_vaults.known` in the Tron
  `run_info.json` counts the known vaults, `tron_inflow_info.json` lists them).
- **Swaps paid out after the window end.** A swap into Bitcoin whose first payout came at or after the end of the
  window is not a link of the joined network, from Ethereum and from Tron alike; a deposit is kept or left out as a
  whole. No Bitcoin trace follows such a payout (the Bitcoin tracer starts only from payouts inside the window). A
  deposit left out stays in the trace of its chain (Ethereum or Tron) as a payment into THORChain; a swap from Tron left
  out counts under `without` in `memo_coverage_7_hop_tron`. `joined_info.json` counts the swaps left out under
  `details.swap_links`, in `paid_out_after_the_window_end` of `ethereum_to_bitcoin_links` (whenever those swaps are
  joined) and of `tron_to_bitcoin_links` (when there are any); next to it, `status` counts every row of the input
  file, `btc_of_the_linked` (from Ethereum) and `groups` (from Tron) only the swaps that became links. A linked swap
  without a full time of its first payout (date, time of day, time zone) stops the build. The swaps into Ethereum are
  not filtered by the time of their payout; in the 14- and 30-day Binance data none was paid out at or after the
  window end, and no deposit into Bitcoin has payouts on both sides of the window end.
- **Mixers and exchanges.** The trace stops at exits. Nothing ties what leaves a mixer (a Tornado Cash pool, a
  CoinJoin) to what went in. Inside an exchange the money of all customers is pooled, so no withdrawal can be tied to
  a deposit.
- **Built by tracing.** Each trace grows outward from its start addresses, so the network is centred on the seeds,
  but it is not one piece: read without the direction of its links, the 30-day joined network falls into 150
  components, and every one of them holds a seed. A comparison with chance needs a null model that keeps this. A
  traced wallet received money from the trail, nothing more: it can be an exchange deposit address, a service or a
  victim's own wallet.
- **Three blockchains.** Only Ethereum, Tron and Bitcoin are collected; the FBI's Solana address is not traced.

## 7. Tests

The tests need pytest (`pip install pytest`), which `requirements.txt` does not list.

```bash
cd data_collection
python -m pytest tests                                           # without reference data: the replays are skipped
REFERENCE_DATA=<reference data folder> python -m pytest tests    # with the replays
```

| Tests | What they check |
|---|---|
| replays (`test_replay_*.py`) | each step run again on the stored downloads of a reference snapshot: csv and graphml files byte for byte, json files the same apart from times and API counters |
| printed results, final run | the printed output of the checks and summaries, `final_run.py --dry-run` and a real final run on the 14-day reference data, against `tests/expected/` |
| API answers | what each client and record function makes of hand-made answers (`tests/fakes.py`): records, cache entries, retries, waits |
| rules and pieces | the walks, the networks, the THORChain links and the summaries on hand-made inputs |
| structure | the options of every script, no work on import, one definition of each constant, imports, damaged cache files |

The replays need a reference data folder laid out like `data/`, with finished snapshots and their caches. It is not
part of the repository; `REFERENCE_DATA` names it. Every test runs with the network blocked, so a test that would open
a connection fails. `python tests/offline.py <script> <options>` runs any script with the network blocked.
