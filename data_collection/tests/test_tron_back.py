"""The walk back on Tron from the depositors of the swaps (collect/trace/tron_back.py, trace_tron_back.py): the class
of a sender, what one step keeps, which senders the next step reads, and the walk over several steps. The downloads
come from an in-memory store filled by hand; no TronGrid answer is prepared."""
from __future__ import annotations

import pandas as pd

from collect import config
from collect.api.trongrid import TronGrid
from collect.cache import InMemory
from collect.domain import ms_to_iso
from collect.trace.tron_back import Senders, StepsBack

SENDERS = Senders(tron_seeds={"TSeed"}, tron_victims={"TVictim"}, vaults={"TVault"}, depositors={"TDep1", "TDep2"})


def received(asset: str, amount: float, ms: int, sender: str, tx: str) -> dict:
    """A transfer in as inflow() stores it."""
    return {"tx_hash": tx, "ms": ms, "sender": sender, "asset": asset, "amount": amount}


def row(level: int, depositor: str, sender: str, sender_class: str, asset: str, amount: float, ms: int) -> dict:
    """A row of tron_inflow.csv."""
    return {"level": level, "depositor": depositor, "tx_hash": f"{sender}-{depositor}-{ms}", "timestamp": ms_to_iso(ms),
            "sender": sender, "sender_class": sender_class, "asset": asset, "amount": amount}


def test_the_class_of_a_sender_in_the_order_of_the_groups() -> None:
    known = {"TKnown", "TDep1"}
    assert [SENDERS.class_of(sender, known) for sender in ("TSeed", "TVictim", "TVault", "TDep1", "TKnown",
                                                           "TOther")] == [
        "tron_seed", "tron_victim", "thorchain_vault", "depositor", "sender", "other"]


def test_a_step_keeps_what_each_address_received_up_to_its_own_time(trongrid: TronGrid) -> None:
    store = InMemory({"TDep1_9000": {"complete": True, "rows": [
                          received("TRX", 5.0, 2000, "TSeed", "a"),
                          received("USDT", config.TRON_MIN_AMOUNT / 2, 3000, "TOther", "b"),   # dust
                          received("USDT", 7.0, 9001, "TOther", "c")]},                         # after its time
                      "TDep2_8000": {"complete": False, "rows": [received("TRX", 1.0, 4000, "TKnown", "d")]}})
    steps = StepsBack(trongrid, store, 1000, SENDERS)

    steps.step(2, ["TDep1", "TDep2"], {"TDep1": 9000, "TDep2": 8000}, {"TKnown"})

    assert steps.rows == [
        {"level": 2, "depositor": "TDep1", "tx_hash": "a", "timestamp": "1970-01-01T00:00:02.000000Z",
         "sender": "TSeed", "sender_class": "tron_seed", "asset": "TRX", "amount": 5.0},
        {"level": 2, "depositor": "TDep2", "tx_hash": "d", "timestamp": "1970-01-01T00:00:04.000000Z",
         "sender": "TKnown", "sender_class": "sender", "asset": "TRX", "amount": 1.0}]
    assert steps.incomplete == ["TDep2"]


def test_the_next_step_reads_the_other_senders_and_from_step_3_only_large_ones_into_private_receivers(
        trongrid: TronGrid) -> None:
    steps = StepsBack(trongrid, InMemory(), 1000, SENDERS)
    busy = [row(2, "TBusyReceiver", f"TMany{i:02d}", "other", "TRX", 2e6, 5000) for i in range(config.TRON_MAX_SENDERS + 1)]
    steps.rows = [row(1, "TDep1", "TA", "other", "TRX", 1.0, 3000), row(1, "TDep1", "TA", "other", "TRX", 1.0, 6000),
                  row(1, "TDep2", "TB", "other", "USDT", 1.0, 4000), row(1, "TDep2", "TSeed", "tron_seed", "TRX", 1.0, 5000),
                  row(1, "TDep2", "TDone", "other", "TRX", 1.0, 5000),
                  row(2, "TPrivate", "TBig", "other", "TRX", config.TRON_MIN_EXPAND_TRX, 7000),
                  row(2, "TPrivate", "TSmall", "other", "TRX", config.TRON_MIN_EXPAND_TRX - 1, 7000),
                  row(2, "TPrivate", "TUsdt", "other", "USDT", config.TRON_MIN_EXPAND_USDT / 2, 7000),
                  row(2, "TPrivate", "TUsdt", "other", "USDT", config.TRON_MIN_EXPAND_USDT / 2, 8000)] + busy

    assert steps.next_targets(2, {"TDone"}) == {"TA": 6000, "TB": 4000}
    assert steps.next_targets(3, set()) == {"TBig": 7000, "TUsdt": 8000}


def test_the_walk_goes_back_step_by_step_until_no_sender_is_left(trongrid: TronGrid) -> None:
    store = InMemory({"TDep1_9000": {"complete": True, "rows": [received("TRX", 5.0, 3000, "TOther", "a")]},
                      "TOther_3000": {"complete": True, "rows": [received("TRX", 2.0, 2500, "TSeed", "b")]}})
    steps = StepsBack(trongrid, store, 1000, SENDERS)

    second_step = steps.walk(["TDep1"], pd.Series({"TDep1": "1970-01-01T00:00:09.000000Z"}), 4)

    assert second_step == {"TOther": 3000}
    assert [(row["level"], row["depositor"], row["sender"], row["sender_class"]) for row in steps.rows] == [
        (1, "TDep1", "TOther", "other"), (2, "TOther", "TSeed", "tron_seed")]
