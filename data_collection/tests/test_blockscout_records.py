"""What the code that reads Blockscout makes of hand-made answers of Blockscout's shape: the records it returns and the
cache entries it writes. A replay reads only caches, so this code runs only here.

Expected values are what the functions return for these answers; every answer is in the test that uses it.
"""
from __future__ import annotations

import gzip
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from collect import config
from collect.api.bitcoin import BitcoinApis
from collect.api.blockscout import Blockscout
from collect.folders import Folders
from collect.holdings import ethereum_bitcoin as holdings
from collect.labels import load_exchanges, load_tokens, load_tron_exchanges
from collect.records import ethereum
from collect.seeds.freezes import freezes
from collect.seeds.merge import evidence_ok
from collect.snapshots import window
from collect.trace.ethereum import Tracer

import fakes
import workspace as ws

V2 = "https://eth.blockscout.com/api/v2"
ETHERSCAN_STYLE = "https://eth.blockscout.com/api"
START, END = "2026-10-29T20:00:00.000000Z", "2026-11-12T20:00:00.000000Z"
A1 = "0xa000000000000000000000000000000000000001"
USDT = "0xdac17f958d2ee523a2206206994597c13d831ec7"


def party(address: str, is_contract: bool = False, name: str | None = None, tags: tuple[str, ...] = (),
          proxy_type: str | None = None) -> dict:
    """An address object as Blockscout embeds it in its answers (checksummed hash)."""
    return {"hash": address.upper().replace("0X", "0x"), "is_contract": is_contract, "name": name,
            "proxy_type": proxy_type, "public_tags": [{"display_name": tag} for tag in tags], "metadata": None}


def native(tx_hash: str, timestamp: str, src: str, dst: str, wei: int, status: str = "ok",
           decoded: dict | None = None) -> dict:
    return {"hash": tx_hash, "status": status, "value": str(wei), "timestamp": timestamp, "block_number": 26300100,
            "from": party(src), "to": party(dst), "decoded_input": decoded, "method": "transfer"}


def internal(tx_hash: str, index: int, timestamp: str, src: dict, dst: dict, wei: int, success: bool = True) -> dict:
    return {"transaction_hash": tx_hash, "index": index, "success": success, "value": str(wei), "timestamp": timestamp,
            "block_number": 26300200, "from": src, "to": dst}


def token(tx_hash: str, log_index: int, timestamp: str, src: dict, dst: dict, contract: str, symbol: str | None,
          value: int, decimals: str | None = "6", token_decimals: str | None = "6") -> dict:
    return {"transaction_hash": tx_hash, "log_index": log_index, "timestamp": timestamp, "block_number": 26300300,
            "from": src, "to": dst, "token": {"address_hash": contract, "symbol": symbol, "decimals": token_decimals},
            "total": {"value": str(value), "decimals": decimals}}


# ---------- one answer item -> one record ----------

def test_meta_of_joins_metadata_tags_and_public_tags_once_each() -> None:
    address_object = {"hash": "0x1", "is_contract": True, "name": "Uniswap V3: Router", "proxy_type": None,
                      "metadata": {"tags": [{"name": "DEX"}, {"name": "Uniswap"}, {"name": None}]},
                      "public_tags": [{"display_name": "Uniswap"}, {"display_name": "Router"}, {}]}
    assert ethereum.meta_of(address_object) == {"is_contract": True, "delegated": False, "name": "Uniswap V3: Router",
                                      "tags": "DEX|Uniswap|Router"}


def test_meta_of_counts_an_eip7702_delegated_wallet_as_a_wallet() -> None:
    address_object = {"hash": "0x1", "is_contract": True, "name": None, "proxy_type": "eip7702"}
    assert ethereum.meta_of(address_object) == {"is_contract": False, "delegated": True, "name": "", "tags": ""}


def test_row_of_a_native_transfer() -> None:
    item = native("0xT1", "2026-10-30T01:00:00.000000Z", A1, "0xb0", 1_234_567_890_123_456_789)
    assert ethereum.transfer_row(item, "native") == {
        "tx_hash": "0xT1", "idx": "", "kind": "native", "timestamp": "2026-10-30T01:00:00.000000Z",
        "block": 26300100, "src": A1, "dst": "0xb0", "token": "", "symbol": "ETH", "amount": 1.2345678901234567}


def test_row_of_a_router_deposit_keeps_its_vault_even_without_eth() -> None:
    decoded = {"parameters": [{"name": "vault", "value": "0xVaUlT"}, {"name": "memo", "value": "=:BTC.BTC:bc1q"}]}
    item = native("0xT2", "2026-10-30T01:00:00.000000Z", A1, "0xd37b", 0, decoded=decoded)
    row = ethereum.transfer_row(item, "native")
    assert row["amount"] == 0.0 and row["vault"] == "0xvault"


@pytest.mark.parametrize("item, kind", [
    (native("0xT3", "2026-10-30T01:00:00.000000Z", A1, "0xb0", 10**18, status="error"), "native"),
    (native("0xT4", "2026-10-30T01:00:00.000000Z", A1, "0xb0", 0), "native"),
    (internal("0xT5", 1, "2026-10-30T01:00:00.000000Z", party(A1), party("0xb0"), 10**18, success=False), "internal"),
    ({"hash": "0xT6", "status": "ok", "value": "1", "from": party(A1), "to": None}, "native"),
], ids=["failed", "zero_eth_no_vault", "failed_internal", "contract_creation"])
def test_row_is_none_for_transfers_that_moved_nothing(item: dict, kind: str) -> None:
    assert ethereum.transfer_row(item, kind) is None


def test_row_of_an_internal_transfer() -> None:
    item = internal("0xT7", 3, "2026-10-30T02:00:00.000000Z", party("0xC0"), party(A1), 123_456_789_012_345_678)
    assert ethereum.transfer_row(item, "internal") == {
        "tx_hash": "0xT7", "idx": 3, "kind": "internal", "timestamp": "2026-10-30T02:00:00.000000Z",
        "block": 26300200, "src": "0xc0", "dst": A1, "token": "", "symbol": "ETH", "amount": 0.12345678901234568}


def test_row_of_a_token_transfer_uses_the_decimals_of_the_total_first() -> None:
    item = token("0xT8", 17, "2026-10-30T03:00:00.000000Z", party(A1), party("0xb0"), USDT.upper().replace("0X", "0x"),
                 "USDT", 1_234_500_000, decimals="6", token_decimals="18")
    assert ethereum.transfer_row(item, "token") == {
        "tx_hash": "0xT8", "idx": 17, "kind": "token", "timestamp": "2026-10-30T03:00:00.000000Z",
        "block": 26300300, "src": A1, "dst": "0xb0", "token": USDT, "symbol": "USDT", "amount": 1234.5}


def test_row_of_a_token_transfer_without_decimals_or_symbol() -> None:
    item = token("0xT9", 2, "2026-10-30T03:00:00.000000Z", party(A1), party("0xb0"), "0xF00", None,
                 3 * 10**18, decimals=None, token_decimals=None)
    row = ethereum.transfer_row(item, "token")
    assert (row["amount"], row["symbol"], row["token"]) == (3.0, "?", "0xf00")


# ---------- requests and pages ----------

def test_get_sends_booleans_as_lower_case_words_and_returns_none_for_404(answers: fakes.Answers,
                                                                         blockscout: Blockscout) -> None:
    answers.get(f"{V2}/addresses/{A1}/tabs", {"ok": 1}, params={"filter": "from", "verbose": "true"})
    answers.get(f"{V2}/addresses/0xunknown", status=404)
    assert blockscout.get(f"addresses/{A1}/tabs", {"filter": "from", "verbose": True}) == {"ok": 1}
    assert blockscout.get("addresses/0xunknown") is None
    assert (blockscout.calls, blockscout.retries) == (2, 0)


def test_get_items_follows_next_page_params_until_older_than_since(answers: fakes.Answers,
                                                                   blockscout: Blockscout) -> None:
    path, next_page = f"addresses/{A1}/transactions", {"block_number": 26350000, "index": 3, "items_count": 50}
    answers.get(f"{V2}/{path}", {"items": [{"timestamp": "2026-11-02T00:00:00.000000Z"},
                                           {"timestamp": "2026-11-01T00:00:00.000000Z"}],
                                 "next_page_params": next_page},
                params={"filter": "from"})
    answers.get(f"{V2}/{path}", {"items": [{"timestamp": "2026-10-30T00:00:00.000000Z"},
                                           {"timestamp": "2026-10-29T19:00:00.000000Z"}],
                                 "next_page_params": {"block_number": 1}}, params={"filter": "from", **next_page})
    items, complete = blockscout.get_items(path, {"filter": "from"}, since=START, max_pages=40)
    assert len(items) == 4 and complete is True
    items, complete = blockscout.get_items(path, {"filter": "from"}, since=START, max_pages=1)
    assert len(items) == 2 and complete is False


def test_transfers_reads_three_lists_and_keeps_the_window(answers: fakes.Answers, blockscout: Blockscout) -> None:
    other, contract = party("0xb0"), party("0xC0", is_contract=True, name="Router", tags=("DEX",))
    base = f"{V2}/addresses/{A1}"
    answers.get(f"{base}/transactions", {"items": [
        native("0xn1", "2026-10-30T01:00:00.000000Z", A1, "0xb0", 2 * 10**18),
        native("0xn0", "2026-11-12T20:00:00.000000Z", A1, "0xb0", 10**18)]}, params={"filter": "from"})
    answers.get(f"{base}/internal-transactions", {"items": [
        internal("0xi1", 4, "2026-10-31T01:00:00.000000Z", party(A1), contract, 5 * 10**17)]}, params={"filter": "from"})
    answers.get(f"{base}/token-transfers", {"items": [
        token("0xt1", 9, "2026-11-01T01:00:00.000000Z", party(A1), other, USDT, "USDT", 7_654_321)]},
        params={"filter": "from", "type": "ERC-20"})

    rows, meta, complete = blockscout.transfers(A1, "from", START, END, 40)

    assert [(row["tx_hash"], row["kind"], row["amount"]) for row in rows] == [
        ("0xn1", "native", 2.0), ("0xi1", "internal", 0.5), ("0xt1", "token", 7.654321)]
    assert complete is True
    assert meta == {A1: {"is_contract": False, "delegated": False, "name": "", "tags": ""},
                    "0xb0": {"is_contract": False, "delegated": False, "name": "", "tags": ""},
                    "0xc0": {"is_contract": True, "delegated": False, "name": "Router", "tags": "DEX"}}


def test_transfers_in_transaction_reads_internal_and_token_lists(answers: fakes.Answers,
                                                                 blockscout: Blockscout) -> None:
    answers.get(f"{V2}/transactions/0xh/internal-transactions", {"items": [
        internal("0xh", 1, "2026-10-30T01:00:00.000000Z", party("0xC0", is_contract=True), party(A1), 10**18)]})
    answers.get(f"{V2}/transactions/0xh/token-transfers", {"items": []}, params={"type": "ERC-20"})
    rows, meta = blockscout.transfers_in_transaction("0xh")
    assert [(row["src"], row["dst"], row["amount"]) for row in rows] == [("0xc0", A1, 1.0)]
    assert meta["0xc0"]["is_contract"] is True


def test_internal_fallback_reads_the_etherscan_style_list(answers: fakes.Answers, blockscout: Blockscout) -> None:
    start, end = "2026-10-29T20:00:00.000000Z", "2026-10-30T20:00:00.000000Z"
    for timestamp, closest, number in ((start, "after", {"blockNumber": "26300001"}), (end, "before", "26307000")):
        unix = int(datetime.fromisoformat(timestamp.replace("Z", "+00:00")).timestamp())
        answers.get(ETHERSCAN_STYLE, {"result": number},
                    params={"module": "block", "action": "getblocknobytime", "timestamp": unix, "closest": closest})
    seconds = int(datetime(2026, 10, 30, 1, tzinfo=timezone.utc).timestamp())
    listed = [
        {"from": A1, "to": "0xC0", "value": "3000000000000000000", "timeStamp": str(seconds), "blockNumber": "26300400",
         "transactionHash": "0xABC", "index": "0", "isError": "0"},
        {"from": A1, "to": "0xd0", "value": "1", "timeStamp": str(seconds), "blockNumber": "26300400",
         "transactionHash": "0xdef", "isError": "1"},
        {"from": "0xe0", "to": A1, "value": "1", "timeStamp": str(seconds), "blockNumber": "26300400", "hash": "0x1"},
        {"from": A1, "to": "0xf0", "value": "5", "timeStamp": str(seconds + 86400), "blockNumber": "26307500",
         "hash": "0x2"},
    ]
    answers.get(ETHERSCAN_STYLE, {"message": "OK", "result": listed},
                params={"module": "account", "action": "txlistinternal", "address": A1, "startblock": 26300001,
                        "endblock": 26307000, "sort": "asc"})
    answers.get(f"{V2}/addresses/0xc0", {"hash": "0xC0", "is_contract": True, "name": "Vault"})

    rows, meta, complete = blockscout.internal_fallback(A1, "from", start, end)

    assert rows == [{"tx_hash": "0xabc", "idx": "0", "kind": "internal", "timestamp": "2026-10-30T01:00:00.000000Z",
                     "block": 26300400, "src": A1, "dst": "0xc0", "token": "", "symbol": "ETH", "amount": 3.0}]
    assert meta == {"0xc0": {"is_contract": True, "delegated": False, "name": "Vault", "tags": ""},
                    A1: {"is_contract": False, "delegated": False, "name": "", "tags": ""}}
    assert complete is True


def test_address_info_reads_flags_and_counters(answers: fakes.Answers, blockscout: Blockscout) -> None:
    answers.get(f"{V2}/addresses/{A1}", {"hash": A1, "is_contract": False, "name": None, "has_logs": True,
                                         "public_tags": [{"display_name": "Exploiter"}], "coin_balance": "0"})
    answers.get(f"{V2}/addresses/{A1}/counters", {"transactions_count": "0", "token_transfers_count": "0"})
    answers.get(f"{V2}/addresses/0xb0", status=404)
    answers.get(f"{V2}/addresses/0xb0/counters", status=404)
    assert blockscout.address_info(A1) == {"is_contract": False, "delegated": False, "name": "", "tags": "Exploiter",
                                          "n_transactions": 0, "n_token_transfers": 0, "active": True}
    assert blockscout.address_info("0xb0") == {"is_contract": False, "delegated": False, "name": "", "tags": "",
                                              "n_transactions": 0, "n_token_transfers": 0, "active": False}


# ---------- step 1: freezes and evidence ----------

def log(timestamp: str, block: int, address: str, in_topic: bool) -> dict:
    word = "0x" + "0" * 24 + address[2:]
    unix = int(datetime.fromisoformat(timestamp.replace("Z", "+00:00")).timestamp())
    return {"timeStamp": hex(unix), "blockNumber": hex(block), "transactionHash": f"0x{block:x}",
            "topics": ["0xtopic", word] if in_topic else ["0xtopic"], "data": "0x" if in_topic else word}


def test_freezes_reads_both_issuers_inside_the_window(answers: fakes.Answers, blockscout: Blockscout,
                                                      capsys: pytest.CaptureFixture[str]) -> None:
    first = config.CASES["bybit"]["start_block"]
    last = first + int(2 * 7300)
    (usdt, usdt_topic), (usdc, usdc_topic) = config.FREEZE_EVENTS["USDT"], config.FREEZE_EVENTS["USDC"]
    answers.get(ETHERSCAN_STYLE, {"result": [log("2025-02-22T10:00:00Z", first + 5000, "0xAbCd" + "1" * 36, True),
                                             log("2025-02-24T10:00:00Z", first + 20000, "0x" + "2" * 40, True)]},
                params={"module": "logs", "action": "getLogs", "address": usdt, "topic0": usdt_topic,
                        "fromBlock": first, "toBlock": last})
    answers.get(ETHERSCAN_STYLE, {"result": [log("2025-02-21T15:00:00Z", first + 400, "0x" + "3" * 40, False)]},
                params={"module": "logs", "action": "getLogs", "address": usdc, "topic0": usdc_topic,
                        "fromBlock": first, "toBlock": last})

    rows = freezes(blockscout, "bybit", 2)

    assert rows == [
        {"address": "0x" + "3" * 40, "issuer": "USDC", "timestamp": "2025-02-21T15:00:00.000000Z",
         "tx_hash": f"0x{first + 400:x}", "block": first + 400},
        {"address": "0xabcd" + "1" * 36, "issuer": "USDT", "timestamp": "2025-02-22T10:00:00.000000Z",
         "tx_hash": f"0x{first + 5000:x}", "block": first + 5000}]
    assert capsys.readouterr().out == "  USDT: 1 freezes in the window\n  USDC: 1 freezes in the window\n"


def test_evidence_ok_looks_at_sender_receiver_authorisations_and_transfers(answers: fakes.Answers,
                                                                           blockscout: Blockscout) -> None:
    answers.get(f"{V2}/transactions/0xev", {"from": {"hash": "0xS0"}, "to": {"hash": "0xR0"},
                                            "authorization_list": [{"authority": "0xAu", "address_hash": "0xDe"}]})
    answers.get(f"{V2}/transactions/0xev/internal-transactions", {"items": [
        internal("0xev", 1, "2026-10-30T01:00:00.000000Z", party("0xC0"), party("0xF1"), 10**18)]})
    answers.get(f"{V2}/transactions/0xev/token-transfers", {"items": []}, params={"type": "ERC-20"})
    answers.get(f"{V2}/transactions/0xnone", status=404)
    assert [evidence_ok(blockscout, address, "0xev") for address in ("0xs0", "0xr0", "0xau", "0xde", "0xf1",
                                                                     "0x99")] == \
           [True, True, True, True, True, False]
    assert evidence_ok(blockscout, "0xs0", "0xnone") is False


# ---------- step 2: the tracer's cached downloads ----------

def read_gz(path: Path) -> dict:
    return json.loads(gzip.decompress(path.read_bytes()))


@pytest.fixture
def tracer(small_folders: Folders, blockscout: Blockscout) -> Tracer:
    from collect.trace.ethereum import Tracer, open_snapshot
    start, end = window("binance", 14)
    snapshot = small_folders.case("binance") / "until_2026-11-12T20_test"
    inputs, caches = open_snapshot(small_folders, "binance", snapshot)
    return Tracer(start, end, snapshot, blockscout, caches, inputs)


def test_tracer_activity_is_stored_in_activity_json(answers: fakes.Answers, tracer: Tracer) -> None:
    answers.get(f"{V2}/addresses/{A1}/counters", {"transactions_count": "12", "token_transfers_count": "3"})
    assert tracer.activity(A1) == [12, 3]
    assert tracer.activity(A1) == [12, 3]
    assert answers.count(V2) == 1
    assert json.loads((tracer.snapshot / "cache" / "activity.json").read_text()) == {A1: [12, 3]}


def test_tracer_sent_transactions_are_cached_with_the_settings_key(answers: fakes.Answers, tracer: Tracer) -> None:
    answers.get(f"{V2}/addresses/{A1}/transactions", {"items": [
        {"hash": "0xAA", "timestamp": "2026-10-30T01:00:00.000000Z", "to": {"hash": "0xC0"}, "method": "sweep"},
        {"hash": "0xbb", "timestamp": "2026-11-13T01:00:00.000000Z", "to": {"hash": "0xc0"}, "method": None},
        {"hash": "0xcc", "timestamp": "2026-10-31T01:00:00.000000Z", "to": None, "method": None}]},
        params={"filter": "from"})
    expected = {"key": [config.MAX_PAGES, START, END], "complete": True,
                "txs": {"0xaa": ["0xc0", "sweep"], "0xcc": ["", ""]}}
    assert tracer.sent_transactions(A1) == expected
    assert read_gz(tracer.snapshot / "cache" / f"{A1}_sent.json.gz") == expected
    assert tracer.sent_transactions(A1) == expected and answers.count(V2) == 1


def test_tracer_fetch_stores_rows_meta_and_completeness(answers: fakes.Answers, tracer: Tracer) -> None:
    base = f"{V2}/addresses/{A1}"
    answers.get(f"{base}/transactions", {"items": [
        native("0xn1", "2026-10-30T01:00:00.000000Z", A1, "0xb0", 2 * 10**18)]}, params={"filter": "from"})
    answers.get(f"{base}/internal-transactions", {"items": []}, params={"filter": "from"})
    answers.get(f"{base}/token-transfers", {"items": []}, params={"filter": "from", "type": "ERC-20"})

    data = tracer.fetch(A1, "from")

    stored = read_gz(tracer.snapshot / "cache" / f"{A1}_from.json.gz")
    assert stored == data
    assert list(stored) == ["key", "rows", "meta", "complete", "fetched_at"]
    assert stored["key"] == [config.MAX_PAGES, START, END] and stored["complete"] is True
    assert stored["rows"] == [{"tx_hash": "0xn1", "idx": "", "kind": "native", "timestamp": "2026-10-30T01:00:00.000000Z",
                               "block": 26300100, "src": A1, "dst": "0xb0", "token": "", "symbol": "ETH",
                               "amount": 2.0}]
    assert set(stored["meta"]) == {A1, "0xb0"}
    assert tracer.fetch(A1, "from") == data and answers.count(V2) == 3


def test_tracer_inside_caches_the_transfers_of_one_transaction(answers: fakes.Answers, tracer: Tracer) -> None:
    answers.get(f"{V2}/transactions/0xh/internal-transactions", {"items": []})
    answers.get(f"{V2}/transactions/0xh/token-transfers", {"items": [
        token("0xh", 5, "2026-10-30T01:00:00.000000Z", party("0xC0", is_contract=True), party(A1), USDT, "USDT",
              10**6)]}, params={"type": "ERC-20"})
    data = tracer.inside("0xh")
    assert read_gz(tracer.snapshot / "cache" / "tx" / "0xh.json.gz") == data
    assert [(row["kind"], row["src"], row["amount"]) for row in data["rows"]] == [("token", "0xc0", 1.0)]


# ---------- holdings and labels ----------

def test_eth_holdings_counts_eth_and_listed_tokens(answers: fakes.Answers, blockscout: Blockscout) -> None:
    tokens = load_tokens(ws.CODE / "tokens.csv")
    answers.get(f"{V2}/addresses/{A1}", {"coin_balance": "2500000000000000000"})
    answers.get(f"{V2}/addresses/{A1}/token-balances", [
        {"token": {"address_hash": USDT.upper().replace("0X", "0x"), "decimals": "6"}, "value": "1500000000"},
        {"token": {"address_hash": "0xspam", "decimals": "18"}, "value": "10"},
        {"token": {"address_hash": USDT, "decimals": "6"}, "value": "0"}])
    eth, usd, parts = holdings.eth_holdings(blockscout, A1, tokens)
    assert (eth, parts) == (2.5, "USDT 1,500")
    assert usd == 2.5 * config.ETH_PRICE_USD + 1500.0 * tokens[USDT][1]


def test_holdings_rows_of_both_chains(answers: fakes.Answers, blockscout: Blockscout, bitcoin: BitcoinApis,
                                      waits: list[float]) -> None:
    answers.get(f"{V2}/addresses/{A1}", {"coin_balance": "1000000000000000000"})
    answers.get(f"{V2}/addresses/{A1}/token-balances", [])
    answers.get(f"{config.BITCOIN_API}/address/bc1qx", {"chain_stats": {
        "funded_txo_sum": 150_000_000, "spent_txo_sum": 50_000_000, "tx_count": 7}})
    answers.get(f"{config.BITCOIN_API}/address/bc1qnone", status=404)
    now = "2026-11-29T09:00:00.000000Z"
    assert holdings.holdings_row(blockscout, bitcoin, now, "ethereum", A1, "seed", {}) == {
        "checked_at": now, "chain": "ethereum", "address": A1, "role": "seed", "native": 1.0, "native_unit": "ETH",
        "usd": 2390, "tokens": "", "n_tx": ""}
    assert holdings.holdings_row(blockscout, bitcoin, now, "bitcoin", "bc1qx", "seed", {}) == {
        "checked_at": now, "chain": "bitcoin", "address": "bc1qx", "role": "seed", "native": 1.0, "native_unit": "BTC",
        "usd": 79500, "tokens": "", "n_tx": 7}
    assert waits == [0.5]                     # a pause after each Bitcoin balance
    with pytest.raises(RuntimeError):
        holdings.btc_holdings(bitcoin, "bc1qnone")


def exchange_sql(n: int) -> str:
    """Rows of Dune's list as SQL (address unquoted); the address of row 10 is written with capital hex digits."""
    return "\n".join(f"    , (0x{format(i, '040X' if i == 10 else '040x')}, 'Exchange {i % 3}', 'Hot Wallet {i}')"
                     for i in range(n))


def test_load_exchanges_downloads_and_stores_the_list_once(small_data: Path) -> None:
    asked: list[str] = []

    def download(url: str) -> str:
        asked.append(url)
        return "SELECT * FROM (VALUES\n" + exchange_sql(1000) + "\n)"
    stored = small_data / "labels" / "exchanges.csv"
    stored.unlink()

    labels = load_exchanges(small_data / "labels", download)

    assert asked == [config.EXCHANGE_LIST_URL]
    assert len(labels) == 1000 and labels["0x" + "0" * 40] == ("Exchange 0", "Hot Wallet 0")
    assert labels["0x" + format(10, "040x")] == ("Exchange 1", "Hot Wallet 10")
    assert stored.read_text().splitlines()[:2] == [
        "address,exchange,wallet", "0x0000000000000000000000000000000000000000,Exchange 0,Hot Wallet 0"]
    assert load_exchanges(small_data / "labels", download) == labels and len(asked) == 1


def test_load_exchanges_refuses_a_short_list(small_data: Path) -> None:
    stored = small_data / "labels" / "exchanges.csv"
    stored.unlink()
    with pytest.raises(SystemExit, match="fewer than 1,000 rows"):
        load_exchanges(small_data / "labels", lambda url: exchange_sql(999))
    assert not stored.exists()


def test_load_tron_exchanges_reads_the_tron_rows(small_data: Path) -> None:
    alphabet = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
    addresses = [f"T{alphabet[i % 58]}{'b' * 30}{alphabet[i // 58]}c" for i in range(120)]
    sql = "\n".join(f"  , ('tron', '{address}', 'Ex', 'Wallet {i}')" for i, address in enumerate(addresses)) + \
        "\n  , ('ethereum', '0x" + "1" * 40 + "', 'Ex', 'W')"
    (small_data / "labels" / "tron_exchanges.csv").unlink()
    labels = load_tron_exchanges(small_data / "labels", lambda url: sql)
    assert list(labels) == addresses and labels[addresses[59]] == ("Ex", "Wallet 59")
