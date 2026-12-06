"""The rules of the walks of the tracers (collect/trace/): where the Ethereum walk starts (the seeds and the theft
recipients, or a start list), which payments a followed address passes on, who becomes a funder, which wallets the
next hop follows, in which order and up to which cap, what becomes an exit instead, and that no wallet is followed
twice.
The downloads come from stores filled by hand; no API answer is prepared, so a download the rules do not need fails
the test."""
from __future__ import annotations

from typing import Any

import pytest

from collect import config
from collect.api.blockscout import Blockscout
from collect.api.trongrid import TronGrid
from collect.cache import InMemory
from collect.folders import Folders
from collect.rules import ExpansionPolicy, is_busy, worth_following
from collect.snapshots import window
from collect.trace.ethereum import Tracer
from collect.trace.tron import TronTracer

SEED, OTHER_SEED, VICTIM = ("0xa000000000000000000000000000000000000001", "0xa000000000000000000000000000000000000002",
                            "0xb000000000000000000000000000000000000001")
A, B, C, D, F, X = ("0x" + 20 * letter for letter in ("a1", "b1", "c1", "d1", "f1", "e9"))
ROUTER, VAULT = config.THORCHAIN_ROUTERS[0].lower(), "0x" + "7a" * 20
T0, T1, T2 = "2026-10-29T22:00:00.000000Z", "2026-10-30T01:00:00.000000Z", "2026-10-31T01:00:00.000000Z"


# ---------- Ethereum ----------

@pytest.fixture
def ethereum(small_folders: Folders, blockscout: Blockscout) -> Tracer:
    from collect.trace.ethereum import Tracer, open_snapshot
    start, end = window("binance", 14)
    snapshot = small_folders.case("binance") / "until_2026-11-12T20_test"
    inputs, caches = open_snapshot(small_folders, "binance", snapshot)
    return Tracer(start, end, snapshot, blockscout, caches, inputs)


def eth(tx_hash: str, src: str, dst: str, amount: float, timestamp: str, **extra: str) -> dict:
    """A transfer of ETH as Blockscout's lists give it to the tracer (records/ethereum.py transfer_row)."""
    return {"tx_hash": tx_hash, "idx": "", "kind": "native", "timestamp": timestamp, "block": 1, "src": src, "dst": dst,
            "token": "", "symbol": "ETH", "amount": amount, **extra}


def downloaded(tracer: Tracer, address: str, direction: str, rows: list[dict]) -> None:
    """The transfers of `address` as if fetched in this window."""
    tracer.caches.transfers.set(f"{address}_{direction}",
                                {"key": tracer.cache_key, "rows": rows, "meta": {}, "complete": True})


def test_a_seed_passes_on_its_payments_and_its_payers_become_funders(ethereum: Tracer) -> None:
    tracer = ethereum
    tracer.node(SEED, 0, tracer.start)
    downloaded(tracer, SEED, "from", [eth("0x01", SEED, A, 5.0, T1), eth("0x02", SEED, A, 1.0, T2),
                                      eth("0x03", SEED, B, 0.0001, T1),                  # dust: below MIN_USD_EDGE
                                      eth("0x04", X, SEED, 3.0, T1),                     # not paid by the seed
                                      eth("0x05", SEED, ROUTER, 0.0, T1, vault=VAULT)])  # a deposit names a vault
    downloaded(tracer, SEED, "to", [eth("0x06", F, SEED, 2.0, T0), eth("0x07", OTHER_SEED, SEED, 9.0, T0),
                                    eth("0x08", VICTIM, SEED, 1.0, T0)])

    paid = tracer.expand(SEED, 1)

    assert paid == [(A, 5.0 * config.ETH_PRICE_USD), (A, 1.0 * config.ETH_PRICE_USD)]
    assert [(edge["tx_hash"], edge["hop"], edge["usd"]) for edge in tracer.edges] == [
        ("0x01", 1, 11950.0), ("0x02", 1, 2390.0), ("0x06", 0, 4780.0), ("0x08", 0, 2390.0)]
    assert (tracer.nodes[SEED]["expanded"], tracer.nodes[SEED]["complete"]) == (True, True)
    assert {address: (n["role"], n["hop"]) for address, n in tracer.nodes.items() if address != SEED} == {
        A: ("traced", 1), F: ("funder", -1), VICTIM: ("victim", -1)}
    assert VAULT in tracer.vaults


def test_a_wallet_passes_on_only_what_left_after_the_money_arrived(ethereum: Tracer) -> None:
    """A funder that the trail pays later is followed like any traced wallet."""
    tracer = ethereum
    tracer.node(A, 1, T1)
    tracer.node(F, -1, T0)["role"] = "funder"
    downloaded(tracer, A, "from", [eth("0x11", A, C, 10.0, T0), eth("0x12", A, C, 10.0, T2), eth("0x13", A, F, 5.0,
                                                                                                 T2)])

    assert tracer.expand(A, 2) == [(C, 23900.0), (F, 11950.0)]
    assert [edge["tx_hash"] for edge in tracer.edges] == ["0x12", "0x13"]
    assert (tracer.nodes[F]["role"], tracer.nodes[F]["hop"]) == ("traced", 2)


def test_vaults_named_by_router_deposits_become_bridge_exits_unless_already_followed(
        ethereum: Tracer, capsys: pytest.CaptureFixture[str]) -> None:
    tracer = ethereum
    for address in (A, B):
        tracer.node(address, 1, T1)
    tracer.nodes[B]["expanded"] = True

    tracer.mark_vault(A)
    tracer.mark_vault(B)
    tracer.mark_vault(A)

    assert (tracer.nodes[A]["role"], tracer.nodes[A]["exit_type"], tracer.nodes[A]["label"]) == ("exit", "bridge",
                                                                                                 "THORChain vault")
    assert tracer.nodes[B]["role"] == "traced"
    assert tracer.vault_counts() == {"known_from_snapshots": 0, "found_in_this_run": 2, "in_this_snapshot": 1,
                                     "followed_before_recognised": [B]}
    assert capsys.readouterr().out == f"  ! THORChain vault {B} was followed before a deposit named it\n"


def test_the_next_hop_follows_the_largest_receivers_up_to_the_cap_without_busy_wallets(ethereum: Tracer) -> None:
    tracer = ethereum
    for address in (A, B, C, D, X):
        tracer.node(address, 1, T1)
    tracer.nodes[X]["role"] = "exit"
    received = {A: 20_000.0, B: 50_000.0, C: 9_999.99, D: 50_000.0, X: 1e6}

    candidates = worth_following(received, tracer.nodes, config.MIN_USD_TO_EXPAND)

    assert candidates == [B, D, A]                     # at least MIN_USD_TO_EXPAND; the most first, ties by address
    tracer.caches.activity.set(B, [config.BUSY_TRANSACTIONS + 1, 0])
    tracer.caches.activity.set(D, [config.BUSY_TRANSACTIONS, config.BUSY_TOKEN_TRANSFERS])
    assert tracer.next_frontier(candidates, 1) == ([D], 1)  # A is not looked at: the cap is reached
    assert (tracer.nodes[B]["role"], tracer.nodes[B]["exit_type"], tracer.nodes[B]["label"]) == (
        "exit", "busy", "5,001 transactions, 0 token transfers (bot or service?)")
    assert tracer.nodes[A]["role"] == "traced"


def test_an_address_is_busy_above_either_limit_of_its_activity() -> None:
    assert not is_busy(config.BUSY_TRANSACTIONS, config.BUSY_TOKEN_TRANSFERS)
    assert is_busy(config.BUSY_TRANSACTIONS + 1, 0)
    assert is_busy(0, config.BUSY_TOKEN_TRANSFERS + 1)


def test_the_policy_of_the_settings_takes_the_cap_of_the_command_line() -> None:
    default = ExpansionPolicy(5, config.MAX_EXPAND_PER_HOP, config.MIN_USD_TO_EXPAND)
    assert ExpansionPolicy.of_settings(5) == default
    assert ExpansionPolicy.of_settings(5, 0) == default                # --cap 0 means the default, as before
    assert ExpansionPolicy.of_settings(5, 2000) == ExpansionPolicy(5, 2000, config.MIN_USD_TO_EXPAND)


def test_step_2_starts_at_the_seeds_and_the_wallets_a_victim_paid_in_a_seed_sent_transaction(ethereum: Tracer) -> None:
    tracer = ethereum
    tracer.caches.transfers.set(f"{SEED}_sent", {"key": tracer.cache_key, "complete": True, "txs": {"0xt1": [VICTIM,
                                                                                                             "sweep"]}})
    tracer.caches.transfers.set(f"{OTHER_SEED}_sent", {"key": tracer.cache_key, "complete": True, "txs": {}})
    downloaded(tracer, VICTIM, "from", [eth("0xt1", VICTIM, B, 5.0, T0), eth("0xt1", VICTIM, A, 4.0, T0),
                                        eth("0xt1", VICTIM, OTHER_SEED, 1.0, T0),     # a seed: no theft recipient
                                        eth("0xt2", VICTIM, C, 5.0, T0)])             # not sent by a seed

    seeds = tracer.seeds_at_hop_0()
    theft = tracer.theft_recipients(seeds)

    assert (seeds, theft) == ([SEED, OTHER_SEED], [A, B])
    assert {address: (n["role"], n["hop"], n["first_seen"]) for address, n in tracer.nodes.items()} == {
        SEED: ("seed", 0, tracer.start), OTHER_SEED: ("seed", 0, tracer.start), A: ("traced", 0, T0), B: ("traced", 0,
                                                                                                          T0)}
    assert tracer.nodes[A]["label"] == "theft recipient (paid by a victim in a seed-sent transaction)"
    assert [(edge["dst"], edge["hop"]) for edge in tracer.edges] == [(B, 0), (A, 0)]


def test_a_start_list_starts_at_the_wallets_that_thorchain_paid_enough(ethereum: Tracer,
                                                                       capsys: pytest.CaptureFixture[str]) -> None:
    """Each start address with its transfers from a THORChain router or vault at hop 0; the seeds are not at hop 0."""
    tracer = ethereum
    tracer.mark_vault(VAULT)
    exchange = "0xc000000000000000000000000000000000000001"         # in the hand-made exchange list
    downloaded(tracer, A, "to", [eth("0x21", ROUTER, A, 3.0, T2), eth("0x22", VAULT, A, 2.0, T1),
                                 eth("0x23", X, A, 100.0, T0)])                    # not from THORChain
    downloaded(tracer, B, "to", [eth("0x24", ROUTER, B, 1.0, T1)])
    downloaded(tracer, C, "to", [eth("0x25", ROUTER, C, 10.0, T1)])
    downloaded(tracer, D, "to", [eth("0x26", X, D, 10.0, T1)])
    downloaded(tracer, exchange, "to", [eth("0x27", ROUTER, exchange, 10.0, T1)])
    tracer.caches.activity.set(A, [config.BUSY_TRANSACTIONS, config.BUSY_TOKEN_TRANSFERS])
    tracer.caches.activity.set(C, [config.BUSY_TRANSACTIONS + 1, 0])
    starts = {address: {"address": address} for address in (D, C, B, A, exchange)}

    followed = tracer.start_list_at_hop_0(starts, 10_000)

    assert followed == [A]
    assert {address: start["status"] for address, start in starts.items()} == {
        A: "followed", B: "below_min_usd_to_expand", C: "busy", D: "no_thorchain_transfer", exchange: "not_a_wallet"}
    assert starts[A] == {"address": A, "thorchain_transfers": 2, "thorchain_usd": 11950.0, "first_thorchain": T1,
                         "last_thorchain": T2, "status": "followed", "role": "traced", "exit_type": "",
                         "label": "THORChain payout of a swap from Tron"}
    assert (starts[C]["role"], starts[C]["exit_type"]) == ("exit", "busy")
    assert (starts[exchange]["role"], starts[exchange]["label"]) == ("exit", "Binance: Binance 14")
    assert "role" not in starts[D] and D not in tracer.nodes and SEED not in tracer.nodes
    assert (tracer.nodes[A]["hop"], tracer.nodes[A]["first_seen"]) == (0, T1)
    assert [edge["tx_hash"] for edge in tracer.edges] == ["0x21", "0x22", "0x24", "0x27", "0x25"]
    assert {edge["hop"] for edge in tracer.edges} == {0}
    assert capsys.readouterr().out.splitlines() == [
        "  start: 5/5 addresses read, 1 followed, 0 API calls",
        "  start list by status: no_thorchain_transfer 1, busy 1, below_min_usd_to_expand 1, followed 1, not_a_wallet 1"]


class ReadsRecorded:
    """An in-memory store that records the keys read from it, in order."""

    def __init__(self) -> None:
        self.store, self.read = InMemory(), []

    def contains(self, key: str) -> bool:
        return self.store.contains(key)

    def get(self, key: str) -> Any:
        self.read.append(key)
        return self.store.get(key)

    def set(self, key: str, value: Any) -> None:
        self.store.set(key, value)


def test_the_walk_follows_each_wallet_once_by_the_policy_it_is_given(small_folders: Folders, blockscout: Blockscout,
                                                                     capsys: pytest.CaptureFixture[str]) -> None:
    """A pays C most, B less, D too little; with a cap of 1 only C is followed in hop 2 and B, which C pays too, in
    hop 3. Neither wallet that pays back an earlier one makes it followed again."""
    from collect.trace.ethereum import EthereumCaches, Tracer, open_snapshot
    start, end = window("binance", 14)
    snapshot = small_folders.case("binance") / "until_2026-11-12T20_test"
    inputs, _ = open_snapshot(small_folders, "binance", snapshot)
    transfers, activity = ReadsRecorded(), ReadsRecorded()
    tracer = Tracer(start, end, snapshot, blockscout, EthereumCaches(transfers, InMemory(), activity), inputs)
    downloaded(tracer, A, "from", [eth("0x31", A, B, 1.0, T1), eth("0x32", A, C, 2.0, T1), eth("0x33", A, D, 0.1, T1)])
    downloaded(tracer, C, "from", [eth("0x34", C, A, 1.0, T2), eth("0x35", C, B, 1.0, T2)])
    downloaded(tracer, B, "from", [eth("0x36", B, A, 5.0, T2), eth("0x37", B, C, 5.0, T2)])
    for address in (B, C):
        activity.set(address, [1, 1])
    tracer.node(A, 0, T0)

    tracer.run([A], ExpansionPolicy(hops=3, cap=1, min_usd=1_000))

    assert transfers.read == [f"{A}_from", f"{C}_from", f"{B}_from"]
    assert activity.read == [C, B]                       # B is not looked at in hop 1: the cap is reached
    assert {address: (n["hop"], n["expanded"]) for address, n in tracer.nodes.items()} == {
        A: (0, True), B: (1, True), C: (1, True), D: (1, False)}
    assert [(edge["tx_hash"], edge["hop"]) for edge in tracer.edges] == [
        ("0x31", 1), ("0x32", 1), ("0x33", 1), ("0x34", 2), ("0x35", 2), ("0x36", 3), ("0x37", 3)]
    done = [line for line in capsys.readouterr().out.splitlines() if line.startswith("hop ")]
    assert done == [
        "hop 1 done: 3 plain addresses received money and are not followed yet, 2 of them at least USD 1,000; "
        "0 of those are busy (bots or services); 1 are followed next",
        "hop 2 done: 1 plain addresses received money and are not followed yet, 1 of them at least USD 1,000; "
        "0 of those are busy (bots or services); 1 are followed next",
        "hop 3 done: 0 plain addresses received money and are not followed yet, 0 of them at least USD 1,000; "
        "0 of those are busy (bots or services); last hop, not followed further"]


# ---------- Tron ----------

TSEED, TVICTIM = "TSeedTron1111111111111111111111111", "TVictimTron111111111111111111111111"
TA, TB, TC, TD, TF = (f"T{letter * 33}" for letter in "ABCDF")


@pytest.fixture
def tron(small_folders: Folders, trongrid: TronGrid) -> TronTracer:
    from collect.trace.tron import TronTracer, open_snapshot
    start, end = window("binance", 14)
    snapshot = small_folders.case("binance") / "tron_until_2026-11-12T20_test"
    inputs, caches = open_snapshot(small_folders, "binance", snapshot)
    return TronTracer(start, end, snapshot, trongrid, caches, inputs)


def tron_row(tx_hash: str, ms: int, src: str, dst: str, amount: float, symbol: str = "TRX", kind: str = "trx") -> dict:
    """A transfer as the Tron tracer stores it (TronTracer.transfers)."""
    return {"tx_hash": tx_hash, "idx": 0, "kind": kind, "ms": ms, "block": "", "src": src, "dst": dst,
            "token": "" if symbol == "TRX" else "TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t", "symbol": symbol,
            "amount": amount, "memo": ""}


def tron_downloaded(tracer: TronTracer, address: str, direction: str, rows: list[dict], complete: bool = True) -> None:
    tracer.caches.transfers.set(f"{address}_{direction}", {"key": tracer.cache_key, "complete": complete, "rows": rows})


def test_a_tron_seed_passes_on_its_payments_in_time_order_and_finds_its_funders(tron: TronTracer) -> None:
    tracer = tron
    ms = tracer.start_ms + 3_600_000
    tracer.node(TSEED, 0, tracer.start)
    tron_downloaded(tracer, TSEED, "from", [tron_row("t2", ms + 2, TSEED, TA, 50_000.0),
                                            tron_row("u1", ms + 1, TSEED, TA, 20_000.0, symbol="USDT", kind="trc20"),
                                            tron_row("t3", ms + 3, TSEED, TSEED, 9.0),       # to itself
                                            tron_row("t4", ms + 4, TB, TSEED, 9.0)])         # into the seed
    tron_downloaded(tracer, TSEED, "to", [tron_row("t5", ms - 5, TF, TSEED, 100.0),
                                          tron_row("t6", ms - 4, TC, TSEED, 200.0, kind="trx_internal"),
                                          tron_row("t7", ms - 3, TVICTIM, TSEED, 1_000.0)])

    paid = tracer.expand(TSEED, 1, tracer.transfers(TSEED, "from"))

    assert paid == [(TA, 20_000.0), (TA, 50_000.0 * config.TRX_PRICE_USD)]
    assert [(edge["tx_hash"], edge["hop"]) for edge in tracer.edges] == [("u1", 1), ("t2", 1), ("t5", 0), ("t6", 0),
                                                                         ("t7", 0)]
    assert {address: (n["role"], n["exit_type"], n["hop"]) for address,
            n in tracer.nodes.items() if address != TSEED} == {
        TA: ("traced", "", 1), TF: ("funder", "", -1), TC: ("exit", "contract", -1), TVICTIM: ("victim", "", -1)}
    assert tracer.nodes[TC]["label"] == "contract (paid TRX inside a contract call)"


def test_the_tron_frontier_leaves_out_busy_addresses_and_contracts(tron: TronTracer) -> None:
    tracer = tron
    ms = tracer.start_ms + 3_600_000
    for address in (TA, TB):
        tracer.node(address, 1, tracer.start)
    tron_downloaded(tracer, TA, "from", [tron_row("t1", ms, TA, TC, 100_000.0), tron_row("t2", ms, TA, TD, 40_000.0,
                                                                                     symbol="USDT", kind="trc20")])
    tron_downloaded(tracer, TB, "from", [], complete=False)          # more pages than TronGrid's page cap

    received = tracer.expand_hop([TA, TB], 2)

    assert received == {TC: 100_000.0 * config.TRX_PRICE_USD, TD: 40_000.0}
    assert (tracer.nodes[TB]["role"], tracer.nodes[TB]["exit_type"], tracer.nodes[TB]["expanded"]) == ("exit", "busy",
                                                                                                       False)
    assert tracer.nodes[TB]["label"] == f"more than {config.TRON_MAX_PAGES} pages of transfers in the window (service?)"
    candidates = worth_following(received, tracer.nodes, config.MIN_USD_TO_EXPAND)
    assert candidates == [TD, TC]
    tracer.caches.contracts.set(TD, [True, "SunSwapV2Router"])
    tracer.caches.contracts.set(TC, [False, ""])
    assert tracer.next_frontier(candidates, 5) == ([TC], 1)
    assert (tracer.nodes[TD]["role"], tracer.nodes[TD]["exit_type"], tracer.nodes[TD]["label"]) == ("exit", "contract",
                                                                                                    "SunSwapV2Router")


def test_the_tron_walk_starts_at_the_seeds_and_follows_by_the_policy_it_is_given(
        small_folders: Folders, trongrid: TronGrid, capsys: pytest.CaptureFixture[str]) -> None:
    """TA pays TC most, TB less, TD too little; with a cap of 1 only TC is followed in hop 2, and in hop 2, the last,
    the candidate TB is still checked for being a contract."""
    from collect.trace.tron import TronCaches, TronTracer, open_snapshot
    start, end = window("binance", 14)
    snapshot = small_folders.case("binance") / "tron_until_2026-11-12T20_test"
    inputs, _ = open_snapshot(small_folders, "binance", snapshot)
    transfers, contracts = ReadsRecorded(), ReadsRecorded()
    tracer = TronTracer(start, end, snapshot, trongrid, TronCaches(transfers, contracts), inputs)
    ms = tracer.start_ms + 3_600_000
    tron_downloaded(tracer, TA, "from", [tron_row("u1", ms, TA, TC, 5_000.0, symbol="USDT", kind="trc20"),
                                         tron_row("u2", ms, TA, TB, 3_000.0, symbol="USDT", kind="trc20"),
                                         tron_row("u3", ms, TA, TD, 500.0, symbol="USDT", kind="trc20")])
    tron_downloaded(tracer, TC, "from", [tron_row("u4", ms + 1, TC, TB, 2_000.0, symbol="USDT", kind="trc20"),
                                         tron_row("u5", ms + 1, TC, TA, 1_000.0, symbol="USDT", kind="trc20")])
    for address in (TB, TC):
        contracts.set(address, [False, ""])

    assert tracer.seeds_at_hop_0() == [TSEED]
    assert (tracer.nodes[TSEED]["role"], tracer.nodes[TSEED]["hop"], tracer.nodes[TSEED]["first_seen"]) == (
        "seed", 0, tracer.start)
    tracer.node(TA, 0, tracer.start)
    tracer.run([TA], ExpansionPolicy(hops=2, cap=1, min_usd=1_000))

    assert transfers.read == [f"{TA}_from", f"{TC}_from"]
    assert contracts.read == [TC, TB]
    assert {address: (n["hop"], n["expanded"]) for address, n in tracer.nodes.items() if address != TSEED} == {
        TA: (0, True), TB: (1, False), TC: (1, True), TD: (1, False)}
    done = [line for line in capsys.readouterr().out.splitlines() if line.startswith("hop ")]
    assert done == [
        "hop 1 done: 3 plain addresses received money and are not followed yet, 2 of them at least USD 1,000; "
        "0 of those are contracts; 1 are followed next",
        "hop 2 done: 1 plain addresses received money and are not followed yet, 1 of them at least USD 1,000; "
        "0 of those are contracts; last hop, not followed further"]


# ---------- Bitcoin ----------

def test_stolen_btc_by_output_state_and_into_exits_by_type() -> None:
    from collect.trace.bitcoin import btc_into_exits, stolen_btc_by_state
    outputs = [{"state": "held", "stolen_btc": 0.5}, {"state": "exit", "stolen_btc": 0.25},
               {"state": "held", "stolen_btc": 0.00004}, {"state": "followed", "stolen_btc": 1.0}]
    assert stolen_btc_by_state(outputs) == {"exit": 0.25, "followed": 1.0, "held": 0.5}
    assert list(stolen_btc_by_state(outputs)) == ["exit", "followed", "held"]
    nodes = [{"address": "bc1x", "role": "exit", "exit_type": "busy"}, {"address": "bc1t", "role": "traced",
                                                                        "exit_type": ""},
             {"address": "coinjoin:ab", "role": "exit", "exit_type": "coinjoin"},
             {"address": "bc1b", "role": "exit", "exit_type": "bridge"}]
    transfers = [{"dst": "bc1x", "hop": 2, "amount": 0.1}, {"dst": "bc1x", "hop": 3, "amount": 0.30004},
                 {"dst": "bc1b", "hop": 0, "amount": 9.0},                          # hop 0: not counted
                 {"dst": "bc1t", "hop": 1, "amount": 1.0}, {"dst": "coinjoin:ab", "hop": 1, "amount": 0.2}]
    assert btc_into_exits(transfers, nodes) == {"busy": 0.4, "coinjoin": 0.2}
