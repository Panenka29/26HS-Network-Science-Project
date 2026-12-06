"""The pieces of the check of the Tron contract exits (collect/checks/tron_contracts.py) on hand-made reads: the class
of a receiver, the row of a contract, the counts of a group of contracts and of a collector, and the blocklist."""
from __future__ import annotations

from collections import namedtuple
from collections.abc import Iterable
from pathlib import Path

import pandas as pd

from collect import config
from collect.cache import InMemory
from collect.checks import tron_contracts as check

Exit = namedtuple("Exit", "address hop")
ROLE = {"TSeed": "seed", "TTraced": "traced", "TExit": "exit"}
EXCHANGES = {"TBinance": ("Binance", "Hot Wallet")}
receiver_class = check.receiver_classes(ROLE, EXCHANGES)


def reads(name: str="", creator: str="", code_hash: str="", out: Iterable[dict]=(), trx_now: float=0.0,
          usdt_now: float=0.0, complete: bool=True) -> dict:
    """What read() keeps for one contract."""
    return {"name": name, "creator": creator, "code_hash": code_hash, "creation_tx": "", "created_by_contract": False,
            "trx_now": trx_now, "usdt_now": usdt_now, "out": list(out), "complete": complete}


def paid(to: str, symbol: str, amount: float) -> dict:
    return {"to": to, "symbol": symbol, "amount": amount, "ms": 0}


def test_receiver_class_first_match_wins() -> None:
    assert [receiver_class(address) for address in ("TTraced", "TBinance", "TNobody")] == ["traced", "exchange",
                                                                              "outside the snapshot"]
    assert check.receiver_classes({"TBinance": "exit"}, EXCHANGES)("TBinance") == "exit"


def test_usd_of_a_payment_at_the_fixed_prices() -> None:
    assert check.usd_of(paid("T", "TRX", 10.0)) == 10.0 * config.TRX_PRICE_USD
    assert check.usd_of(paid("T", "USDT", 10.0)) == 10.0


def test_blocklist_and_contract_exits(tmp_path: Path) -> None:
    (tmp_path / "list.txt").write_text(" TA \n\nTB\n")
    assert check.read_blocklist(str(tmp_path / "list.txt")) == {"TA", "TB"}
    assert check.read_blocklist(None) is None
    addresses = pd.DataFrame({"address": ["TZ", "TA", "TB", "TC"], "role": ["exit", "exit", "traced", "exit"],
                              "exit_type": ["contract", "contract", "", "busy"]})
    assert check.contract_exits(addresses, None).address.tolist() == ["TA", "TZ"]
    assert check.contract_exits(addresses, 1).address.tolist() == ["TA"]


def test_contract_row_names_the_receiver_paid_most() -> None:
    nodes = pd.DataFrame({"s_in": [1234.567]}, index=pd.Index(["TC"], name="address"))
    contract_reads = reads(name="Pool", out=[paid("TBinance", "USDT", 100.0), paid("TTraced", "TRX", 1000.0),
                                             paid("TTraced", "USDT", 50.0)], trx_now=3.333, usdt_now=1.006)

    row = check.contract_row(Exit("TC", 4), contract_reads, nodes, receiver_class, {"TC"})

    assert row == {"address": "TC", "hop": 4, "usd_in": 1234.57, "name": "Pool", "creator": "",
                   "created_by_contract": False, "code_hash": "", "creation_tx": "", "trx_now": 3.33, "usdt_now": 1.01,
                   "usdt_out": 150.0,
                   "trx_out": 1000.0, "n_out": 3, "receivers": 2, "top_receiver": "TTraced",
                   "top_receiver_class": "traced", "usd_out_by_class": "traced:370|exchange:100",
                   "on_blocklist": True, "complete": True}
    empty = check.contract_row(Exit("TD", 2), reads(), nodes, receiver_class, None)
    assert [empty[key] for key in ("usd_in", "top_receiver", "top_receiver_class", "on_blocklist")] == [0.0, "", "", ""]


def test_counts_of_a_group_of_contracts() -> None:
    raw = {"TC1": reads(name="Pool", creator="TMaker", code_hash="h1", out=[paid("TBinance", "USDT", 900.0)],
                        usdt_now=2000.0),
           "TC2": reads(creator="TMaker", code_hash="h1", out=[paid("TX", "TRX", 100.0)], complete=False),
           "TC3": reads(code_hash="h2")}
    rows = [check.contract_row(Exit(address, 1), contract_reads, pd.DataFrame({"s_in": [10.0]},
                                                                              index=pd.Index([address],
                                                                                             name="address")),
                               receiver_class, None) for address, contract_reads in raw.items()]
    table = check.contract_table(rows)
    assert table.creator_contracts.tolist() == [2, 2, 0]

    counts = check.group_summary(table, raw, receiver_class)

    assert counts == {"contracts": 3, "with a name": 1, "usd_in": 30, "different creators": 1,
                      "contracts of the 3 busiest creators": [2], "different code": 2,
                      "contracts with the 3 most common codes": [2, 1], "created by another contract": 0,
                      "different receivers of what they paid out": 2, "paid something out in the window": 2,
                      "usd_out_by_receiver_class": {"exchange": 900,
                                                    "outside the snapshot": round(100 * config.TRX_PRICE_USD)},
                      "hold now at least USD 1,000": 1, "usdt_now": 2000, "trx_now": 0, "incomplete": 1}


def test_counts_of_a_collector_with_and_without_the_blocklist() -> None:
    contract_reads = {"type": "plain account", "trx_now": 1.4, "usdt_now": 99.6,
                      "in": [{"other": "TC1", "usdt": 60.0, "ms": 1}, {"other": "TC2", "usdt": 30.0, "ms": 2},
                             {"other": "TOther", "usdt": 10.0, "ms": 3}],
                      "out": [{"other": "TBinance", "usdt": 75.0, "ms": 4},
                              {"other": "TTraced", "usdt": 25.0, "ms": 5}],
                      "complete": True}

    counts = check.collector_summary("TCol", contract_reads, {"TC1", "TC2"}, receiver_class, None)
    listed = check.collector_summary("TCol", contract_reads, {"TC1", "TC2"}, receiver_class, {"TCol", "TOther",
                                                                                              "TTraced"})

    assert counts == {"contracts of this check that pay it": 2, "account type": "plain account", "usdt_now": 100,
                      "trx_now": 1, "usdt transfers in": 3, "senders": 3, "usdt in": 100,
                      "usdt in from the contracts of this check": 90, "usdt transfers out": 2, "receivers": 2,
                      "usdt out": 100, "largest receiver's share of usdt out": 0.75,
                      "usdt out by receiver class": {"exchange": 75, "traced": 25}, "lists complete": True,
                      "on_blocklist": ""}
    assert listed == {**counts, "on_blocklist": True, "senders on the blocklist": 1,
                      "usdt in from senders on the blocklist": 10, "receivers on the blocklist": 1,
                      "usdt out to receivers on the blocklist": 25}


def test_contract_reads_keep_the_window_of_the_snapshot() -> None:
    """ContractReads only passes its client, store and window on: a stored read is returned without a call."""
    stored = InMemory({"TC": reads(name="Stored"), "collector_TCol": {"type": "Contract"}})
    contract_reads = check.ContractReads(trongrid=None, details=stored, start_ms=1000, end_ms=9000)
    assert contract_reads.contract("TC")["name"] == "Stored"
    assert contract_reads.collector("TCol") == {"type": "Contract"}
