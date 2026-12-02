"""What a damaged cache file does in each script that reads it. One rule: a damaged file counts as missing only where
the script then downloads the entry again, and a printed line names the file; everywhere else, also where a stored
file is read as data (the THORChain vaults on Tron, the summary of a trace from addresses), it stops the run with a
message that names the file.

In a copy of the reference data, the stored downloads of one kind are replaced by damaged files: a file that is not
gzip (as one cut short by a run stopped while writing it), compressed data that does not decompress, or json cut
short. The script then runs with the network blocked. A script that counts the files as missing asks the API again and
stops at the blocked network (NetworkBlocked); a script that does not stops with the message "stored file <path> cannot
be read (<error>)". The files are put back after each run.
"""
from __future__ import annotations

import csv
import gzip
import json
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

import workspace as ws

NOT_GZIP = b"<html>cut short</html>"
_COMPRESSED = gzip.compress(json.dumps({"rows": list(range(300))}).encode(), mtime=0)
CORRUPT = _COMPRESSED[:10] + bytes(byte ^ 0xFF for byte in _COMPRESSED[10:30]) + _COMPRESSED[30:]
JSON_CUT_SHORT = b'{"name": "'

ETHEREUM_6_DAYS = "until_2026-11-04T20_fbi"
ETHEREUM_14_DAYS = "until_2026-11-12T20_fbi_theft_hops5"
TRON_14_DAYS = "tron_until_2026-11-12T20_hops7_cap2000"
BITCOIN_14_DAYS = "bitcoin_until_2026-11-12T20_fbi"
BITCOIN_FROM_SWAPS = "bitcoin_until_2026-11-12T20_tron_swaps_cap2000"
SWAP_PAYOUTS = "until_2026-11-12T20_tron_swaps_cap2000"

ASKED_AGAIN = "NetworkBlocked"


@pytest.fixture(scope="module")
def data_copy(tmp_path_factory: pytest.TempPathFactory, reference_data: Path) -> Iterator[Path]:
    """One copy of the code and the reference data for all runs of this module (each run puts its files back)."""
    code = ws.copy_code(tmp_path_factory.mktemp("damaged"))
    ws.copy_data(reference_data, code)
    ws.use_freezes_of_14_day_window(code / "data")
    yield code
    ws.remove(code)


@pytest.fixture(scope="module")
def linker_copy(tmp_path_factory: pytest.TempPathFactory, linker_reference_data: Path) -> Iterator[Path]:
    code = ws.copy_code(tmp_path_factory.mktemp("damaged_linkers"))
    ws.copy_data(linker_reference_data, code)
    yield code
    ws.remove(code)


@contextmanager
def damaged(paths: list[Path], content: bytes, removed: list[Path] = ()) -> Iterator[None]:
    """The files `paths` hold `content`, and the files `removed` are gone, until the block ends."""
    assert paths, "no stored download of this kind in the reference data"
    saved = {path: path.read_bytes() for path in [*paths, *removed]}
    for path in paths:
        path.write_bytes(content)
    for path in removed:
        path.unlink()
    try:
        yield
    finally:
        for path, data in saved.items():
            path.write_bytes(data)


@contextmanager
def placed(paths: list[Path], content: bytes) -> Iterator[None]:
    """The files `paths`, which do not exist, hold `content` until the block ends; the folders made for them go too."""
    assert paths and not any(path.exists() for path in paths)
    made = [folder for folder in paths[0].parents if not folder.exists()]      # the deepest first
    for path in paths:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    try:
        yield
    finally:
        for path in paths:
            path.unlink()
        for folder in made:
            folder.rmdir()


def cache_of(code: Path, case: str, folder: str) -> Path:
    return code / "data" / case / folder / "cache"


def stops_naming(error: str, paths: list[Path], reason: str) -> bool:
    """Whether the run stopped with the store's message, naming one of the damaged files and the error of reading it."""
    return (error.startswith("stored file ") and any(f"{path.name} cannot be read (" in error for path in paths)
            and reason in error)


def says_asked_again(printed: str, paths: list[Path]) -> bool:
    """Whether the run printed that one of the damaged files cannot be read and counts as missing."""
    return any(f"{path.name} cannot be read" in line and "downloaded again" in line
               for line in printed.splitlines() for path in paths)


# ---------- the tracers and the checks: a damaged file stops the run ----------

def test_ethereum_tracer_stops_on_a_damaged_download(data_copy: Path) -> None:
    cache = cache_of(data_copy, "binance", ETHEREUM_14_DAYS)
    command = ("step2_trace.py", "binance", "--days", "14", "--hops", "5", "--tag", "fbi_theft_hops5")
    downloads = sorted(cache.glob("*_sent.json.gz")) + sorted(cache.glob("*_from.json.gz"))
    with damaged(downloads, NOT_GZIP):
        assert stops_naming(ws.run_until_error(data_copy, *command), downloads, "BadGzipFile")
    with damaged([cache / "activity.json"], JSON_CUT_SHORT):
        assert stops_naming(ws.run_until_error(data_copy, *command), [cache / "activity.json"], "JSONDecodeError")


def test_tron_tracer_stops_on_a_damaged_download(data_copy: Path) -> None:
    cache = cache_of(data_copy, "binance", TRON_14_DAYS)
    command = ("step2_trace_tron.py", "binance", "--days", "14", "--hops", "7", "--cap", "2000", "--tag", "hops7_cap2000")
    downloads = sorted(cache.glob("*_from.json.gz")) + sorted(cache.glob("*_to.json.gz"))
    with damaged(downloads, NOT_GZIP):
        assert stops_naming(ws.run_until_error(data_copy, *command), downloads, "BadGzipFile")
    with damaged([cache / "contracts.json"], JSON_CUT_SHORT):
        assert stops_naming(ws.run_until_error(data_copy, *command), [cache / "contracts.json"], "JSONDecodeError")


def test_tron_tracer_stops_on_a_damaged_tron_deposit_of_a_thorchain_payout(data_copy: Path) -> None:
    """The THORChain vaults on Tron come partly from the Tron deposits stored next to each thorchain_into_eth.csv
    (read as data, never downloaded by the tracer): a damaged one stops the run before the trace."""
    snapshot = data_copy / "data" / "binance" / ETHEREUM_6_DAYS
    with open(snapshot / "thorchain_into_eth.csv", newline="") as file:
        hashes = [row["deposit_hash"] for row in csv.DictReader(file) if row["deposit_chain"] == "tron"]
    deposits = [snapshot / "cache" / "thorchain_into_eth" / "tron" / f"{hashes[0]}.json.gz"]
    with placed(deposits, NOT_GZIP):
        assert stops_naming(ws.run_until_error(data_copy, "step2_trace_tron.py", "binance", "--days", "14", "--hops",
                                               "7", "--cap", "2000", "--tag", "hops7_cap2000"),
                            deposits, "BadGzipFile")


def test_bitcoin_tracer_stops_on_a_damaged_download(data_copy: Path) -> None:
    cache = cache_of(data_copy, "binance", BITCOIN_14_DAYS)
    command = ("step2_trace_bitcoin.py", "binance", "--days", "14", "--tag", "fbi")
    downloads = sorted((cache / "history").glob("*.json.gz"))
    with damaged(downloads, NOT_GZIP):
        assert stops_naming(ws.run_until_error(data_copy, *command), downloads, "BadGzipFile")
    with damaged([cache / "address_info.json"], JSON_CUT_SHORT):
        assert stops_naming(ws.run_until_error(data_copy, *command), [cache / "address_info.json"], "JSONDecodeError")


def test_bitcoin_tracer_stops_on_a_damaged_payout_stored_by_the_linker(data_copy: Path) -> None:
    payouts = sorted((cache_of(data_copy, "binance", TRON_14_DAYS) / "thorchain" / "btc_tx").glob("*.json.gz"))
    own = cache_of(data_copy, "binance", BITCOIN_FROM_SWAPS) / "tx"
    copies = [own / path.name for path in payouts if (own / path.name).exists()]
    with damaged(payouts, NOT_GZIP, removed=copies):
        assert stops_naming(ws.run_until_error(
            data_copy, "step2_trace_bitcoin.py", "binance", "--days", "14", "--start-from",
            f"{TRON_14_DAYS}/tron_to_bitcoin_payouts.csv", "--tag", "tron_swaps_cap2000"), payouts, "BadGzipFile")


def test_trace_back_on_tron_stops_on_a_damaged_download(linker_copy: Path) -> None:
    cache = cache_of(linker_copy, "binance", ETHEREUM_6_DAYS) / "tron_back"
    downloads = sorted(cache.glob("*.json.gz"))
    with damaged(downloads, NOT_GZIP):
        assert stops_naming(ws.run_until_error(linker_copy, "trace_tron_back.py", "binance", "--snapshot",
                                               ETHEREUM_6_DAYS, "--steps", "4"), downloads, "BadGzipFile")


@pytest.mark.parametrize("content", [NOT_GZIP, CORRUPT], ids=["not gzip", "corrupt data"])
def test_trace_back_on_tron_stops_on_a_damaged_deposit_that_names_a_vault(linker_copy: Path, content: bytes) -> None:
    """The THORChain vaults on Tron come from the stored Tron deposits, read as data: a damaged deposit stops the run
    (one step back, from stored downloads; with --limit it would write nothing)."""
    deposits = sorted((cache_of(linker_copy, "binance", ETHEREUM_6_DAYS) / "thorchain_into_eth" / "tron")
                      .glob("*.json.gz"))
    reason = "BadGzipFile" if content == NOT_GZIP else "zlib.error"
    with damaged(deposits, content):
        assert stops_naming(ws.run_until_error(linker_copy, "trace_tron_back.py", "binance", "--snapshot",
                                               ETHEREUM_6_DAYS, "--limit", "1", "--steps", "1"), deposits, reason)


def test_contract_check_stops_on_a_damaged_read(data_copy: Path) -> None:
    reads = sorted((cache_of(data_copy, "binance", TRON_14_DAYS) / "contract_details").glob("*.json"))
    with damaged(reads, JSON_CUT_SHORT):
        assert stops_naming(ws.run_until_error(data_copy, "check_tron_contracts.py", "binance", "--snapshot",
                                               TRON_14_DAYS), reads, "JSONDecodeError")


def test_recoveries_stop_on_a_damaged_download_of_step_2(data_copy: Path) -> None:
    downloads = sorted(cache_of(data_copy, "binance", ETHEREUM_14_DAYS).glob("*_from.json.gz"))
    with damaged(downloads, NOT_GZIP):
        assert stops_naming(ws.run_until_error(data_copy, "find_recoveries.py", "binance", "--snapshot",
                                               ETHEREUM_14_DAYS, "--max-calls", "0", "--pages", "0"),
                            downloads, "BadGzipFile")


# ---------- the linkers: a damaged file counts as missing, and is downloaded again ----------

@pytest.mark.parametrize("content", [NOT_GZIP, CORRUPT], ids=["not gzip", "corrupt data"])
def test_linker_asks_again_for_a_damaged_download(linker_copy: Path, content: bytes) -> None:
    downloads = sorted((cache_of(linker_copy, "bybit", "until_2025-03-23T14") / "thorchain" / "eth").glob("*.json.gz"))
    with damaged(downloads, content):
        printed, error = ws.run_until_stopped(linker_copy, "link_thorchain.py", "bybit", "--snapshot",
                                              "until_2025-03-23T14")
    assert ASKED_AGAIN in error and says_asked_again(printed, downloads)


@pytest.mark.parametrize("content", [NOT_GZIP, CORRUPT], ids=["not gzip", "corrupt data"])
def test_payouts_into_ethereum_ask_again_for_a_damaged_download(linker_copy: Path, content: bytes) -> None:
    calls = sorted((cache_of(linker_copy, "binance", ETHEREUM_6_DAYS) / "thorchain_into_eth" / "tx").glob("*.json.gz"))
    with damaged(calls, content):
        printed, error = ws.run_until_stopped(linker_copy, "link_thorchain_into_eth.py", "binance", "--snapshot",
                                              ETHEREUM_6_DAYS)
    assert ASKED_AGAIN in error and says_asked_again(printed, calls)


# ---------- the summary of a trace from addresses: both rules ----------

def test_summary_of_a_trace_from_addresses(data_copy: Path) -> None:
    """The summary reads the downloads of the start addresses' transfers as data: a damaged one stops it. A damaged memo
    of a deposit is downloaded again."""
    cache = cache_of(data_copy, "binance", SWAP_PAYOUTS)
    command = ("trace_from_addresses.py", "binance", "--days", "14", "--tag", "tron_swaps_cap2000", "--memos",
               f"{TRON_14_DAYS}/bridge_memos.csv", "--not-in", ETHEREUM_14_DAYS, "--summary")
    downloads = sorted(cache.glob("*_to.json.gz"))
    with damaged(downloads, NOT_GZIP):
        assert stops_naming(ws.run_until_error(data_copy, *command), downloads, "BadGzipFile")
    memos = sorted((cache / "thorchain_out" / "deposit").glob("*.json.gz"))
    with damaged(memos, NOT_GZIP):
        printed, error = ws.run_until_stopped(data_copy, *command)
    assert ASKED_AGAIN in error and says_asked_again(printed, memos)
