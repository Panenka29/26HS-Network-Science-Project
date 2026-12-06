"""What the code that reads TronGrid makes of hand-made answers of TronGrid's shape: base58 addresses, the pages of a
list, the Tron tracer's cache entries, the deposits of THORChain swaps, the contract check and the Tron holdings.
A replay reads only caches, so this code runs only here."""
from __future__ import annotations

import gzip
import json
from pathlib import Path

import pandas as pd
import pytest

from collect import config
from collect import domain
from collect.api.blockscout import Blockscout
from collect.api.trongrid import TronGrid
from collect.cache import GzipJsonFiles, JsonFiles
from collect.folders import Folders
from collect.holdings import tron as tron_holdings
from collect.records import tron as records
from collect.snapshots import window
from collect.thorchain import into_ethereum
from collect.trace.tron import TronTracer

import fakes

TRONGRID = config.TRON_API
USDT = domain.TRON_USDT
USDT_HEX = "41a614f803b6fd780986a42c78ec9c7f77e6ded13c"
HEX_A, HEX_B, HEX_C = "41" + "11" * 20, "41" + "22" * 20, "41" + "33" * 20


def tron(hex41: str) -> str:
    return domain.tron_address(hex41)


def read_gz(path: Path) -> object:
    return json.loads(gzip.decompress(path.read_bytes()))


def trx_item(txid: str, ms: int, owner: str, to: str, sun: int, note: str = "", result: str = "SUCCESS",
             kind: str = "TransferContract") -> dict:
    value = {"owner_address": owner, "to_address": to, "amount": sun} if kind == "TransferContract" else \
        {"owner_address": owner, "contract_address": to, "call_value": sun, "data": "a9059cbb"}
    raw = {"contract": [{"type": kind, "parameter": {"value": value}}], "timestamp": ms - 3000}
    if note:
        raw["data"] = note.encode().hex()
    return {"txID": txid, "block_timestamp": ms, "blockNumber": 77_000_000, "ret": [{"contractRet": result}],
            "raw_data": raw}


def usdt_item(txid: str, ms: int, src: str, dst: str, value: int, kind: str = "Transfer") -> dict:
    return {"transaction_id": txid, "block_timestamp": ms, "from": src, "to": dst, "type": kind, "value": str(value),
            "token_info": {"address": USDT, "decimals": 6, "symbol": "USDT"}}


def internal_item(txid: str, ms: int, src_hex: str, dst_hex: str, sun: int, rejected: bool = False) -> dict:
    return {"tx_id": txid, "internal_tx_id": f"{txid}-0", "block_timestamp": ms, "from_address": src_hex,
            "to_address": dst_hex, "data": {"call_value": {"_": sun}, "rejected": rejected}}


# ---------- addresses ----------

def test_tron_address_and_its_inverse() -> None:
    assert tron(USDT_HEX) == USDT
    assert domain.tron_hex20(USDT) == USDT_HEX[2:]
    assert domain.tron_hex20(tron(HEX_A)) == HEX_A[2:]


def test_as_base58_leaves_base58_addresses_and_converts_hex() -> None:
    from collect.checks import tron_contracts
    assert [tron_contracts.as_base58(a) for a in (USDT, USDT_HEX, "", None)] == [USDT, USDT, "", None]


# ---------- pages ----------

def test_tron_pages_follows_the_next_link(answers: fakes.Answers, trongrid: TronGrid) -> None:
    url = f"{TRONGRID}/v1/accounts/{tron(HEX_A)}/transactions"
    next_page = f"{url}?fingerprint=page2&limit=200&only_from=true"
    answers.get(url, {"data": [{"n": 1}, {"n": 2}], "meta": {"links": {"next": next_page}}},
                params={"only_from": "true", "limit": 200})
    answers.get(next_page, {"data": [{"n": 3}], "meta": {}})
    params = {"only_from": "true", "limit": 200}
    assert trongrid.pages(f"accounts/{tron(HEX_A)}/transactions", params) == ([{"n": 1}, {"n": 2}, {"n": 3}], True)
    one_page = TronGrid(trongrid.transport, max_pages=1)
    assert one_page.pages(f"accounts/{tron(HEX_A)}/transactions", params) == ([{"n": 1}, {"n": 2}], False)


# ---------- the Tron tracer ----------

@pytest.fixture
def tracer(small_folders: Folders, trongrid: TronGrid) -> TronTracer:
    from collect.trace.tron import TronTracer, open_snapshot
    start, end = window("binance", 14)
    snapshot = small_folders.case("binance") / "tron_until_2026-11-12T20_test"
    inputs, caches = open_snapshot(small_folders, "binance", snapshot)
    return TronTracer(start, end, snapshot, trongrid, caches, inputs)


def test_tron_tracer_transfers_in_and_out(answers: fakes.Answers, tracer: TronTracer) -> None:
    a, b, c = tron(HEX_A), tron(HEX_B), tron(HEX_C)
    ms = tracer.start_ms + 60_000
    window = {"min_timestamp": tracer.start_ms, "max_timestamp": tracer.end_ms - 1, "limit": 200}
    answers.get(f"{TRONGRID}/v1/accounts/{a}/transactions", {"data": [
        trx_item("t1", ms, HEX_A, HEX_B, 2_500_001, note="=:e:0xabc:0/1/0"),
        trx_item("t2", ms + 1, HEX_A, HEX_C, 7_000_000, kind="TriggerSmartContract"),
        trx_item("t3", ms + 2, HEX_A, HEX_B, 1_000_000, result="REVERT"),
        trx_item("t4", ms + 3, HEX_A, HEX_B, 1_000_000, note="\x00\x01")], "meta": {}},
        params={"only_from": "true", **window})
    answers.get(f"{TRONGRID}/v1/accounts/{a}/transactions/trc20", {"data": [
        usdt_item("u0", ms, a, b, 5, kind="Approval"), usdt_item("u1", ms + 4, a, c, 7_654_321)], "meta": {}},
        params={"only_from": "true", "contract_address": USDT, **window})

    out = tracer.transfers(a, "from")

    assert out == {"key": [tracer.start_ms, tracer.end_ms, config.TRON_MAX_PAGES], "complete": True, "rows": [
        {"tx_hash": "t1", "idx": 0, "kind": "trx", "ms": ms, "block": 77_000_000, "src": a, "dst": b, "token": "",
         "symbol": "TRX", "amount": 2.500001, "memo": "=:e:0xabc:0/1/0"},
        {"tx_hash": "t2", "idx": 0, "kind": "trx_call", "ms": ms + 1, "block": 77_000_000, "src": a, "dst": c,
         "token": "", "symbol": "TRX", "amount": 7.0, "memo": ""},
        {"tx_hash": "t4", "idx": 0, "kind": "trx", "ms": ms + 3, "block": 77_000_000, "src": a, "dst": b, "token": "",
         "symbol": "TRX", "amount": 1.0, "memo": ""},
        {"tx_hash": "u1", "idx": 1, "kind": "trc20", "ms": ms + 4, "block": "", "src": a, "dst": c, "token": USDT,
         "symbol": "USDT", "amount": 7.654321, "memo": ""}]}
    assert read_gz(tracer.snapshot / "cache" / f"{a}_from.json.gz") == out
    assert tracer.transfers(a, "from") == out and answers.count(TRONGRID) == 2


def test_tron_tracer_inflow_includes_trx_paid_by_contracts(answers: fakes.Answers, tracer: TronTracer) -> None:
    a = tron(HEX_A)
    ms = tracer.start_ms + 60_000
    window = {"min_timestamp": tracer.start_ms, "max_timestamp": tracer.end_ms - 1, "limit": 200}
    answers.get(f"{TRONGRID}/v1/accounts/{a}/transactions", {"data": []}, params={"only_to": "true", **window})
    answers.get(f"{TRONGRID}/v1/accounts/{a}/transactions/trc20", {"data": []},
                params={"only_to": "true", "contract_address": USDT, **window})
    answers.get(f"{TRONGRID}/v1/accounts/{a}/internal-transactions", {"data": [
        internal_item("i1", ms, HEX_C, HEX_A, 3_333_333), internal_item("i2", ms, HEX_C, HEX_A, 5, rejected=True),
        internal_item("i3", ms, HEX_C, HEX_A, 0)]}, params={"only_to": "true", **window})
    out = tracer.transfers(a, "to")
    assert out["complete"] is True
    assert out["rows"] == [{"tx_hash": "i1", "idx": "i1-0", "kind": "trx_internal", "ms": ms, "block": "",
                            "src": tron(HEX_C), "dst": a, "token": "", "symbol": "TRX", "amount": 3.333333, "memo": ""}]


def test_trx_transfer_rows_of_transfers_and_contract_calls_with_trx() -> None:
    a, b, c = tron(HEX_A), tron(HEX_B), tron(HEX_C)
    assert records.trx_transfer(trx_item("t1", 5000, HEX_A, HEX_B, 2_500_001, note="=:e:0xabc:0/1/0")) == {
        "tx_hash": "t1", "idx": 0, "kind": "trx", "ms": 5000, "block": 77_000_000, "src": a, "dst": b, "token": "",
        "symbol": "TRX", "amount": 2.500001, "memo": "=:e:0xabc:0/1/0"}
    call = records.trx_transfer(trx_item("t2", 5001, HEX_A, HEX_C, 7_000_000, kind="TriggerSmartContract"))
    assert (call["kind"], call["dst"], call["amount"], call["memo"]) == ("trx_call", c, 7.0, "")
    assert records.trx_transfer(trx_item("t3", 5002, HEX_A, HEX_B, 1, note="\x00\x01"))["memo"] == ""
    assert records.trx_transfer(trx_item("t4", 5003, HEX_A, HEX_B, 1, result="REVERT")) is None
    assert records.trx_transfer(trx_item("t5", 5004, HEX_A, HEX_C, 0, kind="TriggerSmartContract")) is None
    assert records.trx_transfer(trx_item("t6", 5005, HEX_A, HEX_B, 1, kind="FreezeBalanceV2Contract")) is None


def test_usdt_transfer_rows_keep_the_place_in_the_list_and_skip_approvals() -> None:
    a, b = tron(HEX_A), tron(HEX_B)
    assert records.usdt_transfer(3, usdt_item("u1", 6000, a, b, 7_654_321)) == {
        "tx_hash": "u1", "idx": 3, "kind": "trc20", "ms": 6000, "block": "", "src": a, "dst": b, "token": USDT,
        "symbol": "USDT", "amount": 7.654321, "memo": ""}
    assert records.usdt_transfer(0, usdt_item("u0", 6000, a, b, 5, kind="Approval")) is None


def test_internal_trx_transfer_rows_skip_rejected_and_empty_calls() -> None:
    assert records.internal_trx_transfer(internal_item("i1", 7000, HEX_C, HEX_A, 3_333_333)) == {
        "tx_hash": "i1", "idx": "i1-0", "kind": "trx_internal", "ms": 7000, "block": "", "src": tron(HEX_C),
        "dst": tron(HEX_A), "token": "", "symbol": "TRX", "amount": 3.333333, "memo": ""}
    assert records.internal_trx_transfer(internal_item("i2", 7000, HEX_C, HEX_A, 5, rejected=True)) is None
    assert records.internal_trx_transfer(internal_item("i3", 7000, HEX_C, HEX_A, 0)) is None
    assert records.internal_trx_transfer({**internal_item("i4", 7000, HEX_C, HEX_A, 5), "from_address": ""}) is None


def test_tron_tracer_contract_check_is_stored_in_contracts_json(answers: fakes.Answers, tracer: TronTracer) -> None:
    for address, answer in (("TContract", {"bytecode": "6080", "name": "SunSwapV2Router"}),
                            ("TCreated", {"contract_address": "41ab"}), ("TWallet", {})):
        answers.post(f"{TRONGRID}/wallet/getcontract", {"value": address, "visible": True}, answer)
    assert [tracer.contract(a) for a in ("TContract", "TCreated", "TWallet")] == \
           [[True, "SunSwapV2Router"], [True, ""], [False, ""]]
    assert json.loads((tracer.snapshot / "cache" / "contracts.json").read_text()) == {
        "TContract": [True, "SunSwapV2Router"], "TCreated": [True, ""], "TWallet": [False, ""]}


# ---------- one step back on Tron ----------

def test_inflow_keeps_transfers_into_the_address(answers: fakes.Answers, trongrid: TronGrid, tmp_path: Path) -> None:
    from collect.trace.tron_back import inflow
    a = tron(HEX_A)
    common_params = {"only_to": "true", "min_timestamp": 1000, "max_timestamp": 9000, "limit": 200}
    answers.get(f"{TRONGRID}/v1/accounts/{a}/transactions", {"data": [
        trx_item("t1", 2000, HEX_B, HEX_A, 4_000_000), trx_item("t2", 2001, HEX_A, HEX_B, 1),
        trx_item("t3", 2002, HEX_B, HEX_A, 9, result="OUT_OF_ENERGY")]}, params=common_params)
    answers.get(f"{TRONGRID}/v1/accounts/{a}/transactions/trc20", {"data": [
        usdt_item("u1", 3000, tron(HEX_C), a, 250_000_000), usdt_item("u2", 3001, tron(HEX_C), a, 1, kind="Approval")]},
        params={**common_params, "contract_address": USDT})
    record = inflow(trongrid, GzipJsonFiles(tmp_path), a, 1000, 9000)
    assert record == {"complete": True, "rows": [
        {"tx_hash": "t1", "ms": 2000, "sender": tron(HEX_B), "asset": "TRX", "amount": 4.0},
        {"tx_hash": "u1", "ms": 3000, "sender": tron(HEX_C), "asset": "USDT", "amount": 250.0}]}
    assert read_gz(tmp_path / f"{a}_9000.json.gz") == record


def test_tron_vaults_from_cached_deposits_and_ethereum_vaults(tmp_path: Path) -> None:
    cache = tmp_path / "cache" / "thorchain_into_eth" / "tron"
    cache.mkdir(parents=True)
    trx_deposit = {"found": True, "tx": trx_item("h1", 1, HEX_A, HEX_B, 5)}
    usdt_call = trx_item("h2", 1, HEX_A, USDT_HEX, 0, kind="TriggerSmartContract")
    usdt_call["raw_data"]["contract"][0]["parameter"]["value"]["data"] = "a9059cbb" + "0" * 24 + HEX_C[2:] + "0" * 64
    for h, record in (("h1", trx_deposit), ("h2", {"found": True, "tx": usdt_call}), ("h3", {"found": False,
                                                                                             "tx": None})):
        (cache / f"{h}.json.gz").write_bytes(gzip.compress(json.dumps(record).encode()))
    payouts = pd.DataFrame({"deposit_hash": ["h1", "h2", "h3", "h4"],
                            "vault": ["0x" + "44" * 20, None, "0x" + "44" * 20, "not hex"]})
    deposits = into_ethereum.stored_tron_deposits(tmp_path)
    assert records.tron_vaults(deposits, payouts) == {tron(HEX_B), tron(HEX_C), tron("41" + "44" * 20)}


# ---------- deposits of THORChain swaps on Tron ----------

def test_tron_deposit_is_cached_found_or_not(answers: fakes.Answers, trongrid: TronGrid, tmp_path: Path) -> None:
    deposits = GzipJsonFiles(tmp_path / "tron", damaged_is_missing=True)
    deposit = trx_item("h1", 5000, HEX_A, HEX_B, 1_000_000, note="=:ETH.ETH:0xabc")
    answers.post(f"{TRONGRID}/wallet/gettransactionbyid", {"value": "h1"}, deposit)
    answers.post(f"{TRONGRID}/wallet/gettransactionbyid", {"value": "h2"}, {})
    assert into_ethereum.tron_deposit(trongrid, deposits, "h1") == deposit
    assert into_ethereum.tron_deposit(trongrid, deposits, "h2") is None
    assert read_gz(tmp_path / "tron" / "h1.json.gz") == {"found": True, "tx": deposit}
    assert read_gz(tmp_path / "tron" / "h2.json.gz") == {"found": False, "tx": None}


def test_tron_summary_of_trx_and_trc20_deposits() -> None:
    when = "2026-10-30T00:00:00.000000Z"
    ms = 1_793_318_400_000
    trx = trx_item("h1", ms + 3000, HEX_A, HEX_B, 2_500_000, note="=:e:0xabc")
    assert records.tron_summary(trx) == (tron(HEX_A), 2.5, "TRX", "=:e:0xabc", when)
    usdt = trx_item("h2", ms + 3000, HEX_A, USDT_HEX, 0, kind="TriggerSmartContract", note="=:b:bc1q")
    usdt["raw_data"]["contract"][0]["parameter"]["value"]["data"] = (
        "a9059cbb" + "0" * 24 + HEX_C[2:] + format(7_000_000, "064x"))
    assert records.tron_summary(usdt) == (tron(HEX_A), 7.0, "USDT", "=:b:bc1q", when)
    other_token = json.loads(json.dumps(usdt).replace(USDT_HEX, HEX_B))
    assert records.tron_summary(other_token) == (tron(HEX_A), 7_000_000, tron(HEX_B), "=:b:bc1q", when)
    call = trx_item("h3", ms + 3000, HEX_A, HEX_B, 0, kind="TriggerSmartContract")
    assert records.tron_summary(call) == (tron(HEX_A), "", f"TriggerSmartContract {tron(HEX_B)}", "", when)


def test_payout_call_keeps_the_vault_method_and_memo(answers: fakes.Answers, blockscout: Blockscout,
                                                     tmp_path: Path) -> None:
    calls = GzipJsonFiles(tmp_path / "tx", damaged_is_missing=True)
    answers.get("https://eth.blockscout.com/api/v2/transactions/0xp1", {
        "from": {"hash": "0xVaUlT"}, "method": "transferOut",
        "decoded_input": {"parameters": [{"name": "to", "value": "0xr"}, {"name": "memo", "value": "OUT:ABC"}]}})
    answers.get("https://eth.blockscout.com/api/v2/transactions/0xp2", status=404)
    assert into_ethereum.payout_call(blockscout, calls, "0xp1") == {"from": "0xvault", "method": "transferOut",
                                                                "memo": "OUT:ABC"}
    assert into_ethereum.payout_call(blockscout, calls, "0xp2") == {"from": "", "method": "", "memo": ""}
    assert read_gz(tmp_path / "tx" / "0xp1.json.gz") == {"from": "0xvault", "method": "transferOut", "memo": "OUT:ABC"}


# ---------- the contract exits ----------

def test_contract_returns_the_answer_or_an_empty_dict(answers: fakes.Answers, trongrid: TronGrid) -> None:
    answers.post(f"{TRONGRID}/wallet/getcontract", {"value": "TC", "visible": True},
                 {"origin_address": "TCreator", "name": "Pool", "code_hash": "ab", "trx_hash": "cd"})
    answers.post(f"{TRONGRID}/wallet/getcontract", {"value": "TW", "visible": True}, {})
    assert trongrid.contract("TC") == {"origin_address": "TCreator", "name": "Pool", "code_hash": "ab",
                                       "trx_hash": "cd"}
    assert trongrid.contract("TW") == {}


def test_read_of_a_contract_exit(answers: fakes.Answers, trongrid: TronGrid, tmp_path: Path) -> None:
    from collect.checks import tron_contracts
    a = tron(HEX_A)
    answers.post(f"{TRONGRID}/wallet/getcontract", {"value": a, "visible": True},
                 {"origin_address": "TCreator", "code_hash": "c0de", "trx_hash": "beef"})
    answers.get(f"{TRONGRID}/v1/accounts/{a}", {"data": [{
        "balance": 2_000_000, "account_name": "CreatedByContract".encode().hex(),
        "trc20": [{USDT: "5000000"}, {"TOther": "1"}]}]})
    window = {"min_timestamp": 1000, "max_timestamp": 8999, "limit": 200}
    answers.get(f"{TRONGRID}/v1/accounts/{a}/transactions/trc20", {"data": [
        usdt_item("u1", 2000, a, tron(HEX_B), 1_500_000), usdt_item("u2", 2001, tron(HEX_B), a, 9)]},
        params={**window, "only_from": "true", "contract_address": USDT})
    answers.get(f"{TRONGRID}/v1/accounts/{a}/internal-transactions", {"data": [
        internal_item("i1", 3000, HEX_A, HEX_C, 4_000_000), internal_item("i2", 3001, HEX_B, HEX_C, 1)]},
        params=window)

    record = tron_contracts.read_contract(trongrid, JsonFiles(tmp_path), a, 1000, 9000)

    assert record == {"name": "", "creator": "TCreator", "code_hash": "c0de", "creation_tx": "beef",
                      "created_by_contract": True, "trx_now": 2.0, "usdt_now": 5.0,
                      "out": [{"to": tron(HEX_B), "symbol": "USDT", "amount": 1.5, "ms": 2000},
                              {"to": tron(HEX_C), "symbol": "TRX", "amount": 4.0, "ms": 3000}], "complete": True}
    assert json.loads((tmp_path / f"{a}.json").read_text()) == record


def test_collector_reads_its_account_and_usdt_both_ways(answers: fakes.Answers, trongrid: TronGrid,
                                                        tmp_path: Path) -> None:
    from collect.checks import tron_contracts
    a = tron(HEX_A)
    answers.get(f"{TRONGRID}/v1/accounts/{a}", {"data": [{"type": "Contract", "balance": 1_000_000,
                                                          "trc20": [{USDT: "2000000"}, {USDT: "500000"}]}]})
    base = {"min_timestamp": 1000, "max_timestamp": 8999, "limit": 200, "contract_address": USDT}
    answers.get(f"{TRONGRID}/v1/accounts/{a}/transactions/trc20", {"data": [usdt_item("i", 2000, "TFrom", a, 3_000_000)]},
                params={**base, "only_to": "true"})
    answers.get(f"{TRONGRID}/v1/accounts/{a}/transactions/trc20", {"data": [usdt_item("o", 2500, a, "TTo", 1_000_000),
                                                                           usdt_item("x", 2501, a, "TTo", 1, "Approval")]},
                params={**base, "only_from": "true"})
    record = tron_contracts.read_collector(trongrid, JsonFiles(tmp_path), a, 1000, 9000)
    assert record == {"type": "Contract", "trx_now": 1.0, "usdt_now": 2.5,
                      "in": [{"other": "TFrom", "usdt": 3.0, "ms": 2000}], "out": [{"other": "TTo", "usdt": 1.0,
                                                                                    "ms": 2500}],
                      "complete": True}
    assert json.loads((tmp_path / f"collector_{a}.json").read_text()) == record


# ---------- Tron holdings ----------

def test_tron_holdings_of_one_account(answers: fakes.Answers, trongrid: TronGrid) -> None:
    answers.get(f"{TRONGRID}/v1/accounts/TKnown", {"data": [{
        "balance": 1_250_000, "frozenV2": [{"amount": 3_000_000}, {"type": "ENERGY"}],
        "unfrozenV2": [{"unfreeze_amount": 500_000}], "trc20": [{USDT: "42000000"}],
        "latest_opration_time": 1_793_318_400_000, "latest_consume_time": 1_793_318_403_000,
        "account_resource": {"latest_consume_time_for_energy": 1_793_318_401_000}}]})
    answers.get(f"{TRONGRID}/v1/accounts/TUnknown", {"data": []})
    assert tron_holdings.tron_holdings(trongrid, "TKnown") == (1.25, 3.5, 42.0, "2026-10-30T00:00:03.000000Z",
                                                                      True)
    assert tron_holdings.tron_holdings(trongrid, "TUnknown") == (0.0, 0.0, 0.0, "", False)


def test_usdt_blacklisted_reads_the_constant_result(answers: fakes.Answers, trongrid: TronGrid) -> None:
    a = tron(HEX_A)
    body = {"owner_address": a, "contract_address": USDT, "function_selector": "isBlackListed(address)",
            "parameter": HEX_A[2:].rjust(64, "0"), "visible": True}
    answers.post(f"{TRONGRID}/wallet/triggerconstantcontract", body, {"constant_result": ["0" * 63 + "1"]})
    assert tron_holdings.usdt_blacklisted(trongrid, a) is True
    answers.post(f"{TRONGRID}/wallet/triggerconstantcontract", body, {"constant_result": ["0" * 64]})
    assert tron_holdings.usdt_blacklisted(trongrid, a) is False
    answers.post(f"{TRONGRID}/wallet/triggerconstantcontract", body, {})
    assert tron_holdings.usdt_blacklisted(trongrid, a) is None
