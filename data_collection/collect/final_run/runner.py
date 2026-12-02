"""A final run: the checks before it, the commands of its steps started one after the other, each as a process of
its own in the code folder, and its two logs; with --dry-run only the list of the commands.

Writes data/binance/final_run_<E>[_<suffix>].log and ..._output.log (both appended to); the steps write their own
files. final_run.py calls run(args, folders) and returns its exit code."""
from __future__ import annotations

import argparse
import os
import re
import shlex
import subprocess
import sys
import time
from datetime import datetime, timezone
from typing import TextIO

from collect.binance import CASE
from collect.domain import SECONDS_FORMAT
from collect.final_run.jobs import wait_for_trongrid
from collect.final_run.outputs import result_line, rows
from collect.final_run.plan import STEP_NAMES, Places, Plan
from collect.folders import Folders


def utc() -> str:
    """The current time in UTC, to the second, as the logs write it."""
    return datetime.now(timezone.utc).strftime(SECONDS_FORMAT)


class RunLog:
    """The two logs of a run, both appended to: final_run_<E>[_<suffix>].log, one line per event with its UTC time,
    and final_run_<E>[_<suffix>]_output.log, everything the commands printed, with the event lines among it."""

    def __init__(self, log_file: TextIO, output_file: TextIO) -> None:
        self.log_file, self.output_file = log_file, output_file

    def event(self, text: str) -> None:
        """An event line with the time: on the screen and in both logs."""
        line = f"{utc()}  {text}"
        print(f"== {line}", flush=True)
        self.log_file.write(line + "\n")
        self.log_file.flush()
        self.output_file.write(f"== {line}\n")
        self.output_file.flush()

    def output(self, line: str) -> None:
        """A line that a command printed, into the output log."""
        self.output_file.write(line)
        self.output_file.flush()


def execute(plan: Plan, step: int, command: dict, log: RunLog) -> int:
    """Runs one command, its output to the screen and to the output log. Returns its exit code."""
    shown = " ".join(shlex.quote(part) for part in command["argv"]).replace(plan.python, "python")
    if command.get("needs") and not rows(plan.places.case / command["needs"]):
        log.event(f"step {step} {STEP_NAMES[step]}: skipped {shown} ({command['needs']} has no rows)")
        return 0
    if command.get("trongrid"):
        wait_for_trongrid(step, log.event)
    log.event(f"step {step} {STEP_NAMES[step]}: START {shown}")
    started = time.time()
    lines = []
    environment = {**os.environ, "PYTHONUNBUFFERED": "1"}
    process = subprocess.Popen(command["argv"], cwd=plan.places.code, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               text=True, bufsize=1, env=environment)
    try:
        for line in process.stdout:
            sys.stdout.write(line)
            sys.stdout.flush()
            log.output(line)
            lines.append(line)
        code = process.wait()
    except KeyboardInterrupt:
        process.terminate()
        process.wait()
        log.event(f"step {step} {STEP_NAMES[step]}: INTERRUPTED after {time.time() - started:.0f} s; "
                  f"resume with --from-step {step}")
        raise SystemExit(130)
    took = time.time() - started
    if code != 0:
        log.event(f"step {step} {STEP_NAMES[step]}: FAILED (exit {code}) after {took:.0f} s; last lines: "
                  + " | ".join(last.strip() for last in lines[-3:]) + f"; resume with --from-step {step}")
        return code
    log.event(f"step {step} {STEP_NAMES[step]}: DONE in {took:.0f} s; "
              f"{result_line(command, ''.join(lines), plan.places.case)}")
    return 0


def head_line(plan: Plan) -> str:
    """The run in one line: case, window, suffix, steps and interpreter."""
    args = plan.args
    return (f"final run, case {CASE}: window {plan.start:%Y-%m-%dT%H:%M}Z to {plan.end:%Y-%m-%dT%H:%M}Z "
            f"({'--days ' + format(args.days, 'g') if args.days else 'config window'}), suffix {args.suffix or '-'}, "
            f"steps {args.from_step} to {args.to_step}; python {plan.python}")


def check_window(plan: Plan, now: datetime) -> None:
    """Refuses a window that has not ended at `now`: the tracers would write PREVIEW snapshots named after the current
    hour. A dry run only says so."""
    if plan.end > now:
        message = (f"the window ends {plan.end:%Y-%m-%dT%H:%M}Z and has not ended yet "
                   f"({'the final window; ' if not plan.args.days else ''}a run now would write PREVIEW snapshots "
                   f"named after the current hour)")
        if not plan.args.dry_run:
            raise SystemExit(f"refused: {message}")
        print(f"(dry run; a real run would be refused: {message})")


def print_dry_run(plan: Plan, head: str, notes: list[str], problems: list[str], steps: dict) -> None:
    """--dry-run: the run in one line, the notes and refusals of the preflight, every command of the chosen steps, and
    the two logs a real run would write."""
    args = plan.args
    print(head)
    for note in notes:
        print(f"  note: {note}")
    for problem in problems:
        print(f"  REFUSED: {problem}")
    for step in sorted(steps):
        if not args.from_step <= step <= args.to_step:
            continue
        if not steps[step]:
            print(f"step {step} {STEP_NAMES[step]}: skipped ({plan.skip_reason(step)})")
        for command in steps[step]:
            print(f"step {step} {STEP_NAMES[step]}: " + ("[waits for TronGrid] " if command.get("trongrid") else "")
                  + " ".join(shlex.quote(part) for part in command["argv"]).replace(plan.python, "python"))
    print(f"log: {plan.log_path}\noutput: {plan.out_path}")


def run_steps(plan: Plan, steps: dict, log: RunLog) -> int:
    """The chosen steps one after the other; stops at the first command that fails and returns its exit code."""
    args = plan.args
    started = time.time()
    for step in sorted(steps):
        if not args.from_step <= step <= args.to_step:
            continue
        if not steps[step]:
            log.event(f"step {step} {STEP_NAMES[step]}: skipped ({plan.skip_reason(step)})")
            continue
        for command in steps[step]:
            code = execute(plan, step, command, log)
            if code:
                log.event(f"RUN STOPPED at step {step} after {time.time() - started:.0f} s")
                return code
    log.event(f"RUN DONE in {time.time() - started:.0f} s")
    return 0


def run(args: argparse.Namespace, folders: Folders) -> int:
    """final_run.py with its parsed options: the run, or with --dry-run its commands. Returns the exit code."""
    if args.suffix and not re.fullmatch(r"[A-Za-z0-9]+", args.suffix):
        raise SystemExit("--suffix: letters and digits only")
    plan = Plan(args, Places.of(folders))
    steps = plan.steps()
    head = head_line(plan)
    check_window(plan, datetime.now(timezone.utc))
    problems, notes = plan.preflight()
    if args.dry_run:
        print_dry_run(plan, head, notes, problems, steps)
        return 0
    if problems:
        raise SystemExit("refused, nothing was run:\n  " + "\n  ".join(problems)
                         + "\nUse another --suffix, or move the folder away.")
    with (open(plan.log_path, "a", encoding="utf-8") as log_file,
          open(plan.out_path, "a", encoding="utf-8") as output_file):
        log = RunLog(log_file, output_file)
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=plan.places.code, capture_output=True,
                                text=True).stdout.strip()
        log.event(f"RUN START {head}; git {commit}")
        for note in notes:
            log.event(f"note: {note}")
        return run_steps(plan, steps, log)
