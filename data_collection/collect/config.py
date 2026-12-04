"""Settings shared by all steps.

Change a value here (not inside the scripts) and commit the change, so that everyone
collects the same data. Every run copies these settings into run_info.json.

Every module reads them as collect.config; none sets them. The rules that use them are in collect/rules.py and the
tracers of collect/trace/; README.md, section 2, explains them. No file is read or written here.
"""

# Each case is one hack. The window is [start, start + days); a run never uses data after it.
CASES = {
    "binance": {
        "title": "Binance hot-wallet theft, 29 Oct 2026",
        # Binance's report: first unauthorised transfer 20:05 UTC. Main sweep: block 26,300,770 at 20:24:23 UTC.
        "start": "2026-10-29T20:00:00Z",
        "days": 30,                   # window ends 2026-11-28T20:00Z
        "start_block": 26300000,      # a block shortly before the attack, used by the freeze lookup
        "seed_files": ["seeds/binance_public_reports.csv",
                       "seeds/binance_fbi_2026-10-31.csv"],   # the second file exists once step 0 has been run
    },
    "bybit": {
        "title": "Bybit cold-wallet theft, 21 Feb 2025",
        # Exploit transaction 0x46deef0f...7882 in block 21,895,238 at 14:13:35 UTC.
        "start": "2025-02-21T14:00:00Z",
        "days": 30,
        "start_block": 21895000,
        "seed_files": ["seeds/bybit_fbi_2025-02-26.csv"],
    },
}

# Tracing rules (step 2), applied in collect/rules.py and collect/trace/.
MAX_HOPS = 3                 # hop 1 = paid directly by a seed, hop 2 = paid by a hop-1 address, ...
MAX_EXPAND_PER_HOP = 500     # per hop, only this many addresses not followed before are followed (those that received
                             # the most)
MIN_USD_TO_EXPAND = 10_000   # an address must receive at least this much from traced addresses to be followed
MIN_USD_EDGE = 1             # transfers worth less than this are dropped as dust (address poisoning, spam)
FOLLOW_THROUGH_CONTRACTS = False  # True: also link A -> B when A pays a contract and the same transaction pays B
                                  # (off: on Binance it only found builder tips and bots; slow on older data)
# The snapshot a script uses when none is named: the newest folder <prefix>_<end>_<tag> with this tag. Folders with
# other tags (deeper runs, other start points) are used only when named with --snapshot.
MAIN_SNAPSHOT_TAGS = {"until": "fbi_theft", "bitcoin_until": "fbi", "tron_until": ""}
THEFT_RECIPIENTS = True      # a victim's transfer in a transaction sent by an attacker seed is part of the theft:
                             # its recipient (a plain wallet) is traced from hop 0 like a seed
MIN_USD_THROUGH_CONTRACT = 1_000_000  # ... but only for payments to contracts of at least this value
MAX_TX_LOOKUPS_PER_ADDRESS = 25   # cap on those per-transaction lookups (2 API calls each) for one address
MAX_PAGES = 40               # cap per address and endpoint (50 transfers per page); hitting it marks the address "incomplete"
BUSY_TRANSACTIONS = 5_000    # an address with more transactions than this (all time) is a bot or service, not followed
BUSY_TOKEN_TRANSFERS = 50_000  # ... same for token transfers (the main attacker wallet has about 1,000 of each)

# Valuation: native ETH at this price; tokens at the fixed prices in tokens.csv.
# Prices are rough (Blockscout, 5 Nov 2026). They are used to rank addresses and to drop dust, not as results.
ETH_PRICE_USD = 2390.0
BTC_PRICE_USD = 79500.0     # used by watch_holdings.py and step2_trace_bitcoin.py

# Bitcoin tracer (step2_trace_bitcoin.py): follows each stolen output to the transaction that spends it.
# It reuses MIN_USD_TO_EXPAND, MIN_USD_EDGE, BUSY_TRANSACTIONS and MAX_PAGES from above.
# Bitcoin APIs: both answer the same Esplora-style requests (mempool.space adds a field "sigops" that no script
# reads); they can list the transactions of one block in a different order. The scripts ask BITCOIN_API first and
# BITCOIN_API_FALLBACK when it refuses or does not answer; the pages of one address history all come from the same
# API, and a scan also moves to the other API when a later page is missing (collect/api/bitcoin.py, address_history).
MEMPOOL_API = "https://mempool.space/api"
BLOCKSTREAM_API = "https://blockstream.info/api"   # without a key: at most 700 calls an hour per IP address
BITCOIN_API = MEMPOOL_API
BITCOIN_API_FALLBACK = BLOCKSTREAM_API

# Tron (TronGrid): the Tron tracer, the walk back, the contract check, the Tron holdings and the THORChain deposits made
# on Tron. Without a key TronGrid refuses quick bursts.
TRON_API = "https://api.trongrid.io"
TRON_EXCHANGE_LIST_URL = ("https://raw.githubusercontent.com/duneanalytics/spellbook/"
                          "447a87c9068b505a54233b6b4ebf879179832201/dbt_subprojects/hourly_spellbook/"
                          "models/_sector/cex/addresses/chains/tron/cex_tron_addresses.sql")   # 149 addresses of 33 exchanges
TRX_PRICE_USD = 0.32          # rough, CoinGecko simple price on 6 Nov 2026 (USD 0.3189); USDT counts at USD 1
TRON_MIN_AMOUNT = 1           # TRX or USDT; smaller transfers into a Tron address are dust (address poisoning)
TRON_MAX_PAGES = 10           # pages of 200 per address and list; reaching it marks the address incomplete
TRON_MAX_SENDERS = 50         # trace_tron_back.py, from step 3: a receiver with more senders looks like a service
TRON_MIN_EXPAND_TRX = 1_000_000   # ... and only senders that sent at least this much TRX
TRON_MIN_EXPAND_USDT = 100_000    # ... or this much USDT into the step before are followed further back
BTC_MAX_TXS = 50_000             # cap on followed spending transactions per run; hitting it marks the run incomplete
BTC_COINJOIN_MIN_INPUTS = 5      # a spending transaction with at least this many inputs ...
BTC_COINJOIN_EQUAL_OUTPUTS = 5   # ... and at least this many outputs of exactly the same value is a CoinJoin: an exit

# THORChain links (link_thorchain.py): a deposit into a router is a swap to another chain; its memo names the
# payout address, and THORChain's payout carries the memo OUT:<deposit hash>.
THORCHAIN_ROUTERS = ["0xd37bbe5744d730a1d98d8dc97c42f0ca46ad7146",    # THORChain_Router on Ethereum (used by Bybit, 2025)
                     "0xe3985e6b61b814f7cdb188766562ba71b446b46d"]    # MAYAChain_Router: a fork with the same deposits and memos
THORCHAIN_FOLLOW_CHAINS = ["BTC"]   # payouts are looked up on these target chains; swaps to other chains are only recorded

# Labels of exchange wallets: Dune's open-source list (4,957 addresses of 328 exchanges),
# pinned to one commit so the list cannot change under us.
EXCHANGE_LIST_URL = ("https://raw.githubusercontent.com/duneanalytics/spellbook/"
                     "13cb147fb33f29477396ca92a4bc7290acbb58b7/dbt_subprojects/hourly_spellbook/"
                     "models/_sector/cex/addresses/chains/cex_evms_addresses.sql")

# Freeze lookup (step 1): stablecoin issuers that can block an address, and their on-chain events.
FREEZE_EVENTS = {
    "USDT": ("0xdac17f958d2ee523a2206206994597c13d831ec7",
             "0x42e160154868087d6bfdc0ca23d96a1c1cfa32f1b72ba9ba27b69b98a0d819dc"),   # AddedBlackList(address)
    "USDC": ("0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48",
             "0xffa4e6181777692565cf28528fc88fd1516ea86b56da075235fa575af6a4b855"),   # Blacklisted(address)
}

# Words in the public tags of a plain (non-contract) address that mark an exchange wallet, e.g. "changehero: Hot Wallet".
# No step of this folder reads it: step 2 takes Blockscout's Exchange tag instead (rules.classify).
EXCHANGE_TAG_WORDS = ["exchange", "hot wallet", "cold wallet"]

# Contract wallets that belong to a person, not to a service: followed like plain wallets.
WALLET_CONTRACT_NAMES = {"GnosisSafeProxy", "SafeProxy", "Safe"}

# Words in a contract's name or tags that tell what kind of service it is (first match wins).
SERVICE_WORDS = [
    ("mixer", ["tornado", "mixer", "railgun"]),
    ("bot", ["mev bot", "strategyexecutor", "arbitrage"]),
    ("bridge", ["bridge", "thorchain", "rootchainmanager", "lifi", "relay", "across", "stargate", "chainflip", "debridge",
                "symbiosis", "wormhole", "layerzero", "synapse", "orbiter", "allbridge", "hop protocol",
                "rango", "squid", "socket", "butter", "meson", "bungee", "cctp", "mayachain"]),
    ("lending", ["aave", "compound", "morpho", "spark", "euler", "lending"]),
    ("staking", ["delayedwithdraw", "staking", "unstake", "lido", "mantle"]),
    ("dex", ["router", "swap", "uniswap", "1inch", "aggregat", "zeroex", "cow", "settlement", "dex", "curve",
             "balancer", "paraswap", "augustus", "dodo", "route", "kyber", "odos", "pool", "pair", "vault",
             "exchange"]),
    ("token", ["weth", "token", "erc20"]),
]
