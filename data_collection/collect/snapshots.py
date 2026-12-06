"""What the folder of a case holds besides the files of one snapshot: the time window of the case, its seeds, the
snapshot a script takes when none is named, and the THORChain vaults that the linkers found in the snapshots.

A snapshot folder is named <prefix>_<end of the window>[_<tag>], for example until_2026-11-12T20_fbi_theft (Ethereum),
tron_until_... or bitcoin_until_...

Reads the settings of the cases, seeds.csv and the thorchain_vaults.csv files of the snapshots; writes nothing. Used
by the tracers, step 3 and every script that takes the newest snapshot when none is named.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from collect import config
from collect.csv_files import read_csv
from collect.domain import ROLE_OF_SEED


def window(case: str, days: float | None = None) -> tuple[datetime, datetime]:
    """(start, end) of a case as datetimes in UTC. `days` overrides the length from config."""
    settings = config.CASES[case]
    start = datetime.fromisoformat(settings["start"].replace("Z", "+00:00"))
    return start, start + timedelta(days=days or settings["days"])


def window_until_now(case: str, days: float | None, now: datetime) -> tuple[datetime, datetime, bool]:
    """(start, end, preview) of the window of a case as a trace uses it (`days` overrides its length). A window that
    has not ended at `now` ends at the start of the current hour instead, and its snapshot is a preview: incomplete,
    and changed by a later run."""
    start, end = window(case, days)
    now = now.replace(minute=0, second=0, microsecond=0)
    preview = end > now
    if preview:
        end = now
    return start, end, preview


def seed_files_used(code: Path, case: str) -> list[str]:
    """The seed files of a case that exist now in the code folder, i.e. the ones step 1 merged."""
    return [file for file in config.CASES[case]["seed_files"] if (code / file).exists()]


@dataclass(frozen=True, slots=True)
class Seeds:
    """The seeds of one chain in seeds.csv."""
    roles: dict[str, str]       # address -> its role in a trace (seed, attacker_contract, victim or excluded)
    sources: dict[str, str]     # address -> the seed files that name it (column source)


def read_seeds(path: Path, chain: str) -> Seeds:
    """The seeds of `chain` in a seeds.csv, in the order of its rows; a seed whose role has no role in a trace
    (domain.ROLE_OF_SEED) is left out."""
    roles, sources = {}, {}
    for seed in read_csv(path):
        if seed["chain"] == chain and seed["role"] in ROLE_OF_SEED:
            roles[seed["address"]] = ROLE_OF_SEED[seed["role"]]
            sources[seed["address"]] = seed["source"]
    return Seeds(roles, sources)


def newest_snapshot(case_folder: Path, prefix: str = "until", need: str = "addresses.csv") -> Path | None:
    """The folder a script uses when no snapshot is named: among <case_folder>/<prefix>_<end>[_<tag>] folders that
    hold `need`, the newest by end whose tag is config.MAIN_SNAPSHOT_TAGS[prefix]; if none has that tag, the newest of
    all. None if there is no such folder."""
    folders = [folder for folder in case_folder.glob(f"{prefix}_*") if (folder / need).exists()]
    if not folders:
        return None
    rest = lambda folder: folder.name[len(prefix) + 1:]
    end_of = lambda folder: rest(folder)[:13]
    tag_of = lambda folder: rest(folder)[14:]
    main = [folder for folder in folders if tag_of(folder) == config.MAIN_SNAPSHOT_TAGS.get(prefix)]
    return sorted(main or folders, key=lambda folder: (end_of(folder), folder.name))[-1]


def load_vaults(data: Path) -> set[str]:
    """THORChain vault addresses that link_thorchain.py found in any snapshot of any case in the data folder (its
    thorchain_vaults.csv files)."""
    vaults = set()
    for path in sorted(data.glob("*/until_*/thorchain_vaults.csv")):
        vaults.update(row["vault"].lower() for row in read_csv(path))
    return vaults
