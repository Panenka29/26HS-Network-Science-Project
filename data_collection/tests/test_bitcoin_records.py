"""What the code that reads the Bitcoin APIs (Esplora format) makes of hand-made answers: the fallback between the two
APIs, the pages of an address history, OP_RETURN memos, and the cache entries of the Bitcoin tracer and the THORChain
linkers. A replay reads only caches, so this code runs only here."""
from __future__ import annotations

import gzip
import json
from pathlib import Path

import pytest

from collect import config, rules
from collect.api.bitcoin import ATTEMPTS, LATER_PAGE_ATTEMPTS, BitcoinApis
from collect.api.blockscout import Blockscout
from collect.csv_files import read_csv
from collect.records import bitcoin as records
from collect.snapshots import Seeds, read_seeds, window
from collect.trace.bitcoin import BitcoinTracer

import fakes

MEMPOOL, BLOCKSTREAM = config.BITCOIN_API, config.BITCOIN_API_FALLBACK
SINCE = 1_793_304_000          # 2026-10-29T20:00:00Z


def output(address: str | None, sats: int, kind: str = "v0_p2wpkh", asm: str = "") -> dict:
    out = {"scriptpubkey_type": kind, "value": sats, "scriptpubkey_asm": asm}
    if address:
        out["scriptpubkey_address"] = address
    return out


def memo_output(text: str) -> dict:
    data = text.encode().hex()
    return output(None, 0, "op_return", f"OP_RETURN OP_PUSHBYTES_{len(text)} {data}")


def transaction(txid: str, inputs: list[tuple[str, int, str, int]], outputs: list[dict], block_time: int | None,
                height: int = 920_000) -> dict:
    """inputs: (spent txid, its output index, address, satoshi)."""
    status = {"confirmed": block_time is not None}
    if block_time is not None:
        status.update(block_height=height, block_time=block_time)
    return {"txid": txid, "vin": [{"txid": spent_txid, "vout": i, "prevout": {"scriptpubkey_address": address,
                                                                              "value": value}}
                                  for spent_txid, i, address, value in inputs], "vout": outputs, "status": status}


def read_gz(path: Path) -> object:
    return json.loads(gzip.decompress(path.read_bytes()))


# ---------- the two APIs ----------

def test_get_asks_the_fallback_in_the_same_round_when_the_first_refuses(answers: fakes.Answers,
                                                                        bitcoin: BitcoinApis) -> None:
    answers.get(f"{MEMPOOL}/tx/aa", status=429)
    answers.get(f"{BLOCKSTREAM}/tx/aa", {"txid": "aa"})
    answers.get(f"{MEMPOOL}/tx/bb", status=400)
    assert bitcoin.get("tx/aa") == {"txid": "aa"}
    assert bitcoin.get("tx/bb") is None
    assert (bitcoin.calls, bitcoin.retries, bitcoin.answers_by_api) == (3, 1, {BLOCKSTREAM: 1, MEMPOOL: 1})


def test_address_history_follows_the_last_txid_of_full_pages(answers: fakes.Answers, bitcoin: BitcoinApis) -> None:
    first = [{"txid": f"t{i:02d}", "status": {"block_time": SINCE + 10_000 - i}} for i in range(25)]
    second = [{"txid": f"u{i}", "status": {"block_time": SINCE + 100 - i}} for i in range(3)]
    answers.get(f"{MEMPOOL}/address/bc1qa/txs/chain", first)
    answers.get(f"{MEMPOOL}/address/bc1qa/txs/chain/t24", second)
    transactions, complete = bitcoin.address_history("bc1qa", SINCE, 40)
    assert ([transaction["txid"] for transaction in transactions]
            == [transaction["txid"] for transaction in first + second] and complete is True)
    transactions, complete = bitcoin.address_history("bc1qa", SINCE, 1)
    assert len(transactions) == 25 and complete is False


def test_address_history_stops_at_a_full_page_older_than_since(answers: fakes.Answers, bitcoin: BitcoinApis) -> None:
    older_page = [{"txid": f"t{i:02d}", "status": {"block_time": SINCE + 12 - i}} for i in range(25)]
    answers.get(f"{MEMPOOL}/address/bc1qb/txs/chain", older_page)
    assert bitcoin.address_history("bc1qb", SINCE, 40) == (older_page, True)


def history_tx(txid: str, block_time: int) -> dict:
    return {"txid": txid, "status": {"block_time": block_time}}


def test_address_history_takes_every_page_from_one_api(answers: fakes.Answers, bitcoin: BitcoinApis,
                                                       waits: list[float]) -> None:
    """The two APIs list the transactions x, y, z of one block in another order here. When the first API refuses the
    second page in all its LATER_PAGE_ATTEMPTS rounds (with the waits of RETRIES), the scan starts again on the
    fallback and takes both pages from it: each transaction comes once (a second page from the fallback after the first
    API's page would repeat x and leave out z)."""
    newer = [history_tx(f"t{i:02d}", SINCE + 10_000 - i) for i in range(23)]
    block, older = SINCE + 5_000, [history_tx("u0", SINCE + 100), history_tx("u1", SINCE + 99)]
    answers.get(f"{MEMPOOL}/address/bc1qc/txs/chain", newer + [history_tx("x", block), history_tx("y", block)])
    answers.get(f"{MEMPOOL}/address/bc1qc/txs/chain/y", status=429)
    answers.get(f"{BLOCKSTREAM}/address/bc1qc/txs/chain", newer + [history_tx("z", block), history_tx("y", block)])
    answers.get(f"{BLOCKSTREAM}/address/bc1qc/txs/chain/y", [history_tx("x", block)] + older)

    transactions, complete = bitcoin.address_history("bc1qc", SINCE, 40)

    assert [transaction["txid"] for transaction in transactions] == [f"t{i:02d}" for i in range(23)] + [
        "z", "y", "x", "u0", "u1"] and complete is True
    assert bitcoin.answers_by_api == {MEMPOOL: 1, BLOCKSTREAM: 2}
    assert (bitcoin.calls, bitcoin.retries) == (3 + LATER_PAGE_ATTEMPTS, LATER_PAGE_ATTEMPTS)
    assert waits == [15 * 2 ** attempt for attempt in range(LATER_PAGE_ATTEMPTS)]


def test_address_history_asks_a_refused_later_page_again_on_the_same_api(answers: fakes.Answers,
                                                                         bitcoin: BitcoinApis,
                                                                         waits: list[float]) -> None:
    """A later page that the first API refuses once is asked there again after a wait (its retry-after): the scan
    stays on that API and the fallback is not asked."""
    first = [history_tx(f"t{i:02d}", SINCE + 10_000 - i) for i in range(25)]
    answers.get(f"{MEMPOOL}/address/bc1qi/txs/chain", first)
    answers.in_turn("GET", f"{MEMPOOL}/address/bc1qi/txs/chain/t24",
                    [(503, None, {"retry-after": "20"}), (200, [history_tx("u0", SINCE + 100)], {})])

    transactions, complete = bitcoin.address_history("bc1qi", SINCE, 40)

    assert len(transactions) == 26 and complete is True and waits == [20]
    assert bitcoin.answers_by_api == {MEMPOOL: 2} and (bitcoin.calls, bitcoin.retries) == (3, 1)


def test_address_history_lists_a_transaction_once_when_pages_overlap(answers: fakes.Answers,
                                                                     bitcoin: BitcoinApis) -> None:
    """Page 2 repeats the last transaction of page 1 and one of its own, and is still full: each transaction counts
    once, the page counts as full, and page 3 starts after its own last transaction."""
    first = [history_tx(f"t{i:02d}", SINCE + 10_000 - i) for i in range(25)]
    own = [history_tx(f"u{i:02d}", SINCE + 5_000 - i) for i in range(23)]
    second = [first[24]] + own + [own[-1]]
    answers.get(f"{MEMPOOL}/address/bc1qd/txs/chain", first)
    answers.get(f"{MEMPOOL}/address/bc1qd/txs/chain/t24", second)
    answers.get(f"{MEMPOOL}/address/bc1qd/txs/chain/u22", [history_tx("v0", SINCE + 100)])

    transactions, complete = bitcoin.address_history("bc1qd", SINCE, 40)

    assert [transaction["txid"] for transaction in transactions] == [
        transaction["txid"] for transaction in first + own] + ["v0"] and complete is True


@pytest.mark.parametrize("status", [400, 404])
def test_address_history_starts_again_on_the_fallback_when_a_later_page_is_missing(answers: fakes.Answers,
                                                                                   bitcoin: BitcoinApis,
                                                                                   status: int) -> None:
    """The first API misses page 2; the scan starts again on the fallback, whose first page (x and y of one block in
    the other order) replaces the first API's."""
    newer = [history_tx(f"t{i:02d}", SINCE + 10_000 - i) for i in range(23)]
    block = SINCE + 5_000
    answers.get(f"{MEMPOOL}/address/bc1qe/txs/chain", newer + [history_tx("x", block), history_tx("y", block)])
    answers.get(f"{MEMPOOL}/address/bc1qe/txs/chain/y", status=status)
    answers.get(f"{BLOCKSTREAM}/address/bc1qe/txs/chain", newer + [history_tx("y", block), history_tx("x", block)])
    answers.get(f"{BLOCKSTREAM}/address/bc1qe/txs/chain/x", [history_tx("u0", SINCE + 100)])

    transactions, complete = bitcoin.address_history("bc1qe", SINCE, 40)

    assert [transaction["txid"] for transaction in transactions] == [f"t{i:02d}" for i in range(23)] + [
        "y", "x", "u0"] and complete is True
    assert bitcoin.answers_by_api == {MEMPOOL: 2, BLOCKSTREAM: 2} and bitcoin.retries == 0


@pytest.mark.parametrize("status", [400, 404])
def test_address_history_raises_at_once_when_every_api_misses_a_later_page(answers: fakes.Answers,
                                                                           bitcoin: BitcoinApis,
                                                                           waits: list[float], status: int) -> None:
    """Every API answers, but each misses page 2: RuntimeError names the missing page, without a wait; with one API
    too."""
    first = [history_tx(f"t{i:02d}", SINCE + 10_000 - i) for i in range(25)]
    for api in (MEMPOOL, BLOCKSTREAM):
        answers.get(f"{api}/address/bc1qj/txs/chain", first)
        answers.get(f"{api}/address/bc1qj/txs/chain/t24", status=status)
    with pytest.raises(RuntimeError, match="no page"):
        bitcoin.address_history("bc1qj", SINCE, 40)
    assert (bitcoin.calls, bitcoin.retries, waits) == (4, 0, [])

    single = BitcoinApis(bitcoin.transport, first=MEMPOOL, fallback="")
    with pytest.raises(RuntimeError, match="no page"):
        single.address_history("bc1qj", SINCE, 40)
    assert (single.calls, waits) == (6, [])


def test_address_history_waits_after_a_round_without_an_answer(answers: fakes.Answers, bitcoin: BitcoinApis,
                                                               waits: list[float]) -> None:
    """A round asks the first page of both APIs once; after a round without an answer it waits (the longest
    retry-after, else 15 s doubling up to 600 s) and starts again, and it raises RuntimeError after ATTEMPTS rounds.
    With one API, a refused page is asked again (RETRIES). The transport's waits of 0 s after a single round are left
    out of the comparisons."""
    answers.get(f"{MEMPOOL}/address/bc1qf/txs/chain", status=429)
    answers.in_turn("GET", f"{BLOCKSTREAM}/address/bc1qf/txs/chain",
                    [(429, None, {"retry-after": "45"}), (200, [history_tx("u0", SINCE + 100)], {})])
    assert bitcoin.address_history("bc1qf", SINCE, 40) == ([history_tx("u0", SINCE + 100)], True)
    assert (bitcoin.calls, bitcoin.retries) == (4, 3) and [wait for wait in waits if wait] == [45]

    waits.clear()
    answers.get(f"{MEMPOOL}/address/bc1qg/txs/chain", status=429)
    answers.get(f"{BLOCKSTREAM}/address/bc1qg/txs/chain", status=503)
    with pytest.raises(RuntimeError, match="no answer"):
        bitcoin.address_history("bc1qg", SINCE, 40)
    assert bitcoin.calls == 4 + 2 * ATTEMPTS
    assert [wait for wait in waits if wait] == [min(15 * 2 ** attempt, 600) for attempt in range(ATTEMPTS)]

    waits.clear()
    single = BitcoinApis(bitcoin.transport, first=MEMPOOL, fallback="")
    first = [history_tx(f"t{i:02d}", SINCE + 10_000 - i) for i in range(25)]
    answers.get(f"{MEMPOOL}/address/bc1qh/txs/chain", first)
    answers.in_turn("GET", f"{MEMPOOL}/address/bc1qh/txs/chain/t24",
                    [(429, None, {}), (200, [history_tx("u0", SINCE + 100)], {})])
    calls = single.calls
    transactions, complete = single.address_history("bc1qh", SINCE, 40)
    assert len(transactions) == 26 and complete is True and single.calls - calls == 3 and waits == [15]


# ---------- memos and transaction shapes ----------

def test_memo_of_reads_the_first_printable_op_return() -> None:
    binary = output(None, 0, "op_return", "OP_RETURN OP_PUSHBYTES_2 ff00")
    transaction = {"vout": [output("bc1qa", 5), binary, memo_output("=:ETH.ETH:0xabc:0/1/0"), memo_output("OUT:00")]}
    assert records.memo_of(transaction) == "=:ETH.ETH:0xabc:0/1/0"
    assert records.memo_of({"vout": [binary, memo_output("line\nbreak")]}) == ""


def test_coinjoin_and_change_rules() -> None:
    inputs = [("p", i, f"bc1qin{i}", 1_000_000) for i in range(5)]
    mixed = transaction("cj", inputs, [output(f"bc1qo{i}", 500_000) for i in range(5)] + [memo_output("x")], 1)
    assert rules.is_coinjoin(mixed) is True
    assert rules.is_coinjoin(transaction("no", inputs[:4], mixed["vout"], 1)) is False
    payment = transaction("pay", [("p", 0, "bc1qin", 3_100_000)], [output("bc1qdest", 2_000_000), output("bc1qrest",
                                                                                                         1_090_000)], 1)
    assert [rules.change_flag(payment, i, {"bc1qin"}) for i in range(2)] == ["", "round_other"]
    back = transaction("back", [("p", 0, "bc1qin", 3_000_000)], [output("bc1qdest", 1), output("bc1qin", 2)], 1)
    assert rules.change_flag(back, 1, {"bc1qin"}) == "same_address"


def test_bitcoin_exit_types_and_when_the_count_of_transactions_is_read() -> None:
    """The roles of the seed files decide first, then a THORChain deposit memo (bridge, but not for the change back to
    an input address), then more than BUSY_TRANSACTIONS transactions (busy). The count is asked only for the last."""
    asked = []

    def count(address: str) -> int:
        asked.append(address)
        return {"bc1qbusy": config.BUSY_TRANSACTIONS + 1, "bc1qplain": config.BUSY_TRANSACTIONS}[address]

    roles = {"bc1qseed": "seed", "bc1qvictim": "victim", "bc1qexcluded": "excluded",
             "bc1qcontract": "attacker_contract"}
    payment = transaction("pay", [("p", 0, "bc1qin", 3_000_000)], [output("bc1qbusy", 1), output("bc1qplain", 2)], 1)
    deposit = transaction("dep", [("p", 0, "bc1qin", 3_000_000)],
                          [output("bc1qvault", 1), output("bc1qin", 2), memo_output("=:ETH.ETH:0xabc")], 1)
    exit_types = {address: rules.bitcoin_exit_type(address, payment, roles, count) for address in roles}
    assert exit_types == {"bc1qseed": "", "bc1qvictim": "victim", "bc1qexcluded": "excluded",
                          "bc1qcontract": "attacker_contract"} and asked == []
    assert rules.bitcoin_exit_type("bc1qvault", deposit, roles, count) == "bridge" and asked == []
    assert rules.bitcoin_exit_type("bc1qseed", deposit, roles, count) == ""
    assert [rules.bitcoin_exit_type(address, payment, roles, count) for address in ("bc1qbusy", "bc1qplain")] \
        == ["busy", ""] and asked == ["bc1qbusy", "bc1qplain"]
    assert rules.bitcoin_exit_type("bc1qin", deposit, {}, lambda address: 0) == ""


# ---------- the Bitcoin tracer's cached downloads ----------

@pytest.fixture
def tracer(small_data: Path, bitcoin: BitcoinApis) -> BitcoinTracer:
    from collect.trace import bitcoin as btc
    start, end = window("binance", 14)
    snapshot = small_data / "binance" / "bitcoin_until_2026-11-12T20_test"
    seeds = read_seeds(small_data / "binance" / "seeds.csv", "bitcoin")
    return btc.BitcoinTracer(start, end, snapshot, bitcoin, btc.BitcoinCaches.in_snapshot(snapshot), seeds)


def test_fetch_tx_stores_confirmed_transactions_only(answers: fakes.Answers, tracer: BitcoinTracer) -> None:
    confirmed = transaction("c1", [("p", 0, "bc1qa", 10)], [output("bc1qb", 9)], SINCE + 60)
    pending = transaction("p1", [("p", 1, "bc1qa", 10)], [output("bc1qb", 9)], None)
    answers.get(f"{MEMPOOL}/tx/c1", confirmed)
    answers.get(f"{MEMPOOL}/tx/p1", pending)
    answers.get(f"{MEMPOOL}/tx/gone", status=404)
    assert tracer.fetch_tx("c1") == confirmed and read_gz(tracer.snapshot / "cache" / "tx" / "c1.json.gz") == confirmed
    assert tracer.fetch_tx("p1") == pending and not (tracer.snapshot / "cache" / "tx" / "p1.json.gz").exists()
    with pytest.raises(RuntimeError, match="transaction not found: gone"):
        tracer.fetch_tx("gone")
    assert tracer.fetch_tx("c1") == confirmed and answers.count(MEMPOOL) == 3
    assert set(tracer.transactions) == {"c1", "p1"}


def test_fetch_tx_takes_payouts_cached_by_the_linker(small_data: Path, bitcoin: BitcoinApis) -> None:
    from collect.trace import bitcoin as btc
    start_list = small_data / "binance" / "tron_until_x" / "tron_to_bitcoin_payouts.csv"
    extra = start_list.parent / "cache" / "thorchain" / "btc_tx"
    extra.mkdir(parents=True)
    start_list.write_text("txid,vout,source_label\nk1,0,payout\n")
    payout = transaction("k1", [("p", 0, "bc1qvault", 10)], [output("bc1qb", 9), memo_output("OUT:AB")], SINCE + 60)
    (extra / "k1.json.gz").write_bytes(gzip.compress(json.dumps(payout).encode()))
    start, end = window("binance", 14)
    snapshot = small_data / "binance" / "bitcoin_until_x"
    tracer = btc.BitcoinTracer(start, end, snapshot, bitcoin, btc.BitcoinCaches.in_snapshot(snapshot, start_list),
                               Seeds({}, {}), start_list, read_csv(start_list))
    assert tracer.fetch_tx("k1") == payout
    assert read_gz(tracer.snapshot / "cache" / "tx" / "k1.json.gz") == payout


def test_outspends_are_asked_again_until_final(answers: fakes.Answers, tracer: BitcoinTracer) -> None:
    open_spends = [{"spent": True, "txid": "s1", "vin": 0, "status": {"confirmed": True, "block_time": SINCE + 99}},
                   {"spent": False}]
    answers.get(f"{MEMPOOL}/tx/o1/outspends", open_spends)
    path = tracer.snapshot / "cache" / "outspends" / "o1.json.gz"
    path.write_bytes(gzip.compress(json.dumps({"fetched_at": "2026-11-01T00:00:00.000000Z",
                                               "spends": [{"spent": False}, {"spent": False}]}).encode()))
    assert tracer.outspends("o1") == open_spends
    stored = read_gz(path)
    assert stored["spends"] == open_spends and stored["fetched_at"] >= tracer.end

    final = [{"spent": True, "status": {"confirmed": True}}]
    for txid, answer in (("o2", {"fetched_at": "2026-11-01T00:00:00.000000Z", "spends": final}),
                         ("o3", {"fetched_at": tracer.end, "spends": [{"spent": False}]})):
        (tracer.snapshot / "cache" / "outspends" / f"{txid}.json.gz").write_bytes(
            gzip.compress(json.dumps(answer).encode()))
        assert tracer.outspends(txid) == answer["spends"]
    assert answers.count(MEMPOOL) == 1


def test_address_info_and_history_of_a_seed(answers: fakes.Answers, tracer: BitcoinTracer) -> None:
    answers.get(f"{MEMPOOL}/address/bc1qa", {"chain_stats": {"tx_count": 6001}})
    info = tracer.address_info("bc1qa")
    assert info["n_tx"] == 6001 and json.loads(
        (tracer.snapshot / "cache" / "address_info.json").read_text()) == {"bc1qa": info}

    inside = {"txid": "h1", "status": {"block_time": tracer.start_s + 5}}
    after = {"txid": "h2", "status": {"block_time": tracer.end_s}}
    answers.get(f"{MEMPOOL}/address/bc1qa/txs/chain", [after, inside])
    assert tracer.history("bc1qa") == [inside]
    stored = read_gz(tracer.snapshot / "cache" / "history" / "bc1qa.json.gz")
    assert stored["complete"] is True and stored["txs"] == [inside] and list(stored) == ["fetched_at", "complete", "txs"]
    assert tracer.incomplete_seeds == set()


# ---------- the Bitcoin walk ----------

def spent(txid: str, block_time: int) -> dict:
    return {"spent": True, "txid": txid, "vin": 0, "status": {"confirmed": True, "block_time": block_time}}


def test_next_spenders_follow_the_outputs_worth_following(answers: fakes.Answers, tracer: BitcoinTracer) -> None:
    """An output of at least min_expand stolen value to an address that is no exit is followed through the
    transaction that spends it inside the window, the most stolen value first (outputs spent by the same transaction
    add up). Not followed: small outputs, a busy address, a spender already read, a spend after the window."""
    big = int(tracer.min_expand) + 1
    t0 = transaction("t0", [("p", 0, "bc1qthief", 20 * big)],
                     [output("bc1qa", 3 * big), output("bc1qb", 2 * big), output("bc1qsmall", big // 2),
                      output("bc1qbusy", 2 * big), output("bc1qc", 2 * big), output("bc1qe", 4 * big),
                      output("bc1qf", 2 * big)], SINCE + 10)
    r1 = transaction("r1", [("t0", 4, "bc1qc", 2 * big)], [output("bc1qd", 2 * big)], SINCE + 30)
    tracer.transactions.update({"t0": t0, "r1": r1})
    tracer.start_outputs.update(("t0", i) for i in range(7))
    answers.get(f"{MEMPOOL}/tx/t0/outspends", [spent("sa", SINCE + 20), spent("late", tracer.end_s),
                                               spent("ssmall", SINCE + 20), spent("sbusy", SINCE + 20),
                                               spent("r1", SINCE + 30), spent("se", SINCE + 20), spent("sa", SINCE + 20)])
    answers.get(f"{MEMPOOL}/tx/r1/outspends", [{"spent": False}])
    for address in ("bc1qa", "bc1qb", "bc1qc", "bc1qd", "bc1qe", "bc1qf"):
        answers.get(f"{MEMPOOL}/address/{address}", {"chain_stats": {"tx_count": 3}})
    answers.get(f"{MEMPOOL}/address/bc1qbusy", {"chain_stats": {"tx_count": config.BUSY_TRANSACTIONS + 1}})

    assert tracer.next_spenders() == ["sa", "se"]


def test_within_cap_keeps_the_first_transactions_up_to_btc_max_txs(tracer: BitcoinTracer) -> None:
    tracer.followed.update(f"f{i}" for i in range(config.BTC_MAX_TXS - 2))
    assert tracer.within_cap(["a", "b", "c"]) == ["a", "b"] and tracer.cut == {"c"}
    assert tracer.within_cap(["d"]) == ["d"] and tracer.cut == {"c"}


VAULT, SMALL_VAULT, BTC = "bc1qvault", "bc1qvaultsmall", 100_000_000
PAYOUT_LABEL = "THORChain vault (OUT: payout)"


def walk(answers: fakes.Answers, small_data: Path, bitcoin: BitcoinApis, transactions: dict[str, dict],
         spends: dict[str, list[dict]], n_tx: dict[str, int], starts: list[tuple[str, int]]) \
        -> tuple[BitcoinTracer, list[dict], list[dict], list[dict]]:
    """A trace from the start outputs `starts` (txid, vout; their file gives each the label PAYOUT_LABEL) through
    hand-made transactions, their spends and the numbers of transactions of addresses. Returns the tracer and its
    transfers, outputs and addresses."""
    from collect.trace import bitcoin as btc
    for txid, transaction_ in transactions.items():
        answers.get(f"{MEMPOOL}/tx/{txid}", transaction_)
        answers.get(f"{MEMPOOL}/tx/{txid}/outspends", spends[txid])
    for address, count in n_tx.items():
        answers.get(f"{MEMPOOL}/address/{address}", {"chain_stats": {"tx_count": count}})
    start_list = small_data / "binance" / "until_x" / "thorchain_payouts.csv"
    start_list.parent.mkdir(parents=True)
    start_list.write_text("txid,vout,source_label\n" + "".join(f"{txid},{vout},{PAYOUT_LABEL}\n" for txid, vout in starts))
    start, end = window("binance", 14)
    snapshot = small_data / "binance" / "bitcoin_until_x"
    tracer = btc.BitcoinTracer(start, end, snapshot, bitcoin, btc.BitcoinCaches.in_snapshot(snapshot, start_list),
                               Seeds({}, {}), start_list, read_csv(start_list))
    tracer.run()
    transfers, outputs, nodes, _, _ = tracer.save()
    return tracer, transfers, outputs, nodes


def vault_walk(answers: fakes.Answers, small_data: Path, bitcoin: BitcoinApis, vault_transactions: int) \
        -> tuple[BitcoinTracer, list[dict], list[dict], list[dict]]:
    """A trace from three THORChain payouts (the start outputs of p1, p2, p3). VAULT paid p1, then received a traced
    deposit (s1, memo =:e:) and paid p2 out of it with change back to itself (p2:1, spent later by nx); SMALL_VAULT
    paid p3 and received only a small traced output (t3:0). Returns the tracer and its transfers, outputs and
    addresses."""
    small = BTC // 100
    transactions = {
        "p1": transaction("p1", [("v0", 0, VAULT, 3 * BTC)], [output("bc1qr1", BTC), output(VAULT, 2 * BTC - 1_000),
                                                              memo_output("OUT:" + "AB" * 32)], SINCE + 100, 920_001),
        "s1": transaction("s1", [("p1", 0, "bc1qr1", BTC)], [output(VAULT, BTC - 1_000), memo_output("=:e:0xabc")],
                          SINCE + 200, 920_002),
        "p2": transaction("p2", [("s1", 0, VAULT, BTC - 1_000)],
                          [output("bc1qr2", BTC // 2), output(VAULT, BTC // 2 - 2_000), memo_output("OUT:" + "CD" * 32)],
                          SINCE + 300, 920_003),
        "nx": transaction("nx", [("p2", 1, VAULT, BTC // 2 - 2_000)], [output("bc1qz", BTC // 2 - 3_000)], SINCE + 400,
                          920_004),
        "p3": transaction("p3", [("w0", 0, SMALL_VAULT, 2 * BTC)],
                          [output("bc1qr3", BTC), output(SMALL_VAULT, BTC - 1_000), memo_output("OUT:" + "EF" * 32)],
                          SINCE + 100, 920_001),
        "t3": transaction("t3", [("p3", 0, "bc1qr3", BTC)],
                          [output(SMALL_VAULT, small), output("bc1qr3b", BTC - small - 1_000)], SINCE + 200, 920_002),
    }
    unspent = {"spent": False}
    spends = {"p1": [spent("s1", SINCE + 200), unspent, unspent], "s1": [spent("p2", SINCE + 300), unspent],
              "p2": [unspent, spent("nx", SINCE + 400), unspent], "nx": [unspent],
              "p3": [spent("t3", SINCE + 200), unspent, unspent], "t3": [unspent, unspent]}
    n_tx = {"bc1qr1": 3, "bc1qr2": 2, "bc1qr3": 2, "bc1qr3b": 1, "bc1qz": 1, VAULT: vault_transactions}
    return walk(answers, small_data, bitcoin, transactions, spends, n_tx, [("p1", 0), ("p2", 0), ("p3", 0)])


def test_a_vault_that_paid_a_start_output_is_a_bridge_exit_whatever_it_received_later(
        answers: fakes.Answers, small_data: Path, bitcoin: BitcoinApis) -> None:
    """The senders of the start outputs (start_sources) are THORChain vaults: bridge exits, also when their own payout
    later sends change with stolen value back to them (a busy address), and also when they received only a small
    output; their number of transactions is never asked."""
    from collect.trace.bitcoin import btc_into_exits
    tracer, transfers, outputs, nodes = vault_walk(answers, small_data, bitcoin, config.BUSY_TRANSACTIONS + 1)
    rows = {node["address"]: node for node in nodes}
    assert [rows[VAULT][key] for key in ("role", "exit_type", "label")] == ["exit", "bridge", "THORChain-style memo"]
    assert [rows[SMALL_VAULT][key] for key in ("role", "exit_type", "label")] == ["exit", "bridge", PAYOUT_LABEL]
    assert btc_into_exits(transfers, nodes) == {"bridge": 1.01}
    assert not tracer.caches.address_info.contains(VAULT)


def test_the_walk_does_not_follow_the_change_of_a_vault_that_paid_a_start_output(
        answers: fakes.Answers, small_data: Path, bitcoin: BitcoinApis) -> None:
    """A vault with at most BUSY_TRANSACTIONS transactions: the change of its payout (p2:1) is an exit output, and the
    transaction that spends it (nx) is not followed."""
    tracer, transfers, outputs, nodes = vault_walk(answers, small_data, bitcoin, 10)
    state = {(row["txid"], row["vout"]): row["state"] for row in outputs}
    assert state[("p2", 1)] == "exit"
    assert "nx" not in tracer.followed and "nx" not in tracer.transactions


DEPOSIT, LATER = "bc1qdeposit", "bc1qdepositlater"


def test_an_exit_with_a_bridge_output_and_a_later_busy_one_is_a_bridge_exit(
        answers: fakes.Answers, small_data: Path, bitcoin: BitcoinApis) -> None:
    """DEPOSIT paid no start output. It received traced value first in d1, a THORChain deposit (memo =:e:), then in d2
    without a memo, and it has more than BUSY_TRANSACTIONS transactions: both outputs are exit outputs, bridge and
    busy, and the address is a bridge exit. LATER received the same two outputs the other way round (d3 without a
    memo, then d4 with one): a bridge exit too."""
    unspent = {"spent": False}
    transactions = {
        "p1": transaction("p1", [("v0", 0, VAULT, 5 * BTC)],
                          [output("bc1qr1", BTC), output("bc1qr2", BTC), output("bc1qr3", BTC), output("bc1qr4", BTC),
                           memo_output("OUT:" + "AB" * 32)], SINCE + 100, 920_001),
        "d1": transaction("d1", [("p1", 0, "bc1qr1", BTC)], [output(DEPOSIT, BTC - 1_000), memo_output("=:e:0xabc")],
                          SINCE + 200, 920_002),
        "d2": transaction("d2", [("p1", 1, "bc1qr2", BTC)], [output(DEPOSIT, BTC - 1_000)], SINCE + 300, 920_003),
        "d3": transaction("d3", [("p1", 2, "bc1qr3", BTC)], [output(LATER, BTC - 1_000)], SINCE + 250, 920_002),
        "d4": transaction("d4", [("p1", 3, "bc1qr4", BTC)], [output(LATER, BTC - 1_000), memo_output("=:e:0xdef")],
                          SINCE + 350, 920_003)}
    spends = {"p1": [spent("d1", SINCE + 200), spent("d2", SINCE + 300), spent("d3", SINCE + 250),
                     spent("d4", SINCE + 350), unspent],
              "d1": [unspent, unspent], "d2": [unspent], "d3": [unspent], "d4": [unspent, unspent]}
    n_tx = {"bc1qr1": 2, "bc1qr2": 2, "bc1qr3": 2, "bc1qr4": 2, DEPOSIT: config.BUSY_TRANSACTIONS + 1,
            LATER: config.BUSY_TRANSACTIONS + 1}
    tracer, transfers, outputs, nodes = walk(answers, small_data, bitcoin, transactions, spends, n_tx,
                                             [("p1", 0), ("p1", 1), ("p1", 2), ("p1", 3)])
    state = {(row["txid"], row["vout"]): row["state"] for row in outputs}
    rows = {node["address"]: node for node in nodes}
    assert [state[(txid, 0)] for txid in ("d1", "d2", "d3", "d4")] == ["exit"] * 4
    assert [tracer.exit_of(DEPOSIT, tracer.transactions[txid]) for txid in ("d1", "d2")] == ["bridge", "busy"]
    assert [tracer.exit_of(LATER, tracer.transactions[txid]) for txid in ("d3", "d4")] == ["busy", "bridge"]
    for address in (DEPOSIT, LATER):
        assert [rows[address][key] for key in ("role", "exit_type", "label")] == ["exit", "bridge",
                                                                                  "THORChain-style memo"]


def test_a_sender_of_a_start_output_with_a_role_in_the_seed_files_keeps_that_role(tracer: BitcoinTracer) -> None:
    """exit_of: a sender of the start outputs is a bridge exit only without a role in the seed files; a seed stays
    followed, a victim keeps its role."""
    seed, victim = "bc1qseedbitcoin0000000000000000000000000000", "bc1qvictim"
    plain = transaction("t1", [("p", 0, "bc1qa", 10)], [output("bc1qb", 9)], SINCE + 60)
    tracer.roles[victim] = "victim"
    tracer.start_sources.update({seed: PAYOUT_LABEL, victim: PAYOUT_LABEL, VAULT: PAYOUT_LABEL})
    assert tracer.roles[seed] == "seed"
    assert [tracer.exit_of(address, plain) for address in (seed, victim, VAULT)] == ["", "victim", "bridge"]


# ---------- the THORChain linkers' Bitcoin reads ----------

def test_bitcoin_deposit_caches_found_and_unknown_transactions(answers: fakes.Answers, bitcoin: BitcoinApis,
                                                               tmp_path: Path) -> None:
    from collect.cache import GzipJsonFiles
    from collect.thorchain import into_ethereum
    deposits = GzipJsonFiles(tmp_path / "btc", damaged_is_missing=True)
    deposit = transaction("d1", [("p", 0, "bc1qa", 10)], [output("bc1qvault", 9)], SINCE)
    answers.get(f"{MEMPOOL}/tx/d1", deposit)
    answers.get(f"{MEMPOOL}/tx/d2", status=404)
    answers.get(f"{MEMPOOL}/tx/d3", transaction("d3", [], [], None))
    assert into_ethereum.bitcoin_deposit(bitcoin, deposits, "d1") == deposit
    assert into_ethereum.bitcoin_deposit(bitcoin, deposits, "d2") is None
    assert into_ethereum.bitcoin_deposit(bitcoin, deposits, "d3")["txid"] == "d3"
    assert read_gz(tmp_path / "btc" / "d1.json.gz") == {"found": True, "tx": deposit}
    assert read_gz(tmp_path / "btc" / "d2.json.gz") == {"found": False, "tx": None}
    assert not (tmp_path / "btc" / "d3.json.gz").exists()


def test_payout_history_keeps_short_records_and_the_full_payouts(answers: fakes.Answers, blockscout: Blockscout,
                                                                 bitcoin: BitcoinApis, tmp_path: Path) -> None:
    from collect.thorchain.linker import Linker, LinkerCaches
    linker = Linker("2026-10-29T20:00:00.000000Z", "2026-11-12T20:00:00.000000Z", blockscout, bitcoin,
                    LinkerCaches.in_snapshot(tmp_path))
    h = "ab" * 32
    payout = transaction("x1", [("p", 0, "bc1qvault", 5_000)], [output("bc1qme", 3_000), output("bc1qme", 1_000),
                                                                 memo_output(f"OUT:{h.upper()}")], SINCE + 50, 920_001)
    other = transaction("x2", [("p", 1, "bc1qme", 900)], [output("bc1qelse", 800)], SINCE + 40, 920_000)
    answers.get(f"{MEMPOOL}/address/bc1qme/txs/chain", [payout, other])

    history = linker.payout_history("bc1qme", SINCE)

    assert history["since"] == SINCE and history["complete"] is True
    assert history["txs"] == [{"txid": "x1", "block_time": SINCE + 50, "block": 920_001, "memo": f"OUT:{h.upper()}",
                               "outs": [[0, 3_000], [1, 1_000]]},
                              {"txid": "x2", "block_time": SINCE + 40, "block": 920_000, "memo": "", "outs": []}]
    stored = tmp_path / "cache" / "thorchain"
    assert read_gz(stored / "btc" / "bc1qme.json.gz") == history
    assert read_gz(stored / "btc_tx" / "x1.json.gz") == payout
    assert not (stored / "btc_tx" / "x2.json.gz").exists()
    assert linker.payout_history("bc1qme", SINCE + 10) == history and answers.count(MEMPOOL) == 1
