"""final_run.py run for real on a copy of the reference data: the 14-day window with a suffix, every step that the
reference caches answer without the network, each step started as a process of its own as final_run.py does.

Every Python process of the run has the network blocked (tests/blocked_network/ on its PYTHONPATH). Two commands
that final_run.py calls are replaced by stand-ins first on the PATH of the run, and both record how they were called:
git, which answers rev-parse with a fixed commit, and pgrep, which finds no other TronGrid job.

The caches of the reference snapshots are put into the folders that the run with the suffix writes (as a copied cache,
which final_run.py resumes); the trace from the swap payout addresses copies its cache from the reference snapshot
(--swap-cache-from). Three runs: steps 2 to 7; step 8, which stops at find_recoveries.py because that script needs
Blockscout; steps 9 to 13 (10, 11 and 13 are skipped with a suffix). Step 1 asks Blockscout for the freezes and is not
run.

The log is compared with tests/expected/final_run_log_days14.txt, recorded with the same commands on the reference
data: times and durations are replaced by <time> and <n>, the paths of the interpreter, the copy and the tests by
<python>, <code> and <tests>, and the line of the tests' own offline.py by <n>.
"""
from __future__ import annotations

import os
import re
import shlex
import shutil
import subprocess
from pathlib import Path

import workspace as ws

TESTS = Path(__file__).resolve().parent
SUFFIX = "offline"
E14 = "2026-11-12T20"
SWAPS_14_DAYS = "until_2026-11-12T20_tron_swaps_cap2000"
COMMAND = ["final_run.py", "--days", "14", "--suffix", SUFFIX, "--swap-cache-from", SWAPS_14_DAYS]
RUNS = [("2", "7"), ("8", "8"), ("9", "13")]
# the folders of the run that start with the cache of a reference snapshot -> that snapshot
REFERENCE_CACHES = {
    f"until_{E14}_fbi_theft_{SUFFIX}": "until_2026-11-12T20_fbi_theft_hops5",
    f"tron_until_{E14}_hops7_cap2000_{SUFFIX}": "tron_until_2026-11-12T20_hops7_cap2000",
    f"bitcoin_until_{E14}_fbi_{SUFFIX}": "bitcoin_until_2026-11-12T20_fbi",
    f"bitcoin_until_{E14}_tron_swaps_{SUFFIX}": "bitcoin_until_2026-11-12T20_tron_swaps_cap2000",
}
# the folders of the run whose network is the reference snapshot's network -> that snapshot
SAME_NETWORK = {**REFERENCE_CACHES, f"until_{E14}_tron_swaps_{SUFFIX}": SWAPS_14_DAYS}
TRONGRID_JOBS = ("-f python.*(step2_trace_tron|check_blocklist_additions|check_swap_loose_ends|check_tron_contracts|"
                 "watch_holdings_tron|tron_refund)")


def stand_in_commands(folder: Path) -> Path:
    """A folder with the stand-ins for git and pgrep; each appends its arguments to calls_<name>.txt there."""
    folder.mkdir()
    for name, answer in (("git", "echo 0000000"), ("pgrep", "exit 1")):
        script = folder / name
        script.write_text(f'#!/bin/sh\necho "$*" >> {shlex.quote(str(folder / f"calls_{name}.txt"))}\n{answer}\n')
        script.chmod(0o755)
    return folder


def calls_of(folder: Path, name: str) -> list[str]:
    path = folder / f"calls_{name}.txt"
    return path.read_text().splitlines() if path.exists() else []


def put_reference_caches(case: Path) -> None:
    for folder, reference in REFERENCE_CACHES.items():
        (case / folder).mkdir()
        shutil.copytree(case / reference / "cache", case / folder / "cache")


def normalized_log(text: str, code: Path) -> str:
    text = ws.normalized(text, code).replace(str(TESTS), "<tests>")
    text = re.sub(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ  ", "<time>  ", text, flags=re.MULTILINE)
    text = re.sub(r"\b(in|after) \d+ s\b", r"\1 <n> s", text)
    return re.sub(r"line \d+, in refuse", "line <n>, in refuse", text)


def real_runs(code: Path, commands: Path) -> tuple[list[int], Path]:
    """The three runs in the copy `code` (with the reference data); their exit codes and the folder of the case."""
    case = code / "data" / "binance"
    ws.use_freezes_of_14_day_window(code / "data")
    put_reference_caches(case)
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": str(TESTS / "blocked_network"),
           "PATH": f"{commands}{os.pathsep}{os.environ['PATH']}"}
    codes = []
    for first, last in RUNS:
        result = subprocess.run([ws.PYTHON, *COMMAND, "--from-step", first, "--to-step", last], cwd=code,
                                capture_output=True, text=True, env=env)
        codes.append(result.returncode)
    return codes, case


def test_final_run_on_the_14_day_reference_caches(replay_copy: Path, reference_data: Path, tmp_path: Path) -> None:
    commands = stand_in_commands(tmp_path / "commands")

    codes, case = real_runs(replay_copy, commands)

    log = (case / f"final_run_{E14}_{SUFFIX}.log").read_text()
    output = (case / f"final_run_{E14}_{SUFFIX}_output.log").read_text()
    assert codes == [0, 1, 0]
    ws.assert_matches_expected(normalized_log(log, replay_copy), "final_run_log_days14.txt")
    assert all(f"== {line}\n" in output for line in log.splitlines())
    assert calls_of(commands, "git") == ["rev-parse --short HEAD"] * len(RUNS)
    assert calls_of(commands, "pgrep") == [TRONGRID_JOBS] * 2     # before steps 3 and 8, the steps that call TronGrid
    for folder, reference in SAME_NETWORK.items():
        for name in ("network_nodes.csv", "network_edges.csv"):
            ws.assert_same_bytes(case / folder / name, reference_data / "binance" / reference / name)
    for name in ("joined_nodes.csv", "joined_edges.csv"):
        ws.assert_same_bytes(case / f"joined_until_{E14}_{SUFFIX}" / name,
                             reference_data / "binance" / "joined_until_2026-11-12T20_nocap" / name)
