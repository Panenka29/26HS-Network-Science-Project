"""Reading and writing csv files with the csv module.

A file written here ends its lines with CRLF. The network files of steps 3 and 4, the THORChain link tables and
tron_inflow.csv are written by pandas instead (LF line endings, pandas' number formats), and each file keeps its
writer.

The steps write their csv files with write_csv (a whole file) or append_csv (a log that grows). Two use the csv
module directly, with the same line endings: step 0 (the FBI's seed file) and the holdings log of Ethereum and Bitcoin,
which is written row by row while its run lasts.
"""
from __future__ import annotations

import csv
from collections.abc import Iterable
from pathlib import Path


def read_csv(path: Path) -> list[dict[str, str]]:
    """The rows of a csv file with a header, as dictionaries of text."""
    with open(path, newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def write_csv(path: Path, rows: Iterable[dict], fields: list[str]) -> None:
    """Writes the rows under the header `fields`, in that column order (other keys are left out); makes the folder
    if it does not exist."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def append_csv(path: Path, rows: Iterable[dict], fields: list[str]) -> None:
    """Adds the rows at the end of a log file, in the column order `fields`; a file that does not exist yet starts
    with the header."""
    new_file = not path.exists()
    with open(path, "a", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        if new_file:
            writer.writeheader()
        writer.writerows(rows)
