"""The cached Blockscout reads of find_recoveries.py, from hand-made answers: one transaction's sender and called
contract, a token's data, a traced wallet's own transactions and the pages of 0xd45e...'s token transfers, each within
the call budget of the run."""
from __future__ import annotations

import gzip
import json
from pathlib import Path

import pytest

from collect.api.blockscout import Blockscout
from collect.checks.recoveries import Finder
from collect.folders import Folders

import fakes

V2 = "https://eth.blockscout.com/api/v2"
START, END = "2026-10-29T20:00:00.000000Z", "2026-11-12T20:00:00.000000Z"
TRACED = "0xa000000000000000000000000000000000000003"


def read_gz(path: Path) -> object:
    return json.loads(gzip.decompress(path.read_bytes()))


@pytest.fixture
def snapshot(small_data: Path) -> Path:
    """A snapshot with one seed and one traced wallet, and the seed files find_recoveries.py reads in the code folder
    (the folder that holds data/)."""
    snap = small_data / "binance" / "until_2026-11-12T20_test"
    snap.mkdir()
    (snap / "run_info.json").write_text(json.dumps({"start": START, "end": END, "settings": {"MAX_PAGES": 40}}))
    (snap / "transfers.csv").write_text("tx_hash,idx,kind,timestamp,block,src,dst,token,symbol,amount,usd,hop,via\n")
    (snap / "addresses.csv").write_text(
        "address,role,exit_type,label,hop,is_contract,name,tags\n"
        "0xa000000000000000000000000000000000000001,seed,,,0,False,,\n"
        f"{TRACED},traced,,,1,False,,\n")
    seeds = small_data.parent / "seeds"
    seeds.mkdir()
    (seeds / "binance_fbi_2026-10-31.csv").write_text("address,chain\n0xa000000000000000000000000000000000000001,ethereum\n")
    (seeds / "binance_public_reports.csv").write_text("address,chain,role\n0xb000000000000000000000000000000000000001,ethereum,victim\n")
    return snap


def finder(snap: Path, blockscout: Blockscout, max_calls: int = 10, pages: int = 2, refresh: bool = False) -> Finder:
    from collect.checks.recoveries import Finder, RecoveryCaches
    folders = Folders(code=snap.parents[2], data=snap.parents[1])        # <code>/data/binance/<snapshot>
    return Finder(folders, "binance", snap, max_calls, pages, refresh, blockscout, RecoveryCaches.in_snapshot(snap))


def test_a_transaction_keeps_its_sender_called_contract_and_status(answers: fakes.Answers, blockscout: Blockscout,
                                                                   snapshot: Path) -> None:
    answers.get(f"{V2}/transactions/0xt1", {
        "from": {"hash": "0xSeNdEr", "name": None, "public_tags": [{"display_name": "Relayer"}]},
        "to": {"hash": "0xSaFe", "is_contract": True, "name": "GnosisSafeProxy", "proxy_type": "master_copy"},
        "method": "execTransaction", "status": "ok", "timestamp": "2026-10-30T01:00:00.000000Z"})
    answers.get(f"{V2}/transactions/0xt2", {"from": None, "to": None})
    found = finder(snapshot, blockscout, max_calls=2)

    slim = found.transaction("0xt1")

    assert slim == {"from": "0xsender", "from_name": "", "from_tags": "Relayer", "to": "0xsafe",
                    "to_name": "GnosisSafeProxy", "to_is_contract": True, "to_tags": "", "to_proxy_type": "master_copy",
                    "method": "execTransaction", "status": "ok", "timestamp": "2026-10-30T01:00:00.000000Z"}
    assert read_gz(snapshot / "cache" / "recovery" / "tx" / "0xt1.json.gz") == slim
    assert found.transaction("0xt2")["from"] == ""
    assert found.transaction("0xt3") is None
    assert found.transaction("0xt1") == slim and dict(found.calls_by) == {"single transactions": 2}


def test_token_info_is_stored_as_plain_json(answers: fakes.Answers, blockscout: Blockscout, snapshot: Path) -> None:
    answers.get(f"{V2}/tokens/0xtok", {"name": "Fake USD", "symbol": "USDT", "type": "ERC-20", "holders_count": "7",
                                       "exchange_rate": None, "reputation": "scam"})
    info = finder(snapshot, blockscout).token_info("0xtok")
    assert {key: value for key, value in info.items() if key != "read_at"} == {
        "name": "Fake USD", "symbol": "USDT", "type": "ERC-20", "holders": "7", "exchange_rate": None,
        "reputation": "scam"}
    assert json.loads((snapshot / "cache" / "recovery" / "token_0xtok.json").read_text()) == info


def test_traced_sent_uses_the_key_of_step_2(answers: fakes.Answers, blockscout: Blockscout, snapshot: Path) -> None:
    answers.get(f"{V2}/addresses/{TRACED}/transactions", {"items": [
        {"hash": "0xAA", "timestamp": "2026-10-30T01:00:00.000000Z", "to": {"hash": "0xT"}, "method": "transfer"},
        {"hash": "0xbb", "timestamp": "2026-11-20T01:00:00.000000Z", "to": {"hash": "0xT"}, "method": "transfer"}]},
        params={"filter": "from"})
    stored = finder(snapshot, blockscout).traced_sent(TRACED)
    assert stored == {"key": [40, START, END], "complete": True, "txs": {"0xaa": ["0xt", "transfer"]}}
    assert read_gz(snapshot / "cache" / "recovery" / f"{TRACED}_sent.json.gz") == stored
    assert finder(snapshot, blockscout, max_calls=0).traced_sent("0xnew") is None


def test_collector_items_reads_pages_back_to_the_window_start(answers: fakes.Answers, blockscout: Blockscout,
                                                              snapshot: Path) -> None:
    from collect.binance import COLLECTOR
    url, next_page = f"{V2}/addresses/{COLLECTOR}/token-transfers", {"block_number": 7, "index": 1}
    answers.get(url, {"items": [{"timestamp": "2026-11-20T00:00:00.000000Z"}], "next_page_params": next_page},
                params={"type": "ERC-20"})
    answers.get(url, {"items": [{"timestamp": "2026-10-01T00:00:00.000000Z"}], "next_page_params": {"x": 1}},
                params={"type": "ERC-20", **next_page})

    stored = finder(snapshot, blockscout).collector_items()

    assert stored["items"] == [{"timestamp": "2026-11-20T00:00:00.000000Z"},
                               {"timestamp": "2026-10-01T00:00:00.000000Z"}]
    assert stored["complete"] is True and list(stored) == ["items", "complete", "fetched_at"]
    path = snapshot / "cache" / "recovery" / f"{COLLECTOR}_token_transfers.json.gz"
    assert read_gz(path) == stored
    assert finder(snapshot, blockscout).collector_items() == stored and answers.count(V2) == 2
    first_page_only = finder(snapshot, blockscout, pages=1, refresh=True).collector_items()
    assert len(first_page_only["items"]) == 1 and first_page_only["complete"] is False
