"""A copy of the code and of the reference data in a temporary folder, runs of the scripts in it, and comparisons.

The scripts find their data next to their own files (data_collection/data/), so a step is never run in the code
folder itself: the code is copied into a temporary folder and the reference data into it as data/. Every file is a
real copy, because the scripts write caches and outputs into the folders they read.
"""
from __future__ import annotations

import csv
import difflib
import gzip
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Callable, Mapping
from pathlib import Path

CODE = Path(__file__).resolve().parents[1]
OFFLINE = Path(__file__).resolve().with_name("offline.py")
EXPECTED = Path(__file__).resolve().with_name("expected")
PYTHON = os.path.normpath(sys.executable)   # the scripts run with the interpreter of the tests

# Not part of the code: the data, local third-party files, the tests, a virtual environment, and what Python and
# pytest leave behind.
NOT_CODE = shutil.ignore_patterns("data", "external", "tests", ".venv", "venv", "__pycache__", ".pytest_cache")

# Fields of the json files that differ on every run by nature: times, durations and the counters of API calls,
# retries and answers. Comparisons leave them out wherever they occur.
RUN_RECORD_FIELDS = frozenset({
    "finished_at", "fetched_at", "built_at", "seconds",
    "api_calls", "api_retries", "api_calls_by_purpose", "api_answers_by_api",
    "blockscout_calls", "bitcoin_api_calls", "bitcoin_api_retries", "bitcoin_api_answers",
    "trongrid_calls", "trongrid_retries", "tron_calls", "tron_retries",
    "runs", "api_calls_all_runs",
})


# ---------- the copy ----------

def reference_data_folder(environment: Mapping[str, str]) -> Path | None:
    """The reference data that the environment variable REFERENCE_DATA names; None if it is not set."""
    value = environment.get("REFERENCE_DATA")
    return Path(value) if value else None


def copy_code(target: Path) -> Path:
    """Copy data_collection/ without data, tests and caches into `target`; returns the copied folder."""
    code = target / "data_collection"
    shutil.copytree(CODE, code, ignore=NOT_CODE)
    return code


def copy_data(reference: Path, code: Path) -> Path:
    """Copy the reference data into <code>/data and make the copy writable; returns the data folder."""
    data = code / "data"
    shutil.copytree(reference, data, copy_function=shutil.copyfile)
    make_writable(data)
    return data


def make_writable(folder: Path) -> None:
    """The reference data is read-only and copytree copies the flags of the folders."""
    for parent, _, files in os.walk(folder):
        os.chmod(parent, 0o755)
        for name in files:
            os.chmod(Path(parent) / name, 0o644)


def remove(folder: Path) -> None:
    if folder.exists():
        make_writable(folder)
        shutil.rmtree(folder)


def clear_snapshot(folder: Path) -> None:
    """Delete the files directly inside a snapshot folder; its cache/ stays."""
    for path in folder.iterdir():
        if path.is_file():
            path.unlink()


def use_freezes_of_14_day_window(data: Path) -> None:
    """The 14-day Binance snapshots were built when freezes.csv held the freezes of their window."""
    shutil.copyfile(data / "binance" / "freezes_until_2026-11-12T20.csv", data / "binance" / "freezes.csv")


# ---------- running a script ----------

def run(code: Path, script: str, *args: str) -> str:
    """Run `python <script> <args>` in the copied code folder with the network blocked; returns what it printed.
    Fails the test if the script does not end with exit code 0."""
    result = subprocess.run([PYTHON, str(OFFLINE), script, *args], cwd=code, capture_output=True,
                            text=True, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    if result.returncode != 0:
        raise AssertionError(f"{script} {' '.join(args)} ended with exit code {result.returncode}\n"
                             f"--- output (end) ---\n{result.stdout[-3000:]}\n--- errors (end) ---\n{result.stderr[-5000:]}")
    return result.stdout


def run_until_error(code: Path, script: str, *args: str) -> str:
    """Run a script as run() does, for a run that must stop with an error; returns the last line it wrote to stderr
    (the error). Fails the test if the script ends with exit code 0."""
    return run_until_stopped(code, script, *args)[1]


def run_until_stopped(code: Path, script: str, *args: str) -> tuple[str, str]:
    """As run_until_error, and returns what the script printed before it stopped: (printed, error)."""
    result = subprocess.run([PYTHON, str(OFFLINE), script, *args], cwd=code, capture_output=True,
                            text=True, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    if result.returncode == 0:
        raise AssertionError(f"{script} {' '.join(args)} did not stop\n--- output (end) ---\n{result.stdout[-3000:]}")
    return result.stdout, result.stderr.strip().splitlines()[-1]


def normalized(text: str, code: Path) -> str:
    """Printed text without the parts that depend on where the copy lies: the paths of the copy and of the folder
    around it (final_run.py names ../analysis/), and the interpreter's path."""
    for path, name in ((code.resolve(), "<code>"), (code, "<code>"),
                       (code.resolve().parent, "<code>/.."), (code.parent, "<code>/..")):
        text = text.replace(str(path), name)
    return text.replace(PYTHON, "<python>")


# ---------- comparisons ----------

def first_differences(produced: bytes, expected: bytes, produced_name: str, expected_name: str) -> str:
    """The first lines of a unified diff of two files' bytes."""
    diff = difflib.unified_diff(expected.decode(errors="replace").splitlines(keepends=True),
                                produced.decode(errors="replace").splitlines(keepends=True),
                                fromfile=expected_name, tofile=produced_name, n=1)
    shown = "".join(line for _, line in zip(range(40), diff))
    return shown or "(only line endings or bytes outside the lines differ)"


def assert_same_bytes(produced: Path, reference: Path) -> None:
    """Byte for byte; on a difference the message shows the first lines that differ."""
    made, wanted = produced.read_bytes(), reference.read_bytes()
    if made != wanted:
        raise AssertionError(f"{produced} differs from the reference ({len(made)} bytes, reference {len(wanted)})\n"
                             + first_differences(made, wanted, f"produced {produced.name}", f"reference {reference.name}"))


def without_run_record(value: object) -> object:
    """A parsed json value without the run-record fields, at any depth; key order stays."""
    if isinstance(value, dict):
        return {key: without_run_record(value) for key, value in value.items() if key not in RUN_RECORD_FIELDS}
    if isinstance(value, list):
        return [without_run_record(value) for value in value]
    return value


def indent_of(text: str) -> int | None:
    """The indentation json.dumps was called with: the spaces before the first key, None for one line."""
    lines = text.splitlines()
    if len(lines) < 2:
        return None
    return len(lines[1]) - len(lines[1].lstrip(" "))


def assert_same_json(produced: Path, reference: Path,
                     expected_changes: Callable[[dict], dict] | None = None) -> None:
    """The same keys in the same order, the same values and number formats, after the run-record fields are taken
    out; and the same layout (indentation, final line break). `expected_changes` edits the reference where the
    files the scripts write differ from it for a known reason."""
    produced_text, reference_text = produced.read_text(), reference.read_text()
    expected = json.loads(reference_text)
    if expected_changes:
        expected = expected_changes(expected)
    indent = indent_of(reference_text)
    assert indent_of(produced_text) == indent, f"{produced.name}: indentation differs from the reference"
    ending = "\n" if reference_text.endswith("\n") else ""
    assert produced_text == json.dumps(json.loads(produced_text), indent=indent) + ending, \
        f"{produced.name}: not written as json.dumps(..., indent={indent}) like the reference"
    made = json.dumps(without_run_record(json.loads(produced_text)), indent=1)
    wanted = json.dumps(without_run_record(expected), indent=1)
    if made != wanted:
        diff = difflib.unified_diff(wanted.splitlines(), made.splitlines(), "reference", "produced", n=2, lineterm="")
        raise AssertionError(f"{produced} differs from the reference:\n" + "\n".join(list(diff)[:60]))


def assert_same_folder(produced: Path, reference: Path,
                       json_changes: dict[str, Callable[[dict], dict]] | None = None) -> None:
    """Every file directly inside the reference folder: csv and graphml byte for byte, json as assert_same_json.
    The produced folder holds no other files."""
    json_changes = json_changes or {}
    names = sorted(path.name for path in reference.iterdir() if path.is_file())
    made = sorted(path.name for path in produced.iterdir() if path.is_file())
    assert made == names, f"files in {produced.name}: {made}, in the reference: {names}"
    for name in names:
        if name.endswith(".json"):
            assert_same_json(produced / name, reference / name, json_changes.get(name))
        else:
            assert_same_bytes(produced / name, reference / name)


def assert_matches_expected(text: str, name: str) -> None:
    """Compare printed text with tests/expected/<name> (gzip-compressed if the name ends with .gz)."""
    path = EXPECTED / name
    expected = gzip.decompress(path.read_bytes()).decode() if name.endswith(".gz") else path.read_text()
    if text == expected:
        return
    diff = difflib.unified_diff(expected.splitlines(), text.splitlines(), f"expected/{name}", "printed", n=2,
                                lineterm="")
    raise AssertionError(f"the printed text differs from expected/{name}:\n" + "\n".join(list(diff)[:80]))


def assert_file_matches_expected(produced: Path, name: str) -> None:
    """Compare a written file byte for byte with tests/expected/<name> (gzip-compressed if it ends with .gz)."""
    path = EXPECTED / name
    expected = gzip.decompress(path.read_bytes()) if name.endswith(".gz") else path.read_bytes()
    made = produced.read_bytes()
    if made != expected:
        raise AssertionError(f"{produced} differs from expected/{name}\n"
                             + first_differences(made, expected, f"produced {produced.name}", f"expected/{name}"))


def data_rows(path: Path) -> int:
    """Rows of a csv file without its header (quoted line breaks counted correctly)."""
    with open(path, newline="", encoding="utf-8") as file:
        return sum(1 for _ in csv.reader(file)) - 1


def assert_network_line(printed: str, snapshot: Path, suffix: str = "") -> None:
    """step3_build_network.py prints 'N = <nodes> addresses, L = <edges> edges' and final_run.py reads N and L
    from it: they must be the row counts of the node and edge files it wrote."""
    found = re.search(r"N = (\d+) addresses, L = (\d+) edges", printed)
    assert found, "step 3 printed no line 'N = ... addresses, L = ... edges'"
    nodes = data_rows(snapshot / f"network{suffix}_nodes.csv")
    edges = data_rows(snapshot / f"network{suffix}_edges.csv")
    assert (int(found.group(1)), int(found.group(2))) == (nodes, edges)


def assert_file_hash_matches_expected(produced: Path, name: str) -> None:
    """For a large written file: its sha256 must be the one in tests/expected/<name> (one line, hex)."""
    expected = (EXPECTED / name).read_text().split()[0]
    assert hashlib.sha256(produced.read_bytes()).hexdigest() == expected, \
        f"{produced.name} differs from the file whose sha256 is in expected/{name}"
