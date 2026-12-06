"""The columns of every csv file the scripts write, in their order: each list is the header of its file.

The network files of steps 3 and 4 (except joined_edges.csv) and thorchain_to_eth.csv take their columns from the
tables that pandas builds for them.
"""

# ---------- the seeds and the lists that step 1 reads (data/<case>/, data/labels/) ----------

# a seed file in seeds/ (step 0 writes the FBI's)
SEED_FILE = ["address", "chain", "role", "source", "evidence_tx", "note"]
# seeds.csv: the merged and checked seeds (step 1)
SEEDS = ["address", "chain", "role", "source", "evidence_tx", "evidence_ok", "is_contract", "delegated", "name",
         "tags", "n_transactions", "n_token_transfers", "active", "exchange_label", "note"]
# freezes.csv: USDT and USDC freezes in the window (step 1)
FREEZES = ["address", "issuer", "timestamp", "tx_hash", "block"]
# labels/exchanges.csv and labels/tron_exchanges.csv: Dune's lists
EXCHANGE_LABELS = ["address", "exchange", "wallet"]

# ---------- a trace (step 2): transfers.csv, addresses.csv and the files of one chain ----------

# transfers.csv of an Ethereum trace; the Tron and the Bitcoin traces add columns
TRANSFERS = ["tx_hash", "idx", "kind", "timestamp", "block", "src", "dst", "token", "symbol", "amount", "usd", "hop",
             "via"]
TRON_TRANSFERS = TRANSFERS + ["chain", "memo"]
BITCOIN_TRANSFERS = TRANSFERS + ["chain", "change", "memo"]
# addresses.csv of an Ethereum or a Tron trace; the Bitcoin trace adds columns
ADDRESSES = ["address", "role", "exit_type", "label", "hop", "first_seen", "expanded", "complete", "is_contract",
             "name", "tags", "seed_source"]
BITCOIN_ADDRESSES = ADDRESSES + ["n_tx", "received_btc", "held_btc"]
# skipped_tokens.csv of an Ethereum trace
SKIPPED_TOKENS = ["token", "symbol", "transfers", "example_tx"]
# bridge_memos.csv of a Tron trace
TRON_BRIDGE_MEMOS = ["tx_hash", "timestamp", "src", "dst", "amount", "symbol", "usd", "memo", "asset", "destination"]
# bridge_memos.csv of a Bitcoin trace
BITCOIN_BRIDGE_MEMOS = ["txid", "timestamp", "block", "from_addresses", "to_addresses", "stolen_btc", "memo", "asset",
                        "destination"]
# outputs.csv of a Bitcoin trace
BITCOIN_OUTPUTS = ["txid", "vout", "address", "btc", "stolen_btc", "created_at", "block", "hop", "spent_by",
                   "spent_at", "state"]
# clusters.csv of a Bitcoin trace
BITCOIN_CLUSTERS = ["address", "cluster", "cluster_size", "in_network"]
# start_list.csv of a trace from given addresses (trace_from_addresses.py)
START_LIST = ["address", "memos", "memo_usd", "first_memo", "last_memo", "thorchain_transfers", "thorchain_usd",
              "linked_usd", "first_thorchain", "last_thorchain", "status", "role", "exit_type", "label"]
# thorchain_out_links.csv of the same trace
THORCHAIN_OUT_LINKS = ["tx_hash", "timestamp", "src", "dst", "amount", "symbol", "usd", "vault", "memo", "status",
                       "tron_tx", "tron_time", "tron_src", "tron_amount", "tron_usd", "tron_memo"]

# ---------- the THORChain links ----------

# thorchain_links.csv (link_thorchain.py)
THORCHAIN_LINKS = ["eth_tx", "timestamp", "block", "sender", "router", "via", "symbol", "amount", "usd", "to",
                   "vault", "memo", "memo_type", "target_asset", "target_chain", "target_kind", "payout_address",
                   "refund_address", "status", "btc_txids", "n_payouts", "btc", "first_payout_at", "delay_minutes",
                   "refund_txs", "refund_amount", "eth_out_txs"]
# thorchain_payouts.csv (link_thorchain.py)
THORCHAIN_PAYOUTS = ["eth_tx", "sender", "router", "address", "txid", "vout", "btc", "block_time", "block",
                     "source_label"]
# thorchain_vaults.csv (link_thorchain.py)
THORCHAIN_VAULTS = ["vault", "named_in_deposits", "sent_vault_memos", "role_in_snapshot", "router_calls",
                    "router_calls_usd", "direct_deposits", "direct_deposits_usd"]
# tron_to_bitcoin_links.csv (link_tron_to_bitcoin.py)
TRON_TO_BITCOIN_LINKS = ["tron_tx", "timestamp", "group", "sender", "vault", "amount", "symbol", "usd", "memo",
                         "target_asset", "target_kind", "payout_address", "refund_address", "status", "btc_txids",
                         "n_payouts", "vouts", "btc", "btc_usd", "first_payout_at", "delay_minutes",
                         "payout_after_window"]
# tron_to_bitcoin_payouts.csv and tron_to_bitcoin_payouts_late.csv (link_tron_to_bitcoin.py)
TRON_TO_BITCOIN_PAYOUTS = ["tron_tx", "group", "sender", "address", "txid", "vout", "btc", "usd", "block_time",
                           "block", "after_window", "source_label"]
# thorchain_into_eth.csv (link_thorchain_into_eth.py)
THORCHAIN_INTO_ETH = ["eth_tx", "timestamp", "recipient", "amount", "usd", "vault", "memo", "deposit_hash", "status",
                      "deposit_chain", "deposit_time", "deposit_senders", "deposit_amount", "deposit_asset",
                      "deposit_memo", "delay_minutes"]
# tron_inflow.csv (trace_tron_back.py)
TRON_INFLOW = ["level", "depositor", "tx_hash", "timestamp", "sender", "sender_class", "asset", "amount"]

# ---------- checks, holdings and the joined network ----------

# contract_exits.csv (check_tron_contracts.py)
CONTRACT_EXITS = ["address", "hop", "usd_in", "name", "creator", "creator_contracts", "created_by_contract",
                  "code_hash", "creation_tx", "trx_now", "usdt_now", "usdt_out", "trx_out", "n_out", "receivers",
                  "top_receiver", "top_receiver_class", "usd_out_by_class", "on_blocklist", "complete"]
# recoveries.csv (find_recoveries.py)
RECOVERIES = ["tx_hash", "idx", "timestamp", "in_window", "source", "token", "symbol", "listed", "token_note",
              "amount", "usd", "usd_blockscout_now", "src", "src_role", "src_tags", "src_other_snapshots", "dst",
              "dst_role", "mover", "kind", "tx_sender", "tx_sender_role", "called", "called_name", "called_tags",
              "method", "tx_status"]
# holdings_log.csv (watch_holdings.py)
HOLDINGS_LOG = ["checked_at", "chain", "address", "role", "native", "native_unit", "usd", "tokens", "n_tx"]
# holdings_log_tron.csv (watch_holdings_tron.py)
TRON_HOLDINGS_LOG = ["checked_at", "chain", "address", "group", "trx", "trx_staked", "usdt", "usd", "last_activity"]
# freezes_tron.csv (watch_holdings_tron.py)
TRON_FREEZES = ["checked_at", "address", "group", "usdt", "blacklisted"]
# joined_edges.csv (step4_join_chains.py)
JOINED_EDGES = ["src", "dst", "weight", "n_transfers", "first", "last", "assets", "chain", "source"]
