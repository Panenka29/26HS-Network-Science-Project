"""Shared setup of the tests: the code folder on the import path, no network, the reference data and copies of it.

Replay tests need the reference data: a read-only folder laid out like data_collection/data/, named by the
environment variable REFERENCE_DATA. Without it they are skipped.
"""
from __future__ import annotations

import os
import shutil
import socket
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

TESTS = Path(__file__).resolve().parent
sys.path[:0] = [str(TESTS.parent), str(TESTS)]

import fakes  # noqa: E402  (needs the paths above)
import workspace  # noqa: E402
from collect.api.bitcoin import BitcoinApis  # noqa: E402
from collect.api.blockscout import Blockscout  # noqa: E402
from collect.api.transport import Transport  # noqa: E402
from collect.api.trongrid import TronGrid  # noqa: E402
from collect.folders import Folders  # noqa: E402
from offline import refuse  # noqa: E402


@pytest.fixture(autouse=True)
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every test runs without network: a connection attempt raises offline.NetworkBlocked."""
    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)


@pytest.fixture(scope="session")
def reference_data() -> Path:
    path = workspace.reference_data_folder(os.environ)
    if path is None:
        pytest.skip("REFERENCE_DATA is not set: the replay tests need the reference data")
    if not (path / "binance").is_dir() or not (path / "bybit").is_dir():
        pytest.fail(f"REFERENCE_DATA={path} does not look like the reference data (no binance/ and bybit/)")
    return path


@pytest.fixture(scope="session")
def linker_reference_data(reference_data: Path) -> Path:
    """The reference data of the THORChain linkers and of the Tron trace back: data_linkers/ next to the reference
    data, a data folder of its own laid out like it. It replaces the reference data in a copy, never joins it."""
    path = reference_data.parent / "data_linkers"
    if not path.is_dir():
        pytest.skip(f"no {path.name}/ next to the reference data")
    return path


@pytest.fixture
def code_copy(tmp_path: Path) -> Iterator[Path]:
    """A copy of the code without data, in a temporary folder; removed after the test."""
    code = workspace.copy_code(tmp_path)
    yield code
    workspace.remove(code)


@pytest.fixture
def replay_copy(code_copy: Path, reference_data: Path) -> Path:
    """A copy of the code with a writable copy of the whole reference data as its data/ folder."""
    workspace.copy_data(reference_data, code_copy)
    return code_copy


@pytest.fixture
def linker_replay_copy(code_copy: Path, linker_reference_data: Path) -> Path:
    """A copy of the code with a writable copy of the linkers' reference data as its data/ folder."""
    workspace.copy_data(linker_reference_data, code_copy)
    return code_copy


# ---------- in-process tests of the code that reads the APIs ----------

@pytest.fixture
def answers() -> fakes.Answers:
    """Hand-made answers for Blockscout, the Bitcoin APIs and TronGrid, given by a fake transport adapter."""
    return fakes.Answers()


@pytest.fixture
def waits() -> list[float]:
    """The waits of the clients of a test (retries and extra pauses), recorded instead of slept."""
    return []


def fake_transport(answers: fakes.Answers, waits: list[float]) -> Transport:
    """A transport on the hand-made answers, without a pause between calls, that records its waits."""
    return Transport(0, answers.session(), sleep=waits.append)


@pytest.fixture
def blockscout(answers: fakes.Answers, waits: list[float], monkeypatch: pytest.MonkeyPatch) -> Blockscout:
    """A Blockscout client on the hand-made answers, without a personal key, with fresh counters."""
    monkeypatch.delenv("BLOCKSCOUT_API_KEY", raising=False)
    return Blockscout(fake_transport(answers, waits))


@pytest.fixture
def bitcoin(answers: fakes.Answers, waits: list[float]) -> BitcoinApis:
    """A client of the Bitcoin APIs on the hand-made answers, with fresh counters."""
    return BitcoinApis(fake_transport(answers, waits))


@pytest.fixture
def trongrid(answers: fakes.Answers, waits: list[float]) -> TronGrid:
    """A TronGrid client on the hand-made answers, with fresh counters."""
    return TronGrid(fake_transport(answers, waits))


SEEDS = """address,chain,role,source,evidence_tx,note
0xa000000000000000000000000000000000000001,ethereum,attacker,fbi_alert_2026-10-31,,
0xa000000000000000000000000000000000000002,ethereum,attacker,public_report,,
0xb000000000000000000000000000000000000001,ethereum,victim,public_report,,
0xe000000000000000000000000000000000000001,ethereum,exclude,public_report,,
TSeedTron1111111111111111111111111,tron,attacker,public_report,,
TVictimTron111111111111111111111111,tron,victim,public_report,,
bc1qseedbitcoin0000000000000000000000000000,bitcoin,attacker,fbi_alert_2026-10-31,,
"""


@pytest.fixture
def small_data(tmp_path: Path) -> Path:
    """A hand-made data folder, <tmp>/data/: labels of one exchange per chain and the seeds of the case binance. Next
    to it, as in the code folder, a copy of tokens.csv."""
    data = tmp_path / "data"
    (data / "labels").mkdir(parents=True)
    (data / "labels" / "exchanges.csv").write_text(
        "address,exchange,wallet\n0xc000000000000000000000000000000000000001,Binance,Binance 14\n")
    (data / "labels" / "tron_exchanges.csv").write_text("address,exchange,wallet\nTExchangeTron11111111111111111111,OKX,Hot Wallet\n")
    (data / "binance").mkdir()
    (data / "binance" / "seeds.csv").write_text(SEEDS)
    shutil.copyfile(workspace.CODE / "tokens.csv", tmp_path / "tokens.csv")
    return data


@pytest.fixture
def small_folders(small_data: Path) -> Folders:
    """The folders of the code as the package sees them, on the hand-made data: the temporary folder as the code
    folder (tokens.csv, seeds/) and small_data as its data folder."""
    return Folders(code=small_data.parent, data=small_data)
