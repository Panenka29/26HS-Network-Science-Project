"""The folders of the code and of a case (collect/folders.py, collect/snapshots.py): the window of a case (cut at the
current hour while it lasts), its seeds,
the seed files step 1 merged, the snapshot a script takes when none is named, and the THORChain vaults found in the
snapshots. Hand-made folders in a temporary folder."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import workspace as ws
from collect.folders import Folders
from collect.snapshots import (load_vaults, newest_snapshot, read_seeds, seed_files_used, window,
                              window_until_now)

UTC = timezone.utc


def test_the_scripts_work_in_the_folder_of_the_code() -> None:
    folders = Folders.of_code()
    assert folders.code.resolve() == ws.CODE and folders.data == folders.code / "data"
    assert (folders.case("bybit"), folders.labels) == (folders.data / "bybit", folders.data / "labels")
    assert (folders.seeds, folders.tokens) == (folders.code / "seeds", folders.code / "tokens.csv")


def test_window_of_a_case() -> None:
    assert window("binance", 14) == (datetime(2026, 10, 29, 20, tzinfo=UTC), datetime(2026, 11, 12, 20, tzinfo=UTC))
    assert window("bybit") == (datetime(2025, 2, 21, 14, tzinfo=UTC), datetime(2025, 3, 23, 14, tzinfo=UTC))


def test_a_window_that_has_not_ended_ends_at_the_current_hour_as_a_preview() -> None:
    start, end = window("binance", 14)
    assert window_until_now("binance", 14, datetime(2026, 12, 1, 9, 30, tzinfo=UTC)) == (start, end, False)
    assert window_until_now("binance", 14, end) == (start, end, False)
    assert window_until_now("binance", 14, datetime(2026, 11, 3, 7, 59, 59, 999, tzinfo=UTC)) == (
        start, datetime(2026, 11, 3, 7, tzinfo=UTC), True)


def test_seeds_of_one_chain_with_their_role_in_a_trace(small_data: Path) -> None:
    seeds = read_seeds(small_data / "binance" / "seeds.csv", "ethereum")
    assert seeds.roles == {"0xa000000000000000000000000000000000000001": "seed",
                           "0xa000000000000000000000000000000000000002": "seed",
                           "0xb000000000000000000000000000000000000001": "victim",
                           "0xe000000000000000000000000000000000000001": "excluded"}
    assert seeds.sources["0xa000000000000000000000000000000000000001"] == "fbi_alert_2026-10-31"
    assert read_seeds(small_data / "binance" / "seeds.csv", "tron").roles == {
        "TSeedTron1111111111111111111111111": "seed", "TVictimTron111111111111111111111111": "victim"}


def test_seed_files_used_are_those_in_the_code_folder(tmp_path: Path) -> None:
    (tmp_path / "seeds").mkdir()
    (tmp_path / "seeds" / "binance_public_reports.csv").write_text("address\n")
    assert seed_files_used(tmp_path, "binance") == ["seeds/binance_public_reports.csv"]
    assert seed_files_used(tmp_path, "bybit") == []


def make_snapshots(case: Path, names: dict[str, str | None]) -> None:
    """Snapshot folders with the file named for each (None: an empty folder)."""
    for name, file in names.items():
        (case / name).mkdir(parents=True)
        if file:
            (case / name / file).write_text("address\n")


def test_newest_snapshot_with_the_main_tag(tmp_path: Path) -> None:
    make_snapshots(tmp_path, {"until_2026-11-04T20_fbi_theft": "addresses.csv",
                              "until_2026-11-12T20_fbi_theft": "addresses.csv",
                              "until_2026-11-28T20_hops20": "addresses.csv",
                              "until_2026-11-29T20_fbi_theft": None,
                              "tron_until_2026-11-12T20": "transfers.csv",
                              "tron_until_2026-11-12T20_hops7": "transfers.csv",
                              "bitcoin_until_2026-11-04T20_x": "addresses.csv",
                              "bitcoin_until_2026-11-12T20_y": "addresses.csv"})
    assert newest_snapshot(tmp_path).name == "until_2026-11-12T20_fbi_theft"
    assert newest_snapshot(tmp_path, "tron_until", need="transfers.csv").name == "tron_until_2026-11-12T20"
    assert newest_snapshot(tmp_path, "bitcoin_until").name == "bitcoin_until_2026-11-12T20_y"   # none has the tag
    assert newest_snapshot(tmp_path, "tron_until") is None


def test_vaults_of_every_case_and_snapshot(tmp_path: Path) -> None:
    for folder, vaults in (("binance/until_2026-11-12T20_fbi_theft", ["0xAA01", "0xaa02"]),
                           ("bybit/until_2025-03-23T14", ["0xbb01"]),
                           ("bybit/bitcoin_until_2025-03-23T14", ["0xcc01"])):
        (tmp_path / folder).mkdir(parents=True)
        (tmp_path / folder / "thorchain_vaults.csv").write_text("vault\n" + "\n".join(vaults) + "\n")
    assert load_vaults(tmp_path) == {"0xaa01", "0xaa02", "0xbb01"}
