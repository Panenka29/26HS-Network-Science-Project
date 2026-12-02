"""The pieces of the summary of a trace from a start list (collect/reports/start_list.py), on hand-made rows: roles,
what the trail paid each address, what the start addresses received after THORChain paid them, the delays of the
payouts, and the lists it reads."""
from __future__ import annotations

from pathlib import Path

import pytest

from collect import config
from collect.cache import InMemory
from collect.reports import start_list as report

START, TRACED, EXIT, VAULT = "0x" + "a1" * 20, "0x" + "b2" * 20, "0x" + "c3" * 20, "0x" + "d4" * 20
OTHER_START = "0x" + "e5" * 20
USDT = "0xdac17f958d2ee523a2206206994597c13d831ec7"
ADDRESSES = {START: {"role": "traced", "exit_type": "", "label": ""},
             TRACED: {"role": "traced", "exit_type": "", "label": ""},
             EXIT: {"role": "exit", "exit_type": "busy", "label": ""},
             VAULT: {"role": "exit", "exit_type": "bridge", "label": "THORChain vault"}}


def test_role_with_the_type_of_an_exit() -> None:
    assert [report.role_of(ADDRESSES, address) for address in (TRACED, EXIT, "0xnone")] == ["traced", "exit", ""]
    assert [report.role_and_exit_type(ADDRESSES, address) for address in (TRACED, EXIT, "0xnone")] == ["traced",
                                                                                                       "exit:busy", ""]


def test_received_through_trail_counts_hop_1_and_later() -> None:
    transfers = [{"dst": TRACED, "usd": 10.0, "hop": 0}, {"dst": TRACED, "usd": 2.5, "hop": 1},
                 {"dst": TRACED, "usd": 4.0, "hop": 3}, {"dst": EXIT, "usd": 1.0, "hop": 2}]
    assert report.received_through_trail(transfers) == {TRACED: 6.5, EXIT: 1.0}


def test_transfers_are_read_with_usd_and_hop_as_numbers(tmp_path: Path) -> None:
    (tmp_path / "transfers.csv").write_text("src,dst,usd,hop\r\n0xa,0xb,12.5,0\r\n0xb,0xc,3,2\r\n")
    assert report.read_transfers(tmp_path / "transfers.csv") == [{"src": "0xa", "dst": "0xb", "usd": 12.5, "hop": 0},
                                                                 {"src": "0xb", "dst": "0xc", "usd": 3.0, "hop": 2}]


def test_elliptic_addresses_are_the_ethereum_lines_of_the_list(tmp_path: Path) -> None:
    (tmp_path / "list.csv").write_text(f"  {START.upper().replace('0X', '0x')} \nTRon111\n\n{EXIT}\n")
    assert report.elliptic_addresses(tmp_path / "list.csv") == {START, EXIT}
    assert report.elliptic_addresses(tmp_path / "no_such_list.csv") is None


def test_elliptic_list_without_an_ethereum_address_is_not_called_missing(tmp_path: Path,
                                                                         capsys: pytest.CaptureFixture[str]) -> None:
    (tmp_path / "list.csv").write_text("TRon111\nbc1qabc\n")
    for name, said in (("list.csv", "no Ethereum address in the file"), ("no_such_list.csv", "file not found")):
        report.print_elliptic(ADDRESSES, [], {}, report.elliptic_addresses(tmp_path / name), name, "until_x")
        assert capsys.readouterr().out == f"\nELLIPTIC'S LIST ({name}, 0 Ethereum addresses; {said})\n"


def test_inflow_of_start_addresses_after_their_first_thorchain_transfer() -> None:
    """Counted from the first THORChain transfer on, into the start address, at least MIN_USD_EDGE, ETH or a listed
    token; by the kind of sender."""
    first, day2, day3 = "2026-11-01T00:00:00.000000Z", "2026-11-02T00:00:00.000000Z", "2026-11-03T00:00:00.000000Z"
    starts = [{"address": START, "first_thorchain": first}, {"address": OTHER_START, "first_thorchain": ""}]
    rows = [{"src": VAULT, "dst": START, "token": "", "amount": 1.0, "timestamp": first},
            {"src": "0xrouter", "dst": START, "token": USDT, "amount": 100.0, "timestamp": day2},
            {"src": TRACED, "dst": START, "token": USDT, "amount": 50.0, "timestamp": day2},
            {"src": OTHER_START, "dst": START, "token": USDT, "amount": 20.0, "timestamp": day2},
            {"src": EXIT, "dst": START, "token": "", "amount": 2.0, "timestamp": day3},
            {"src": "0xelse", "dst": START, "token": USDT, "amount": 7.0, "timestamp": day3},
            {"src": "0xelse", "dst": START, "token": USDT, "amount": 9.0, "timestamp": "2026-10-31T00:00:00.000000Z"},
            {"src": "0xelse", "dst": START, "token": USDT, "amount": 0.5, "timestamp": day3},
            {"src": "0xelse", "dst": START, "token": "0xunlisted", "amount": 5.0, "timestamp": day3},
            {"src": START, "dst": "0xelse", "token": "", "amount": 3.0, "timestamp": day3}]
    transfers = InMemory({f"{START}_to": {"rows": rows},
                          f"{OTHER_START}_to": {"rows": [{**rows[0], "dst": OTHER_START}]}})
    tokens = {USDT: ("USDT", 1.0)}

    inflow = report.inflow_of_start_addresses(starts, ADDRESSES, tokens, {"0xrouter"}, transfers)

    assert inflow == {"THORChain": config.ETH_PRICE_USD + 100.0, "traced in this trail": 50.0, "a start address": 20.0,
                      "exit in this trail": 2 * config.ETH_PRICE_USD, "outside this trail": 7.0}


def test_payout_delays_give_the_median_of_an_even_count_as_the_mean_of_the_two_middle_values(
        capsys: pytest.CaptureFixture[str]) -> None:
    def link(tron_tx: str, minutes: int) -> dict:
        return {"tron_tx": tron_tx, "tron_time": "2026-11-01T10:00:00.000000Z", "tron_usd": "100", "tron_src": "TS1",
                "timestamp": f"2026-11-01T10:{minutes:02d}:00.000000Z"}

    report.print_payout_delays([link("t1", 10), link("t2", 1), link("t3", 4), link("t4", 2)])
    assert "delay after the Tron deposit min 1.0, median 3.0, max 10.0 minutes; 4 Tron deposits" in (
        capsys.readouterr().out)
    report.print_payout_delays([link("t1", 10), link("t2", 1), link("t3", 4)])
    assert "min 1.0, median 4.0, max 10.0 minutes; 3 Tron deposits" in capsys.readouterr().out
