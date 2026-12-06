"""THORChain memos and the cached Blockscout reads of the THORChain linkers, from hand-made answers.

A deposit into THORChain names its target in a memo, e.g. =:BTC.BTC:<address>:0/10/0; on Ethereum the memo is a
parameter of a router call (raw call data when Blockscout does not decode it) or the input text of a transfer
straight to a vault."""
from __future__ import annotations

import gzip
import json
from pathlib import Path

import pytest

from collect import config
from collect.api.bitcoin import BitcoinApis
from collect.api.blockscout import Blockscout
from collect.thorchain import memos
from collect.thorchain.eth_to_bitcoin import status_of
from collect.thorchain.linker import CACHE_VERSION, Linker, LinkerCaches, deposit_record

import fakes

V2 = "https://eth.blockscout.com/api/v2"
START, END = "2026-10-29T20:00:00.000000Z", "2026-11-12T20:00:00.000000Z"
ROUTER = config.THORCHAIN_ROUTERS[0]
SENDER = "0xa000000000000000000000000000000000000001"
PAYOUT = "bc1qxrxujwxfnvz040jw76d26zhjdg5jura7hs968s"
BTC_MEMO = f"=:BTC.BTC:{PAYOUT}:0/10/0"


def deposit_call(memo: str, selector: str = "1fece7b4") -> str:
    """Call data of deposit(address vault, address asset, uint256 amount, string memo)."""
    words = ["00" * 12 + "11" * 20, "00" * 32, format(10**18, "064x"), format(128, "064x"),
             format(len(memo.encode()), "064x")]
    data = memo.encode().hex()
    return "0x" + selector + "".join(words) + data + "0" * (-len(data) % 64)


def read_gz(path: Path) -> object:
    return json.loads(gzip.decompress(path.read_bytes()))


# ---------- memos ----------

def test_memo_from_raw_reads_the_string_argument_of_a_deposit() -> None:
    assert memos.memo_from_raw(deposit_call(BTC_MEMO)) == BTC_MEMO
    assert memos.memo_from_raw(deposit_call(BTC_MEMO, "44bc937b")[2:]) == BTC_MEMO
    assert memos.memo_from_raw(deposit_call(BTC_MEMO, "a9059cbb")) == ""
    assert memos.memo_from_raw("0x1fece7b4zz") == ""


def test_text_memo_reads_printable_input_text_with_a_colon() -> None:
    assert memos.text_memo("0x" + "=:e:0xabc".encode().hex()) == "=:e:0xabc"
    assert [memos.text_memo(data) for data in ("0x" + b"hello".hex(), "0xff00", "0x" + b"a:\x01".hex(),
                                               "0xnothex")] == [
        "", "", "", ""]


def test_parse_memo_of_swaps_and_other_memos() -> None:
    assert memos.parse_memo(BTC_MEMO) == {"memo_type": "swap", "target_asset": "BTC.BTC", "target_chain": "BTC",
                                       "target_kind": "layer1", "payout_address": PAYOUT,
                                       "refund_address": ""}
    assert memos.parse_memo("=:b:bc1qx/bc1qrefund:0")["target_asset"] == "BTC.BTC"
    assert memos.parse_memo("=:b:bc1qx/bc1qrefund:0")["refund_address"] == "bc1qrefund"
    assert [memos.parse_memo(f"swap:{asset}:x")["target_kind"] for asset in ("BTC/BTC", "BTC~BTC", "BTC-BTC", "e")] == [
        "synth", "trade", "secured", "layer1"]
    assert memos.parse_memo("s:THOR.RUNE")["target_chain"] == "THOR"
    assert memos.parse_memo("OUT:ABC") == {"memo_type": "out", "target_asset": "", "target_chain": "", "target_kind": "",
                                        "payout_address": "", "refund_address": ""}
    assert [memos.memo_type(memo) for memo in ("", " Refund :x", "=:e:0x1")] == ["", "refund", "="]


def test_status_of_a_deposit() -> None:
    from collect.thorchain import tron_to_bitcoin
    swap = {"memo": BTC_MEMO, **memos.parse_memo(BTC_MEMO)}
    follow, address = {"BTC"}, swap["payout_address"]
    assert status_of(swap, [1], [1], follow, set()) == "linked_and_refund"
    assert status_of(swap, [], [1], follow, set()) == "refunded"
    assert status_of(swap, [], [], follow, {address}) == "payout_history_incomplete"
    assert status_of(swap, [], [], follow, set()) == "no_payout_found"
    assert status_of(swap, [], [], {"ETH"}, set()) == "target_not_followed"
    assert status_of({**swap, "payout_address": "thorname"}, [], [], follow, set()) == "not_a_bitcoin_address"
    assert status_of({"memo": "", **memos.parse_memo("")}, [], [], follow, set()) == "no_memo"
    assert status_of({"memo": "OUT:1", **memos.parse_memo("OUT:1")}, [], [], follow, set()) == "not_a_swap"
    synth = memos.parse_memo("=:BTC/BTC:bc1q")
    assert status_of({"memo": "x", **synth}, [], [], follow, set()) == "stays_on_thorchain"
    assert tron_to_bitcoin.status_of(swap, [1], set()) == "linked"
    assert tron_to_bitcoin.status_of(synth, [], set()) == "stays_on_thorchain"


def test_deposit_record_of_a_transaction_item() -> None:
    decoded = {"parameters": [{"name": "vault", "value": "0xVaUlT"}, {"name": "asset", "value": "0xAsSeT"},
                              {"name": "memo", "value": BTC_MEMO}]}
    item = {"hash": "0xHASH", "to": {"hash": ROUTER.upper().replace("0X", "0x")}, "timestamp": "2026-10-30T01:00:00Z",
            "decoded_input": decoded, "raw_input": "0x", "method": "depositWithExpiry"}
    assert deposit_record(item) == {"hash": "0xhash", "to": ROUTER, "timestamp": "2026-10-30T01:00:00Z",
                                    "memo": BTC_MEMO, "vault": "0xvault", "asset": "0xasset",
                                    "method": "depositWithExpiry"}
    raw_only = {"hash": "0xH2", "to": None, "raw_input": deposit_call("=:e:0x1")}
    assert deposit_record(raw_only)["memo"] == "=:e:0x1"
    text = {"hash": "0xH3", "raw_input": "0x" + "=:b:bc1q".encode().hex()}
    assert deposit_record(text) == {"hash": "0xh3", "to": "", "timestamp": "", "memo": "=:b:bc1q", "vault": "",
                                    "asset": "", "method": ""}


# ---------- the linker's cached Blockscout reads ----------

@pytest.fixture
def linker(tmp_path: Path, blockscout: Blockscout, bitcoin: BitcoinApis) -> Linker:
    return Linker(START, END, blockscout, bitcoin, LinkerCaches.in_snapshot(tmp_path))


def test_sender_txs_keeps_router_calls_and_text_memos(answers: fakes.Answers, linker: Linker, tmp_path: Path) -> None:
    answers.get(f"{V2}/addresses/{SENDER}/transactions", {"items": [
        {"hash": "0xR", "to": {"hash": ROUTER}, "timestamp": "2026-10-30T01:00:00.000000Z", "raw_input": "0x",
         "decoded_input": {"parameters": [{"name": "memo", "value": BTC_MEMO}]}, "method": "deposit"},
        {"hash": "0xT", "to": {"hash": "0xvault"}, "timestamp": "2026-10-30T02:00:00.000000Z",
         "raw_input": "0x" + "=:e:0x1".encode().hex()},
        {"hash": "0xN", "to": {"hash": "0xelse"}, "timestamp": "2026-10-30T03:00:00.000000Z", "raw_input": "0x"}]},
        params={"filter": "from"})
    path = tmp_path / "cache" / "thorchain" / "eth" / f"{SENDER}.json.gz"
    path.write_bytes(gzip.compress(json.dumps({"complete": True, "txs": []}).encode()))

    stored = linker.sender_txs(SENDER)

    assert stored["v"] == CACHE_VERSION and stored["complete"] is True
    assert [(row["hash"], row["memo"]) for row in stored["txs"]] == [("0xr", BTC_MEMO), ("0xt", "=:e:0x1")]
    assert read_gz(path) == stored
    assert linker.sender_txs(SENDER) == stored and answers.count(V2) == 1


def test_one_deposit_falls_back_to_the_router_event(answers: fakes.Answers, linker: Linker, tmp_path: Path) -> None:
    answers.get(f"{V2}/transactions/0xd1", {"hash": "0xD1", "to": {"hash": ROUTER}, "timestamp": "t", "raw_input": "0x"})
    answers.get(f"{V2}/transactions/0xd1/logs", {"items": [
        {"address": {"hash": "0xother"}, "decoded": {"parameters": [{"name": "memo", "value": "x"}]}},
        {"address": {"hash": ROUTER}, "decoded": {"parameters": [{"name": "asset", "value": "0xAsSeT"},
                                                                 {"name": "memo", "value": BTC_MEMO}]}}]})
    answers.get(f"{V2}/transactions/0xd2", status=404)
    answers.get(f"{V2}/transactions/0xd2/logs", {"items": []})
    assert linker.one_deposit("0xd1") == {"hash": "0xd1", "to": ROUTER, "timestamp": "t", "memo": BTC_MEMO,
                                          "vault": "", "asset": "0xasset", "method": ""}
    assert linker.one_deposit("0xd2") == {"hash": "0xd2", "to": "", "timestamp": "", "memo": "", "vault": "",
                                          "asset": "", "method": ""}
    assert read_gz(tmp_path / "cache" / "thorchain" / "tx" / "0xd2.json.gz")["to"] == ""


def test_refunds_with_their_memos_are_cached_only_when_complete(answers: fakes.Answers, linker: Linker,
                                                                tmp_path: Path) -> None:
    def item(h: str, timestamp: str, src: str, wei: int) -> dict:
        return {"transaction_hash": h, "index": 1, "success": True, "value": str(wei), "timestamp": timestamp,
                "block_number": 1, "from": {"hash": src}, "to": {"hash": SENDER}}
    answers.get(f"{V2}/addresses/{SENDER}/internal-transactions", {"items": [
        item("0xr1", "2026-10-31T00:00:00.000000Z", ROUTER, 10**18),
        item("0xr1", "2026-10-31T00:00:00.000000Z", ROUTER, 5 * 10**17),
        item("0xr2", "2026-11-13T00:00:00.000000Z", ROUTER, 10**18),
        item("0xr3", "2026-10-31T00:00:00.000000Z", "0xnotarouter", 10**18)]}, params={"filter": "to"})
    answers.get(f"{V2}/transactions/0xr1", {"decoded_input": {"parameters": [{"name": "memo", "value": "REFUND:AB"}]}})

    stored = linker.refunds(SENDER, tokens_too=False)

    assert stored == {"complete": True, "items": [{"tx": "0xr1", "timestamp": "2026-10-31T00:00:00.000000Z",
                                                   "symbol": "ETH", "amount": 1.5, "memo": "REFUND:AB"}]}
    assert read_gz(tmp_path / "cache" / "thorchain" / "refunds" / f"{SENDER}.json.gz") == stored


def test_deposit_memo_of_the_trace_from_addresses(answers: fakes.Answers, blockscout: Blockscout,
                                                  tmp_path: Path) -> None:
    from collect.cache import GzipJsonFiles
    from collect.reports.start_list import deposit_memo
    memos = GzipJsonFiles(tmp_path / "deposit", damaged_is_missing=True)
    answers.get(f"{V2}/transactions/0xa1", {"decoded_input": {"parameters": [{"name": "memo", "value": BTC_MEMO}]}})
    answers.get(f"{V2}/transactions/0xa2", {"raw_input": deposit_call("=:e:0x2")})
    answers.get(f"{V2}/transactions/0xa3", {"raw_input": "0x" + "=:b:bc1q".encode().hex()})
    answers.get(f"{V2}/transactions/0xa4", status=404)
    assert [deposit_memo(blockscout, memos, h) for h in ("0xa1", "0xa2", "0xa3", "0xa4")] == [
        BTC_MEMO, "=:e:0x2", "=:b:bc1q", ""]
    assert read_gz(tmp_path / "deposit" / "0xa2.json.gz") == {"memo": "=:e:0x2"}
