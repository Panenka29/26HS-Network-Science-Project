"""The links of the THORChain swaps (collect/thorchain/): from Ethereum into Bitcoin, which transfers into THORChain are
deposits and which addresses are vaults, which deposits ask for a payout on Bitcoin, which Bitcoin transactions pay
them out, and the rows of the link tables. Hand-made transfers, memos and histories; the memos come from a fake
linker that answers from tables."""
from __future__ import annotations

from collections import Counter
from types import SimpleNamespace

import pandas as pd

from collect import config
from collect.api.bitcoin import BitcoinApis
from collect.api.blockscout import Blockscout
from collect.api.trongrid import TronGrid
from collect.thorchain import eth_to_bitcoin as eth
from collect.thorchain.linker import payouts_in
from collect.thorchain.memos import parse_memo

ROUTER = config.THORCHAIN_ROUTERS[0].lower()
VAULT1, VAULT2 = "0x" + "71" * 20, "0x" + "72" * 20
S1, S2, S3 = "0x" + "51" * 20, "0x" + "52" * 20, "0x" + "53" * 20
BTC_PAYOUT = "bc1qxy2kgdygjrsqtzq2n0yrf2493p83kkfjhx0wlh"
TIME = "2026-10-30T0{}:00:00.000000Z"
COLUMNS = ["tx_hash", "idx", "kind", "timestamp", "block", "src", "dst", "token", "symbol", "amount", "usd"]


def transfer(tx: str, hour: int, src: str, dst: str, usd: float, kind: str = "native") -> tuple:
    return (tx, "", kind, TIME.format(hour), 100 + hour, src, dst, "", "ETH", usd / config.ETH_PRICE_USD, usd)


def record(tx_hash: str, memo: str = "", vault: str = "") -> dict:
    """A deposit record as the linker keeps it (thorchain/linker.py deposit_record)."""
    return {"hash": tx_hash, "to": ROUTER, "timestamp": "", "memo": memo, "vault": vault, "asset": "", "method": ""}


class FakeLinker:
    """The memo reads of the linker, answered from tables: the senders' own transactions and single transactions."""

    def __init__(self, own: dict[str, list[dict]], single: dict[str, dict]) -> None:
        self.own, self.single, self.asked = own, single, []

    def read_memos(self, senders: list[str], records: dict, label: str) -> None:
        self.asked.append((label, list(senders)))
        for sender in senders:
            for row in self.own.get(sender, []):
                records.setdefault(row["hash"], row)

    def one_deposit(self, tx_hash: str) -> dict:
        self.asked.append(("alone", tx_hash))
        return self.single.get(tx_hash, record(tx_hash))


SWAP = f"=:BTC.BTC:{BTC_PAYOUT}:0/1/0"
TRANSFERS = pd.DataFrame([transfer("0xAA01", 1, S1, ROUTER, 50_000.0),       # a deposit that names vault 1
                          transfer("0xaa02", 2, S2, ROUTER, 20_000.0),       # its memo only in the transaction itself
                          transfer("0xaa03", 3, VAULT2, ROUTER, 9_000.0),    # vault 2's own router call (OUT:)
                          transfer("0xaa04", 4, S3, VAULT1, 7_000.0),        # straight into vault 1
                          transfer("0xaa05", 5, VAULT1, VAULT2, 1_000.0),    # between vaults: no deposit
                          transfer("0xaa06", 6, ROUTER, VAULT1, 2_000.0),    # out of the router: no deposit
                          transfer("0xaa07", 0, S1, "0x" + "99" * 20, 5.0)], columns=COLUMNS)
LINKER = FakeLinker(own={S1: [record("0xaa01", SWAP, VAULT1)],
                         VAULT2: [record("0xaa03", "OUT:" + "ab" * 32)],
                         S3: [record("0xaa04", "=:e:" + S3)]},
                    single={"0xaa02": record("0xaa02", "=:ETH.ETH:" + S2, VAULT1)})


def found(deposit: str | None = None, limit: int | None = None) -> eth.Deposits:
    LINKER.asked.clear()
    return eth.deposits_and_vaults(LINKER, TRANSFERS, TRANSFERS[TRANSFERS.dst == ROUTER], {ROUTER}, deposit, limit)


def test_vaults_come_from_the_deposits_that_name_them_and_from_the_senders_of_vault_memos() -> None:
    deposits = found()
    assert (deposits.named, deposits.router_of, deposits.vault_memo_senders) == (Counter({VAULT1: 2}), {VAULT1: ROUTER},
                                                                                 Counter({VAULT2: 1}))
    assert deposits.vaults == {VAULT1, VAULT2}
    assert (list(deposits.out_of_vaults.tx_hash) == ["0xaa03"]
            and list(deposits.out_of_vaults.memo) == ["OUT:" + "ab" * 32])
    assert list(deposits.into_vaults.tx_hash) == ["0xaa04"]
    assert LINKER.asked == [("router", [S1, S2, VAULT2]), ("alone", "0xaa02"), ("vault", [S3])]


def test_deposits_are_the_router_transfers_of_non_vaults_and_the_transfers_into_vaults_in_time_order() -> None:
    deposits = found()
    assert deposits.deposits[["tx_hash", "via", "memo"]].values.tolist() == [
        ["0xAA01", "router", SWAP], ["0xaa02", "router", "=:ETH.ETH:" + S2], ["0xaa04", "vault", "=:e:" + S3]]
    assert list(found(deposit="0xaa0", limit=1).deposits.tx_hash) == ["0xAA01", "0xaa02", "0xaa04"]
    assert list(found(deposit="0XAA02").deposits.tx_hash) == ["0xaa02"]
    assert list(found(limit=2).deposits.tx_hash) == ["0xAA01", "0xaa02"]


def test_deposit_rows_name_the_router_and_the_vault_of_each_deposit() -> None:
    deposits = found()
    rows = eth.deposit_rows(deposits.deposits, deposits.memos, deposits.router_of)
    assert [(row["eth_tx"], row["router"], row["via"], row["vault"], row["to"]) for row in rows] == [
        ("0xaa01", ROUTER, "router", VAULT1, ROUTER), ("0xaa02", ROUTER, "router", VAULT1, ROUTER),
        ("0xaa04", ROUTER, "vault", VAULT1, VAULT1)]
    assert {key: rows[0][key] for key in parse_memo(SWAP)} == parse_memo(SWAP)
    assert rows[0]["payout_address"] == BTC_PAYOUT and rows[2]["memo_type"] == "swap"


def test_vault_rows_count_the_router_calls_and_the_deposits_straight_into_each_vault() -> None:
    addresses = pd.DataFrame({"role": ["exit"]}, index=pd.Index([VAULT1], name="address"))
    assert eth.vault_rows(found(), addresses) == [
        {"vault": VAULT1, "named_in_deposits": 2, "sent_vault_memos": 0, "role_in_snapshot": "exit", "router_calls": 0,
         "router_calls_usd": 0.0, "direct_deposits": 1, "direct_deposits_usd": 7000.0},
        {"vault": VAULT2, "named_in_deposits": 0, "sent_vault_memos": 1, "role_in_snapshot": "", "router_calls": 1,
         "router_calls_usd": 9000.0, "direct_deposits": 0, "direct_deposits_usd": 0.0}]


def swap_row(eth_tx: str, memo: str, timestamp: str = TIME.format(1)) -> dict:
    return {"eth_tx": eth_tx, "timestamp": timestamp, "sender": S1, "router": ROUTER, "memo": memo, **parse_memo(memo)}


def test_only_swaps_to_a_bitcoin_address_on_a_followed_chain_wait_for_a_payout() -> None:
    rows = [swap_row("0x01", SWAP), swap_row("0x02", f"=:b:{BTC_PAYOUT}"), swap_row("0x03", f"=:BTC/BTC:{BTC_PAYOUT}"),
            swap_row("0x04", "=:BTC.BTC:not-an-address"), swap_row("0x05", "=:ETH.ETH:" + S1),
            swap_row("0x06", f"+:BTC.BTC:{BTC_PAYOUT}")]
    want = eth.wanted_payouts(rows, {"BTC"})
    assert {address: [row["eth_tx"] for row in deps] for address, deps in want.items()} == {BTC_PAYOUT: ["0x01",
                                                                                                         "0x02"]}
    assert eth.wanted_payouts(rows, {"ETH"}) == {}


def payout(txid: str, memo: str, block_time: int | None, outs: list[list[int]]) -> dict:
    """A short record of a Bitcoin transaction of a payout address (thorchain/linker.py payout_history)."""
    return {"txid": txid, "block_time": block_time, "block": 900_000, "memo": memo, "outs": outs}


def test_a_payout_names_its_deposit_in_its_memo_and_pays_the_address() -> None:
    deposit = "0x" + "cd" * 32
    history = {"complete": True, "txs": [payout("p1", "OUT:" + "CD" * 32, 1_793_330_000, [[0, 150_000_000]]),
                                         payout("p2", "OUT:" + "cd" * 32, 1_793_330_100, []),
                                         payout("p3", "OUT:" + "ef" * 32, 1_793_330_200, [[1, 5]]),
                                         payout("p4", "REFUND:" + "cd" * 32, 1_793_330_300, [[0, 7]])]}
    assert payouts_in(history, BTC_PAYOUT, {deposit}, "0x") == [(deposit, {**history["txs"][0], "address": BTC_PAYOUT})]
    assert payouts_in(history, BTC_PAYOUT, {"cd" * 32}) == [("cd" * 32, {**history["txs"][0], "address": BTC_PAYOUT})]


class HistoryLinker:
    """The payout histories of the linker, answered from a table; no API is asked."""

    def __init__(self, histories: dict[str, dict]) -> None:
        self.histories, self.bitcoin, self.started = histories, SimpleNamespace(calls=0), 0.0

    def payout_history(self, address: str, since: int) -> dict:
        return self.histories[address]


def test_a_payout_that_the_history_lists_twice_counts_once() -> None:
    """A payout history whose pages overlap (as stored by older runs) can list one transaction twice. The payout then
    counts once, with all its outputs: in payouts_in, in the links from Ethereum and in those from Tron. A second
    payout of the same deposit (another transaction) still counts."""
    from collect.thorchain import tron_to_bitcoin as tron
    deposit, swap = "0x" + "cd" * 32, "ab" * 32
    to_deposit = payout("p1", "OUT:" + "CD" * 32, 1_793_330_000, [[0, 100_000_000], [2, 50_000_000]])
    again_to_deposit = payout("p3", "OUT:" + "cd" * 32, 1_793_330_200, [[0, 10_000_000]])
    to_swap = payout("p2", "OUT:" + "AB" * 32, 1_793_330_100, [[1, 20_000_000]])
    history = {"since": 0, "complete": True,
               "txs": [to_deposit, to_swap, {**to_deposit}, again_to_deposit, {**to_swap}]}
    linker = HistoryLinker({BTC_PAYOUT: history})
    row = swap_row(deposit, SWAP, "2026-10-30T01:00:00.000000Z")

    assert payouts_in(history, BTC_PAYOUT, {deposit}, "0x") == [
        (deposit, {**to_deposit, "address": BTC_PAYOUT}), (deposit, {**again_to_deposit, "address": BTC_PAYOUT})]
    paid, incomplete = eth.bitcoin_payouts(linker, {BTC_PAYOUT: [row]})
    links, out_rows = eth.link([row], eth.Payouts(bitcoin=paid, incomplete=incomplete, refunds={}, ethereum={},
                                                  refunds_unchecked=set()), {"BTC"})
    assert {key: links[0][key] for key in ("status", "btc_txids", "n_payouts", "btc")} == {
        "status": "linked", "btc_txids": "p1|p3", "n_payouts": 2, "btc": 1.6}
    assert [(out["txid"], out["vout"], out["btc"]) for out in out_rows] == [("p1", 0, 1.0), ("p1", 2, 0.5),
                                                                            ("p3", 0, 0.1)]
    tron_row = {"tron_tx": swap, "timestamp": row["timestamp"], "group": "early", "sender": "TS1",
                **{key: value for key, value in parse_memo(SWAP).items() if key != "memo_type"}}
    tron_paid, tron_incomplete = tron.bitcoin_payouts(linker, {BTC_PAYOUT: [tron_row]})
    tron_links, tron_rows = tron.link([tron_row], tron_paid, tron_incomplete, 1_793_400_000)
    assert {key: tron_links[0][key] for key in ("status", "btc_txids", "n_payouts", "vouts", "btc")} == {
        "status": "linked", "btc_txids": "p2", "n_payouts": 1, "vouts": "p2:1", "btc": 0.2}
    assert [(out["txid"], out["vout"], out["btc"]) for out in tron_rows] == [("p2", 1, 0.2)]


def test_links_fill_the_status_payouts_and_refunds_of_each_deposit() -> None:
    linked, refunded, waiting = (swap_row("0x" + letter * 64, SWAP, "2026-10-30T01:00:00.000000Z") for letter in "abc")
    paid = eth.Payouts(
        bitcoin={linked["eth_tx"]: [{**payout("late", "", 1_793_329_000, [[1, 10_000_000]]), "address": BTC_PAYOUT},
                                    {**payout("early", "", 1_793_325_600, [[0, 50_000_000], [2, 25]]),
                                     "address": BTC_PAYOUT}]},
        incomplete=set(),
        refunds={refunded["eth_tx"]: [{"tx": "0xr1", "amount": 0.25}, {"tx": "0xr2", "amount": 0.5}]},
        ethereum={refunded["eth_tx"]: [{"tx": "0xo1"}]}, refunds_unchecked=set())
    rows = [linked, refunded, waiting]

    links, payout_rows = eth.link(rows, paid, {"BTC"})

    assert "status" not in linked                       # the rows given are left as they are
    assert [row["status"] for row in links] == ["linked", "refunded", "no_payout_found"]
    linked, refunded = links[0], links[1]
    assert {key: linked[key] for key in ("btc_txids", "n_payouts", "btc", "first_payout_at", "delay_minutes")} == {
        "btc_txids": "early|late", "n_payouts": 2, "btc": 0.60000025, "first_payout_at": "2026-10-30T02:00:00.000000Z",
        "delay_minutes": 60.0}
    assert {key: refunded[key] for key in ("btc", "refund_txs", "refund_amount", "eth_out_txs")} == {
        "btc": "", "refund_txs": "0xr1|0xr2", "refund_amount": 0.75, "eth_out_txs": "0xo1"}
    assert [(row["txid"], row["vout"], row["btc"], row["address"]) for row in payout_rows] == [
        ("early", 0, 0.5, BTC_PAYOUT), ("early", 2, 2.5e-07, BTC_PAYOUT), ("late", 1, 0.1, BTC_PAYOUT)]


def test_the_first_payout_of_a_deposit_is_its_first_confirmed_one() -> None:
    """A payout not confirmed yet (no block time) comes first in time order; the time of the first payout and the delay
    are those of the first confirmed one, and empty while none is confirmed."""
    deposit = swap_row("0x" + "a" * 64, SWAP, "2026-10-30T01:00:00.000000Z")
    unconfirmed = {**payout("waiting", "", None, [[0, 1_000]]), "address": BTC_PAYOUT}
    confirmed = {**payout("paid", "", 1_793_325_600, [[0, 2_000]]), "address": BTC_PAYOUT}

    for payouts, first, delay in (([unconfirmed, confirmed], "2026-10-30T02:00:00.000000Z", 60.0),
                                  ([unconfirmed], "", "")):
        paid = eth.Payouts(bitcoin={deposit["eth_tx"]: payouts}, incomplete=set(), refunds={}, ethereum={},
                           refunds_unchecked=set())
        links, _ = eth.link([deposit], paid, {"BTC"})
        assert (links[0]["btc_txids"], links[0]["first_payout_at"], links[0]["delay_minutes"]) == (
            "|".join(payout["txid"] for payout in payouts), first, delay)


# ---------- from Tron into Bitcoin ----------

def test_swap_memos_into_bitcoin_in_time_order_with_their_group() -> None:
    from collect.domain import unix
    from collect.thorchain.tron_to_bitcoin import swaps_into_bitcoin
    memos = pd.DataFrame([("T2", "2026-11-05T00:00:00.000000Z", "TS2", "TV", "100", "TRX", "32",
                           f"=:BTC.BTC:{BTC_PAYOUT}"),
                          ("t1", "2026-11-01T00:00:00.000000Z", "TS1", "TV", "200", "USDT", "200",
                           f"=:b:{BTC_PAYOUT}/bc1qr"),
                          ("t3", "2026-11-02T00:00:00.000000Z", "TS1", "TV", "300", "TRX", "", "=:ETH.ETH:0xabc"),
                          ("t4", "2026-11-03T00:00:00.000000Z", "TS1", "TV", "1", "TRX", "",
                           f"+:BTC.BTC:{BTC_PAYOUT}")],
                         columns=["tx_hash", "timestamp", "src", "dst", "amount", "symbol", "usd", "memo"])
    late = unix("2026-11-04T20:00:00Z")

    rows = swaps_into_bitcoin(memos, late, None)

    assert [(row["tron_tx"], row["group"], row["amount"], row["usd"], row["payout_address"],
             row["refund_address"]) for row in rows] == [
        ("t1", "early", 200.0, 200.0, BTC_PAYOUT, "bc1qr"), ("t2", "late", 100.0, 32.0, BTC_PAYOUT, "")]
    assert [row["tron_tx"] for row in swaps_into_bitcoin(memos, late, 1)] == ["t1"]


def test_swaps_from_tron_wait_for_a_payout_on_bitcoin_itself_to_a_bitcoin_address() -> None:
    from collect.thorchain.tron_to_bitcoin import wanted_payouts
    rows = [{"tron_tx": "t1", **parse_memo(SWAP)}, {"tron_tx": "t2", **parse_memo(f"=:BTC/BTC:{BTC_PAYOUT}")},
            {"tron_tx": "t3", **parse_memo("=:b:1BvBMSEYstWetqTFn5Au4m4GFg7xJaNVN2")},
            {"tron_tx": "t4", **parse_memo("=:b:none")}]
    want = wanted_payouts(rows)
    assert {address: [row["tron_tx"] for row in deps] for address, deps in want.items()} == {
        BTC_PAYOUT: ["t1"], "1BvBMSEYstWetqTFn5Au4m4GFg7xJaNVN2": ["t3"]}


def test_links_of_swaps_from_tron_mark_payouts_after_the_window_end() -> None:
    from collect.thorchain.tron_to_bitcoin import by_group, link
    end_s = 1_793_329_200                                                     # 2026-10-30T03:00:00Z
    swap = {"tron_tx": "t1", "timestamp": "2026-10-30T01:00:00.000000Z", "group": "late", "sender": "TS1",
            **{key: value for key, value in parse_memo(SWAP).items() if key != "memo_type"}}
    waiting = {**swap, "tron_tx": "t2"}
    payouts = {"t1": [{**payout("bbbbbbbbb1", "", None, [[0, 20_000_000]]), "address": BTC_PAYOUT},
                      {**payout("aaaaaaaaa1", "", end_s - 3600, [[3, 100_000_000]]), "address": BTC_PAYOUT}]}
    rows = [swap, waiting]

    links, payout_rows = link(rows, payouts, set(), end_s)

    assert "status" not in swap                         # the rows given are left as they are
    swap, waiting = links
    assert {key: swap[key] for key in ("status", "btc_txids", "n_payouts", "vouts", "btc", "btc_usd", "first_payout_at",
                                       "delay_minutes", "payout_after_window")} == {
        "status": "linked", "btc_txids": "bbbbbbbbb1|aaaaaaaaa1", "n_payouts": 2, "vouts": "bbbbbbbb:0|aaaaaaaa:3",
        "btc": 1.2, "btc_usd": round(1.2 * config.BTC_PRICE_USD, 2), "first_payout_at": "2026-10-30T02:00:00.000000Z",
        "delay_minutes": 60.0, "payout_after_window": True}
    assert (waiting["status"], waiting["btc"], waiting["payout_after_window"]) == ("no_payout_found", "", "")
    assert [(row["txid"], row["vout"], row["btc"], row["after_window"]) for row in payout_rows] == [
        ("bbbbbbbbb1", 0, 0.2, True), ("aaaaaaaaa1", 3, 1.0, False)]

    link_table = pd.DataFrame([{**swap, "amount": 10.0, "usd": 3.2},
                               {**waiting, "group": "early", "amount": 5.0, "usd": 1.6}])
    payout_table = pd.DataFrame([{**row, "usd": 0.0} for row in payout_rows])
    assert by_group(link_table, payout_table) == {
        "early": {"swaps": 1, "trx": 5.0, "usd": 1.6, "tron_senders": 1, "payout_addresses": 1, "linked": 0,
                  "payout_transactions": 0, "payout_outputs": 0, "payout_btc": 0.0},
        "late": {"swaps": 1, "trx": 10.0, "usd": 3.2, "tron_senders": 1, "payout_addresses": 1, "linked": 1,
                 "payout_transactions": 2, "payout_outputs": 2, "payout_btc": 1.2}}


# ---------- payouts into Ethereum ----------

PAID = "0x" + "d1" * 20                     # the address a payout on Ethereum went to
PAYOUT_S = 1_793_329_200                    # the time of that payout, 2026-10-30T03:00:00Z


def bitcoin_deposit(memo: str, block_time: int | None) -> dict:
    """A Bitcoin transaction in Esplora's form: two senders pay the vault and get change back, with a memo."""
    return {"txid": "f" * 64,
            "vin": [{"prevout": {"scriptpubkey_address": "bc1qsender1", "value": 1_000_000_000}},
                    {"prevout": {"scriptpubkey_address": "bc1qsender2", "value": 50_000_000}}, {"prevout": None}],
            "vout": [{"scriptpubkey_address": "bc1qvault", "scriptpubkey_type": "v0_p2wpkh", "value": 900_000_000},
                     {"scriptpubkey_address": "bc1qsender1", "scriptpubkey_type": "v0_p2wpkh", "value": 140_000_000},
                     {"scriptpubkey_type": "op_return", "scriptpubkey_asm": "OP_RETURN OP_PUSHBYTES " + memo.encode().hex(),
                      "value": 0}],
            "status": {"confirmed": True, "block_time": block_time} if block_time else {"confirmed": False}}


def tron_deposit(memo: str, ms: int) -> dict:
    """A Tron TRX transfer as TronGrid's gettransactionbyid gives it."""
    return {"raw_data": {"contract": [{"type": "TransferContract", "parameter": {"value": {
        "owner_address": "41" + "11" * 20, "to_address": "41" + "22" * 20, "amount": 2_500_000}}}],
        "data": memo.encode().hex(), "timestamp": ms}}


def test_deposit_columns_of_a_bitcoin_deposit() -> None:
    from collect.thorchain.into_ethereum import bitcoin_deposit_columns
    assert bitcoin_deposit_columns(bitcoin_deposit(f"=:ETH.ETH:{PAID.upper()}", PAYOUT_S - 1800), PAID, PAYOUT_S) == {
        "status": "from_bitcoin", "deposit_chain": "bitcoin", "deposit_time": "2026-10-30T02:30:00.000000Z",
        "deposit_senders": "bc1qsender1|bc1qsender2", "deposit_amount": 9.0, "deposit_asset": "BTC",
        "deposit_memo": f"=:ETH.ETH:{PAID.upper()}", "delay_minutes": 30.0}
    other = bitcoin_deposit("=:e:0x" + "e1" * 20, None)
    assert {key: value for key, value in bitcoin_deposit_columns(other, PAID, PAYOUT_S).items()
            if key in ("status", "deposit_time", "delay_minutes")} == {
        "status": "from_bitcoin_other_address", "deposit_time": "", "delay_minutes": ""}


def test_deposit_columns_of_a_tron_deposit() -> None:
    from collect.domain import tron_address
    from collect.thorchain.into_ethereum import tron_deposit_columns
    deposit = tron_deposit(f"=:e:{PAID}", (PAYOUT_S - 600) * 1000)
    assert tron_deposit_columns(deposit, PAID, PAYOUT_S) == {
        "status": "from_tron", "deposit_chain": "tron", "deposit_time": "2026-10-30T02:50:00.000000Z",
        "deposit_senders": tron_address("41" + "11" * 20), "deposit_amount": 2.5, "deposit_asset": "TRX",
        "deposit_memo": f"=:e:{PAID}", "delay_minutes": 10.0}


def test_a_payout_row_names_the_deposit_on_bitcoin_first_then_on_tron(blockscout: Blockscout, bitcoin: BitcoinApis,
                                                                      trongrid: TronGrid) -> None:
    """The stores hold every answer, so no API is asked."""
    from collect.thorchain.into_ethereum import IntoEthereumCaches, payout_row
    from collect.cache import InMemory
    on_bitcoin, on_tron, nowhere = "aa" * 32, "bb" * 32, "cc" * 32
    caches = IntoEthereumCaches(
        payout_calls=InMemory({"0xp1": {"from": VAULT1, "method": "transferOut", "memo": f"OUT:{on_bitcoin.upper()}"},
                               "0xp2": {"from": VAULT1, "method": "transferOut", "memo": f"OUT:{on_tron}"},
                               "0xp3": {"from": VAULT1, "method": "transferOut", "memo": f"OUT:{nowhere}"},
                               "0xp4": {"from": VAULT1, "method": "transferOut", "memo": f"REFUND:{nowhere}"},
                               "0xp5": {"from": "", "method": "", "memo": ""}}),
        bitcoin_deposits=InMemory({on_bitcoin: {"found": True, "tx": bitcoin_deposit(f"=:e:{PAID}", PAYOUT_S - 60)},
                                   on_tron: {"found": False, "tx": None}, nowhere: {"found": False, "tx": None}}),
        tron_deposits=InMemory({on_tron: {"found": True, "tx": tron_deposit(f"=:e:{PAID}", (PAYOUT_S - 60) * 1000)},
                                nowhere: {"found": False, "tx": None}}))
    payouts = pd.DataFrame([(f"0xp{i}", "2026-10-30T03:00:00.000000Z", PAID.upper(), 1.5, 3585.0) for i in range(1, 6)],
                           columns=["tx_hash", "timestamp", "funder", "amount", "usd"])

    rows = [payout_row(row, "funder", blockscout, bitcoin, trongrid, caches) for row in payouts.itertuples()]

    assert [(row["status"], row["deposit_hash"], row.get("deposit_chain", "")) for row in rows] == [
        ("from_bitcoin", on_bitcoin, "bitcoin"), ("from_tron", on_tron, "tron"), ("deposit_not_found", nowhere, ""),
        ("refund", nowhere, ""), ("no_memo", "", "")]
    assert {key: rows[0][key] for key in ("eth_tx", "recipient", "amount", "usd", "vault", "memo",
                                          "delay_minutes")} == {
        "eth_tx": "0xp1", "recipient": PAID.upper(), "amount": 1.5, "usd": 3585.0, "vault": VAULT1,
        "memo": f"OUT:{on_bitcoin.upper()}", "delay_minutes": 1.0}
