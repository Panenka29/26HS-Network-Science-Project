"""Other jobs that call TronGrid. TronGrid answers one job at a time, so before each command that calls it a final run
waits until no other such job runs: a python process whose command line names one of TRONGRID_JOBS (one of them only
when its --formats option names Tron), looked for with pgrep and ps every 60 s. The jobs are found by name, so the
list holds scripts that are not part of this folder too. Nothing is written here: runner.py passes the function that
writes the wait into the run's log."""
from __future__ import annotations

import os
import re
import subprocess
import time
from collections.abc import Callable

from collect.final_run.plan import STEP_NAMES

TRONGRID_JOBS = ["step2_trace_tron", "check_blocklist_additions", "check_swap_loose_ends", "check_tron_contracts",
                 "watch_holdings_tron", "tron_refund"]


def other_trongrid_jobs() -> list[str]:
    """Python processes of TRONGRID_JOBS that are not this run or one of its commands."""
    pattern = "python.*(" + "|".join(TRONGRID_JOBS) + ")"
    found = subprocess.run(["pgrep", "-f", pattern], capture_output=True, text=True)
    mine = {os.getpid(), os.getppid()}
    jobs = []
    for pid in found.stdout.split():
        if int(pid) in mine:
            continue
        command_line = subprocess.run(["ps", "-o", "command=", "-p", pid], capture_output=True,
                                      text=True).stdout.strip()
        formats = re.search(r"--formats[ =](\S+)", command_line)
        if "check_blocklist_additions" in command_line and "Tron" not in (formats.group(1) if formats else ""):
            continue
        if command_line:
            jobs.append(f"{pid} {command_line[:140]}")
    return jobs


def wait_for_trongrid(step: int, log: Callable[[str], None]) -> None:
    """Waits until no other TronGrid job runs; writes the wait into the log of the run."""
    jobs = other_trongrid_jobs()
    if not jobs:
        return
    log(f"step {step} waits for TronGrid: {len(jobs)} other job(s): " + " ; ".join(jobs))
    started = time.time()
    try:
        while jobs:
            time.sleep(60)
            jobs = other_trongrid_jobs()
    except KeyboardInterrupt:
        log(f"step {step} {STEP_NAMES[step]}: INTERRUPTED while waiting for TronGrid after "
            f"{time.time() - started:.0f} s; resume with --from-step {step}")
        raise SystemExit(130)
    log(f"step {step} TronGrid free after {time.time() - started:.0f} s of waiting")
