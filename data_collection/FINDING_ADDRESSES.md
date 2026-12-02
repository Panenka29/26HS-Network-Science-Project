# Where the addresses come from, and how we find more

Sources and method. Every source with its link is also in `data_sources_binance.txt`.

## Where addresses come from

| # | Source | What it gives | Access | How far to trust it | In our scripts |
|---|---|---|---|---|---|
| 1 | [FBI alert, 31 Oct 2026](https://www.fbi.gov/investigate/cyber/alerts/2026/north-korea-responsible-for-6-billion-binance-attack) | 628 addresses that the FBI attributes to the hack: 608 ETH, 19 BTC, 1 SOL; asks companies to block them | browser only (scripts get HTTP 403) | official attribution (FBI, USSS, IRS-CI) | step 0 imports a saved copy |
| 2 | The hack's transactions themselves | the wallets that received the funds, with exact amounts | any block explorer or API | exact: it is the ledger | step 1 checks each seed's evidence transaction |
| 3 | [Technical write-up on HackMD](https://hackmd.io/@kethcode/B1KBzrWTze) | about 45 Ethereum, 13 Bitcoin and 8 Tron addresses with roles and transaction hashes | open | community work; step 1 checks its evidence transactions on-chain | `seeds/binance_public_reports.csv` |
| 4 | [cryptoticker on-chain analysis](https://cryptoticker.io/en/binance-hack-on-chain-analysis/) | main recipient `0x5227…`, the 197,460 ETH holder `0x8532…`, the EIP-7702 transaction | open | press, cites its own on-chain checks | in the seed file |
| 5 | Explorer labels (Etherscan, Blockscout) | names such as "Binance Hot Wallet Exploiter 2", "Binance 14" | open in a browser; Blockscout also by API | good for exchanges; labels of the hack's addresses appear late and only for a few | Blockscout labels are read in step 2 |
| 6 | Arkham entity `binance-hacker-1029` | 55–66 linked addresses, about USD 5.8 bn held ([coinfomania](https://coinfomania.com/binance-confirms-2-54b-frozen-from-recent-hack-5-88b/)) | free Arkham account; API needs a key | commercial clustering, methods not public | no: copy by hand into a seed file if needed |
| 7 | Stablecoin freezes | every address Tether (USDT) or Circle (USDC) blocked in the window | on-chain events, free | the issuer's decision; not every freeze is about this hack | step 1 writes `freezes.csv` |
| 8 | Analysts' reports ([TRM](https://www.trmlabs.com/resources/blog/binance-hack-update-north-korea-launders-proceeds-through-self-minted-tokens-and-chained-bridges), [Chainalysis](https://www.chainalysis.com/blog/binance-exploit-latest-findings-and-response/), Elliptic) | the patterns: splitting, Aave loans, Tron, bridges, parked ETH | open | high, but they publish no address lists | used to check our results |
| 9 | [Dune](https://dune.com) | SQL over all Ethereum transfers; community dashboards | free account | as good as the query | alternative for bulk queries |
| 10 | [Elliptic's blocklist for this hack](https://www.elliptic.co/binance-hack-2026-blocklist/) | one address per line, all chains mixed, no chain label: 24,297 on 12 Nov 2026 (by format 5,365 `0x`, 2,957 Bitcoin, 8,086 Tron, 7,889 other); the list grows | free CSV, no account; no terms of use stated | commercial tracing, method not public: a second opinion, not proof | only compared with our own trace (`--blocklist` of `check_tron_contracts.py`, `--elliptic` of `trace_from_addresses.py`); an optional local file, never part of the repository |

Scale check (5 Nov 2026): Elliptic reports about 12,000 wallets and more than 40,000 transactions on 11 chains
([crypto.news](https://crypto.news/binance-hacker-bitcoin-coinjoin-stolen-funds/)), so even the
FBI's 628 addresses are a selection.

## The method: follow the money

Each seed is checked against its evidence transaction. For example, the main drain
`0x53bd38b8…e2f3` ran at 20:24:23 UTC in block 26,300,770: the seed `0x7c86…5ca0` called the `sweep` code on the
delegated Binance 14 wallet and moved 167,464 ETH to the seed `0x5227…2f8c`.
From the seeds, step 2 walks forward one hop at a time:

1. download every transfer of the address inside the window (ETH, internal ETH, ERC-20);
2. keep real tokens only (the list in `tokens.csv`; the rest is mostly fake "ЕТН"-style spam) and
   drop dust under USD 1;
3. respect time order: a wallet's payments count only after it first received traced money;
4. follow plain wallets that received at least USD 10,000 in the hop, at most 500 per hop, largest first,
   but not busy ones (more than 5,000 transactions or 50,000 token transfers: bots, solvers, services);
5. stop at exits: exchanges, DEX pools and routers, bridges, mixers, lending pools and labelled
   services. Unlabelled Safe multisig wallets count as wallets and are followed.

The exact rules are in `collect/rules.py`, the settings in `collect/config.py`, and `README.md` explains both.

An optional rule (`FOLLOW_THROUGH_CONTRACTS`, off) looks inside large payments to contracts, to catch swaps paid out
to a different wallet. On Binance it found no wallet beyond the trace, only a USD 0.8 million payment to a block
builder (probably a tip for private inclusion) and bots.

Three traps, and how the rules avoid them:

- **Seed wallets that look like contracts.** Blockscout marks wallets with EIP-7702 delegated code as contracts. Five
  seed wallets of the Binance case are such wallets (column `delegated` of `seeds.csv`). A tracer that stops at
  contracts would stop there; the tracers here count them as wallets.
- **Bots that look like wallets.** When a seed swaps through an intent-based exchange (UniswapX, CoW Swap), the
  tokens go straight to the solver that fills the order. Two such solvers look like plain wallets that received
  USD 100–145 million from seeds. With 26,000–69,000 transactions each they are bots, so a wallet with more than
  5,000 transactions (or 50,000 token transfers) is a busy exit and is not followed.
- **Address poisoning.** Minutes after a seed sent 15,292 ETH to another wallet, poisoners sent fake "ETH" tokens of
  exactly 15,292 to look-alike addresses: same first and last characters (`0xc88…286a`), different middle. Fake
  tokens never become links, because only the tokens in `tokens.csv` are followed. The skipped ones are counted in
  `skipped_tokens.csv`.

## Side question: can we find exchange addresses ourselves?

**Mostly yes.** It helps to separate three kinds of exchange addresses:

| Kind | What it does | How many | Public? |
|---|---|---|---|
| Hot wallets | pay out customer withdrawals | together with cold wallets, dozens to hundreds per large exchange (Dune lists 150 Binance wallets on EVM chains) | yes, in practice |
| Cold wallets | hold the reserves | see above | yes, in practice |
| Deposit addresses | one per customer and chain; they receive deposits and pass them on ("sweep") to a hot wallet | millions | no list, but findable by behaviour |

- **Hot and cold wallets are known.**
  - Exchanges publish them for Proof of Reserves. Binance discloses its wallet addresses with each
    snapshot ([Binance](https://www.binance.com/en/land/transparency_of_funds)), and refreshed the
    list on 31 Oct 2026 after the hack
    ([Crypto Briefing](https://cryptobriefing.com/binance-updates-proof-of-reserves-addresses/)).
    The download needs a Binance login.
  - Explorers label them ("Binance 14" on Etherscan and on Blockscout, via the
    [Open Labels Initiative](https://www.openlabelsinitiative.org)).
  - Dune keeps an open list of 4,957 addresses of 328 exchanges. Our scripts use a pinned copy,
    which includes both drained Binance wallets.
- **Your own deposit address reveals only yours.** When you deposit, the exchange shows you an
  address created for your account. That gives one deposit address, and by watching it, the hot
  wallet it sweeps into. It never shows other customers' addresses.
- **Other people's deposit addresses can be recognised.** They behave the same way: money arrives
  from outside and soon after almost all of it goes on to a known hot wallet. This is the deposit
  address rule of [Victor (2020)](https://doi.org/10.1007/978-3-030-51280-4_33), the most effective
  of the Ethereum address-clustering heuristics in that paper. Step 3 flags traced wallets that pay only exchanges
  as `deposit_like`.
- **Trading volume alone is not enough.** DEX routers, bridges, MEV bots, token contracts and
  stablecoin issuers also move huge volumes. Volume helps to find candidates. It becomes evidence
  only together with other signs: a plain wallet (not a contract), many different senders, and
  payments on to known exchange wallets.

For our questions we do not need every exchange address. We need to notice when stolen money
*reaches* an exchange, and hot-wallet labels plus the deposit-address rule cover that.
