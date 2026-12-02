"""Whole runs of the steps that need an API on every run (step 1's freeze lookup, the holdings logs, the swaps from
Bitcoin into Ethereum), on hand-made answers: the files they write and the lines final_run.py reads from them
('wrote <file>: N freezes', 'API calls: N', 'appended N rows to <file>'). Each run gets its command line, the
clients of the test and the hand-made folders, as main() passes its own."""
from __future__ import annotations

import argparse
import csv
import gzip
import json
import re
from datetime import datetime
from pathlib import Path
from types import ModuleType

import pytest

from collect import config
from collect import domain
from collect.api.bitcoin import BitcoinApis
from collect.api.blockscout import Blockscout
from collect.api.trongrid import TronGrid
from collect.folders import Folders

import fakes

V2 = "https://eth.blockscout.com/api/v2"
ETHERSCAN_STYLE = "https://eth.blockscout.com/api"
SEED_ETH = ("0xa000000000000000000000000000000000000001", "0xa000000000000000000000000000000000000002")
SEED_BTC = "bc1qseedbitcoin0000000000000000000000000000"
SEED_TRON = "TSeedTron1111111111111111111111111"


def command_line(module: ModuleType, *args: str) -> argparse.Namespace:
    return module.build_parser().parse_args(list(args))


def rows_of(path: Path) -> list[dict[str, str]]:
    with open(path, newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def test_freezes_only_writes_the_freeze_list_and_the_lines_final_run_reads(answers: fakes.Answers,
                                                                           blockscout: Blockscout,
                                                                           small_folders: Folders,
                                                                           capsys: pytest.CaptureFixture[str]) -> None:
    import step1_seeds_and_labels as step1
    from collect.seeds import merge
    first = config.CASES["binance"]["start_block"]
    last = first + int(14 * 7300)
    for issuer, (contract, topic) in config.FREEZE_EVENTS.items():
        unix = int(datetime.fromisoformat("2026-11-01T12:00:00+00:00").timestamp()) + (issuer == "USDC")
        logs = [{"timeStamp": hex(unix), "blockNumber": hex(first + 100), "transactionHash": f"0x{issuer.lower()}",
                 "topics": [topic, "0x" + "0" * 24 + "ab" * 20], "data": "0x"}]
        answers.get(ETHERSCAN_STYLE, {"result": logs}, params={"module": "logs", "action": "getLogs", "address": contract,
                                                               "topic0": topic, "fromBlock": first, "toBlock": last})

    args = command_line(step1, "binance", "--freezes-only", "--days", "14", "--freezes-out", "freezes_test.csv")
    merge.run(args, blockscout, small_folders)

    out = capsys.readouterr().out
    written = small_folders.case("binance") / "freezes_test.csv"
    assert f"wrote {written}: 2 freezes" in out
    assert re.search(r"API calls: 2 \(retries 0\)", out)
    assert written.read_bytes() == (
        b"address,issuer,timestamp,tx_hash,block\r\n"
        b"0x" + b"ab" * 20 + b",USDT,2026-11-01T12:00:00.000000Z,0xusdt," + str(first + 100).encode() + b"\r\n"
        b"0x" + b"ab" * 20 + b",USDC,2026-11-01T12:00:01.000000Z,0xusdc," + str(first + 100).encode() + b"\r\n")


def test_watch_holdings_appends_one_row_per_seed(answers: fakes.Answers, blockscout: Blockscout, bitcoin: BitcoinApis,
                                                 small_folders: Folders, capsys: pytest.CaptureFixture[str]) -> None:
    import watch_holdings
    from collect.holdings import ethereum_bitcoin
    for i, address in enumerate(SEED_ETH):
        answers.get(f"{V2}/addresses/{address}", {"coin_balance": str((i + 1) * 10**18)})
        answers.get(f"{V2}/addresses/{address}/token-balances", [])
    answers.get(f"{config.BITCOIN_API}/address/{SEED_BTC}",
                {"chain_stats": {"funded_txo_sum": 3 * 10**8, "spent_txo_sum": 3 * 10**8 - 123_456_789, "tx_count": 4}})

    ethereum_bitcoin.run(command_line(watch_holdings, "binance"), blockscout, bitcoin, small_folders)

    log = small_folders.case("binance") / "holdings_log.csv"
    assert f"appended 3 rows to {log}" in capsys.readouterr().out
    rows = rows_of(log)
    assert [(row["chain"], row["address"], row["role"], row["native"], row["native_unit"], row["usd"],
             row["n_tx"]) for row in rows] == [
        ("ethereum", SEED_ETH[0], "seed", "1.0", "ETH", "2390", ""),
        ("ethereum", SEED_ETH[1], "seed", "2.0", "ETH", "4780", ""),
        ("bitcoin", SEED_BTC, "seed", "1.23456789", "BTC", "98148", "4")]
    assert len({row["checked_at"] for row in rows}) == 1


def test_watch_holdings_tron_appends_holdings_and_freezes(answers: fakes.Answers, trongrid: TronGrid,
                                                          small_folders: Folders,
                                                          capsys: pytest.CaptureFixture[str]) -> None:
    import watch_holdings_tron
    from collect.holdings import tron
    answers.get(f"{config.TRON_API}/v1/accounts/{SEED_TRON}", {"data": [{"balance": 5_000_000,
                                                                       "trc20": [{domain.TRON_USDT: "2500000"}]}]})
    answers.post(f"{config.TRON_API}/wallet/triggerconstantcontract",
                 {"owner_address": SEED_TRON, "contract_address": domain.TRON_USDT,
                  "function_selector": "isBlackListed(address)",
                  "parameter": domain.tron_hex20(SEED_TRON).rjust(64, "0"), "visible": True},
                 {"constant_result": ["0" * 63 + "1"]})

    tron.run(command_line(watch_holdings_tron, "binance"), trongrid, small_folders)

    out = capsys.readouterr().out
    case = small_folders.case("binance")
    log, freezes = case / "holdings_log_tron.csv", case / "freezes_tron.csv"
    assert re.findall(r"appended (\d+) rows to (\S+)", out) == [("1", str(log)), ("1", str(freezes))]
    assert [{column: row[column] for column in ("address", "group", "trx", "trx_staked", "usdt", "usd",
                                                "last_activity")}
            for row in rows_of(log)] == [{"address": SEED_TRON, "group": "seed", "trx": "5.0", "trx_staked": "0.0",
                                          "usdt": "2.5", "usd": "4", "last_activity": ""}]
    assert [(row["address"], row["usdt"], row["blacklisted"]) for row in rows_of(freezes)] == [(SEED_TRON, "2.5",
                                                                                                "True")]


def test_link_from_bitcoin_finds_the_eth_payout_of_each_swap(answers: fakes.Answers, blockscout: Blockscout,
                                                             small_data: Path,
                                                             capsys: pytest.CaptureFixture[str]) -> None:
    """The payout is a router's transfer into the address the memo names, whose router call carries OUT:<txid>."""
    from collect.thorchain import into_ethereum
    router, paid = config.THORCHAIN_ROUTERS[0], "0xd000000000000000000000000000000000000001"
    btc_snap, eth_snap = small_data / "binance" / "bitcoin_until_x", small_data / "binance" / "until_2026-11-28T20_fbi_theft"
    btc_snap.mkdir()
    eth_snap.mkdir()
    (eth_snap / "addresses.csv").write_text(f"address,role\n{paid},traced\n")
    txid = "cd" * 32
    (btc_snap / "bridge_memos.csv").write_text(
        "txid,timestamp,stolen_btc,memo\n"
        f"{txid},2026-11-01T10:00:00.000000Z,1.5,=:e:{paid.upper().replace('0X', '0x')}/0xrefund:0\n"
        f"{'ef' * 32},2026-11-02T10:00:00.000000Z,0.5,=:b:bc1qelse\n")
    payout = {"hash": "0xpay", "index": 1, "success": True, "value": str(3 * 10**18), "block_number": 1,
              "timestamp": "2026-11-01T10:30:00.000000Z", "from": {"hash": router}, "to": {"hash": paid}}
    other = {**payout, "hash": "0xnot", "from": {"hash": "0xsomeone"}, "transaction_hash": "0xnot"}
    answers.get(f"{V2}/addresses/{paid}/transactions", {"items": []}, params={"filter": "to"})
    answers.get(f"{V2}/addresses/{paid}/internal-transactions",
                {"items": [{**payout, "transaction_hash": "0xpay"}, other]}, params={"filter": "to"})
    answers.get(f"{V2}/addresses/{paid}/token-transfers", {"items": []}, params={"filter": "to", "type": "ERC-20"})
    answers.get(f"{V2}/transactions/0xpay", {"from": {"hash": "0xvault"}, "method": "transferOut",
                                             "decoded_input": {"parameters": [{"name": "memo", "value": f"OUT:{txid.upper()}"}]}})

    into_ethereum.link_from_bitcoin("binance", small_data / "binance", "bitcoin_until_x", blockscout,
                                    into_ethereum.ToEthereumCaches.in_snapshot(btc_snap))

    cached = json.loads(gzip.decompress((btc_snap / "cache" / "thorchain_to_eth" / f"{paid}_to.json.gz").read_bytes()))
    assert cached["complete"] is True and [row["tx_hash"] for row in cached["rows"]] == ["0xpay"]
    call = json.loads(gzip.decompress((btc_snap / "cache" / "thorchain_to_eth" / "tx" / "0xpay.json.gz").read_bytes()))
    assert call == {"from": "0xvault", "method": "transferOut", "memo": f"OUT:{txid.upper()}"}
    assert (btc_snap / "thorchain_to_eth.csv").read_text() == (
        "btc_txid,btc_time,stolen_btc,memo,eth_address,role_in_eth_snapshot,eth_tx,eth_amount,usd,eth_time,"
        "delay_minutes,status\n"
        f"{txid},2026-11-01T10:00:00.000000Z,1.5,=:e:{paid.upper().replace('0X', '0x')}/0xrefund:0,{paid},traced,0xpay,"
        "3.0,7170.0,2026-11-01T10:30:00.000000Z,30.0,linked\n"
        f"{'ef' * 32},2026-11-02T10:00:00.000000Z,0.5,=:b:bc1qelse,bc1qelse,,,,,,,not_an_eth_swap\n")
    assert "swaps from Bitcoin; linked 1, not_an_eth_swap 1" in capsys.readouterr().out
