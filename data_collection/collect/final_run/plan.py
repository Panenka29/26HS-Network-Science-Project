"""What a final run will do: the folder names of its window and suffix, the commands of every step, and the check of
the output folders that exist already (preflight). The run works on the case binance (CASE).

The preflight reads the run_info.json and joined_info.json of those folders; nothing is written here. runner.run makes
one Plan from the options of final_run.py."""
from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path

from collect import config
from collect.binance import CASE, ETHEREUM_6_DAYS
from collect.final_run.outputs import read_json
from collect.folders import Folders
from collect.snapshots import window

INTO_ETH = f"{ETHEREUM_6_DAYS}/thorchain_into_eth.csv"
ETH_HOPS, TRON_HOPS, TRON_CAP = 20, 7, 2000
STEP_NAMES = {1: "freezes", 2: "ethereum", 3: "tron", 4: "bitcoin", 5: "tron->bitcoin", 6: "tron->ethereum",
              7: "ethereum->bitcoin", 8: "checks", 9: "joined", 10: "holdings eth/btc", 11: "holdings tron",
              12: "paid-out ratio", 13: "analysis"}


@dataclass(frozen=True, slots=True)
class Places:
    """Where a final run works."""
    code: Path          # data_collection/, where every step runs
    case: Path          # data/binance/: the snapshot folders and the logs of the run
    analysis: Path      # analysis/ next to data_collection/: run_analysis.py, the last step
    venv_python: Path   # the interpreter of a .venv two folders above the code, used if it exists

    @classmethod
    def of(cls, folders: Folders) -> Places:
        """The places of a run with the code in folders.code (resolved): the case folder, the analysis next to the
        code and the interpreter of the .venv two folders above it."""
        code = folders.code.resolve()
        return cls(code, folders.case(CASE), code.parent / "analysis", code.parents[1] / ".venv" / "bin" / "python")


class Plan:
    """The commands of a final run with these options, and the folders they write."""

    def __init__(self, args: argparse.Namespace, places: Places) -> None:
        self.args = args
        self.places = places
        self.start, self.end = window(CASE, args.days)
        self.end_hour = f"{self.end:%Y-%m-%dT%H}"                        # the end in the names of the folders
        self.suffix = f"_{args.suffix}" if args.suffix else ""
        self.days_option = ["--days", f"{args.days:g}"] if args.days else []
        self.python = str(places.venv_python if places.venv_python.exists() else Path(sys.executable))
        self.eth = f"until_{self.end_hour}_fbi_theft{self.suffix}"
        self.tron = f"tron_until_{self.end_hour}_hops7_cap2000{self.suffix}"
        self.btc = f"bitcoin_until_{self.end_hour}_fbi{self.suffix}"
        self.btc_swaps = f"bitcoin_until_{self.end_hour}_tron_swaps{self.suffix}"
        self.eth_swaps = f"until_{self.end_hour}_tron_swaps{self.suffix}"
        self.btc_eth_swaps = f"bitcoin_until_{self.end_hour}_eth_swaps{self.suffix}"
        self.joined = f"joined_until_{self.end_hour}{self.suffix}"
        self.freezes = f"freezes{self.suffix}.csv"
        self.log_path = places.case / f"final_run_{self.end_hour}{self.suffix}.log"
        self.out_path = places.case / f"final_run_{self.end_hour}{self.suffix}_output.log"

    # ---------- the steps ----------
    def steps(self) -> dict[int, list[dict]]:
        """{step: [command, ...]}; a command is a dict with argv, the folder its results go to, whether it calls
        TronGrid, and how to summarise it afterwards. A command with "needs" runs only if that csv has data rows."""
        python, days = self.python, self.days_option
        network = lambda folder: {"argv": [python, "-u", "step3_build_network.py", CASE, "--snapshot", folder],
                                  "folder": folder, "after": "network"}
        steps = {
            1: [{"argv": [python, "-u", "step1_seeds_and_labels.py", CASE, "--freezes-only", *days,
                          *(["--freezes-out", self.freezes] if self.suffix else [])], "after": "freezes"}],
            2: [{"argv": [python, "-u", "step2_trace.py", CASE, *days, "--hops", str(ETH_HOPS),
                          "--tag", f"fbi_theft{self.suffix}"],
                 "folder": self.eth, "after": "trace"},
                network(self.eth)],
            3: [{"argv": [python, "-u", "step2_trace_tron.py", CASE, *days, "--hops", str(TRON_HOPS),
                          "--cap", str(TRON_CAP), "--tag", f"hops7_cap2000{self.suffix}"],
                 "folder": self.tron, "after": "trace", "trongrid": True},
                network(self.tron)],
            4: [{"argv": [python, "-u", "step2_trace_bitcoin.py", CASE, *days, "--tag", f"fbi{self.suffix}"],
                 "folder": self.btc, "after": "trace"},
                network(self.btc)],
            5: [{"argv": [python, "-u", "link_tron_to_bitcoin.py", CASE, "--snapshot", self.tron],
                 "folder": self.tron, "after": "links"},
                {"argv": [python, "-u", "step2_trace_bitcoin.py", CASE, *days, "--start-from",
                          f"{self.tron}/tron_to_bitcoin_payouts.csv", "--tag", f"tron_swaps{self.suffix}"],
                 "folder": self.btc_swaps, "after": "trace"},
                network(self.btc_swaps)],
            6: [{"argv": [python, "-u", "trace_from_addresses.py", CASE, *days, "--tag", f"tron_swaps{self.suffix}",
                          "--memos", f"{self.tron}/bridge_memos.csv", "--not-in", self.eth,
                          "--cache-from", self.args.swap_cache_from or self.eth],
                 "folder": self.eth_swaps, "after": "trace"},
                network(self.eth_swaps)],
            7: [{"argv": [python, "-u", "link_thorchain.py", CASE, "--snapshot", self.eth],
                 "folder": self.eth, "after": "thorchain"},
                network(self.eth),
                {**network(self.eth_swaps), "needs": f"{self.eth_swaps}/transfers.csv"},
                {"argv": [python, "-u", "step2_trace_bitcoin.py", CASE, *days, "--start-from",
                          f"{self.eth}/thorchain_payouts.csv", "--tag", f"eth_swaps{self.suffix}"],
                 "folder": self.btc_eth_swaps, "after": "trace", "needs": f"{self.eth}/thorchain_payouts.csv"},
                {**network(self.btc_eth_swaps), "needs": f"{self.btc_eth_swaps}/transfers.csv"}],
            8: [{"argv": [python, "-u", "check_tron_contracts.py", CASE, "--snapshot", self.tron],
                 "folder": self.tron, "after": "contracts", "trongrid": True},
                {"argv": [python, "-u", "find_recoveries.py", CASE, "--snapshot", self.eth],
                 "folder": self.eth, "after": "recoveries"}],
            9: [{"argv": [python, "-u", "step4_join_chains.py", "--eth", self.eth,
                          "--eth-swaps", self.eth_swaps, "--tron", self.tron, "--btc", self.btc,
                          "--btc-swaps", self.btc_swaps, "--btc-eth-swaps", self.btc_eth_swaps,
                          "--into-eth", INTO_ETH, "--out", self.joined], "folder": self.joined, "after": "joined"}],
            10: [{"argv": [python, "-u", "watch_holdings.py", CASE], "after": "holdings"},
                 {"argv": [python, "-u", "compare_holdings.py", CASE], "after": ""}],
            11: [{"argv": [python, "-u", "watch_holdings_tron.py", CASE, "--snapshot", self.tron,
                           "--edge-snapshot", self.tron], "after": "holdings", "trongrid": True}],
            12: [{"argv": [python, "-u", "check_paid_out_ratio.py", self.tron], "after": ""}],
            13: [{"argv": [python, "-u", str(self.places.analysis / "run_analysis.py"), "--run", "30d"], "after": ""}],
        }
        if self.suffix:
            steps[10] = steps[11] = []
        if self.suffix or self.args.days:
            steps[13] = []
        return steps

    def skip_reason(self, step: int) -> str:
        """Why a step without commands is skipped."""
        return ("the analysis reads the final 30-day snapshots only" if step == 13
                else "--suffix given: no writes to the shared holdings logs")

    # ---------- checks before anything runs ----------
    def expected(self) -> dict[str, tuple[int, str, dict]]:
        """Folder -> (step that makes it, file with its settings, {setting: value this run gives it})."""
        return {
            self.eth: (2, "run_info.json", {"tag": f"fbi_theft{self.suffix}", "hops": ETH_HOPS}),
            self.tron: (3, "run_info.json", {"tag": f"hops7_cap2000{self.suffix}", "hops": TRON_HOPS,
                                             "cap_per_hop": TRON_CAP}),
            self.btc: (4, "run_info.json", {"tag": f"fbi{self.suffix}", "start_from": ""}),
            self.btc_swaps: (5, "run_info.json", {"tag": f"tron_swaps{self.suffix}",
                                                  "start_from": f"{self.tron}/tron_to_bitcoin_payouts.csv"}),
            self.eth_swaps: (6, "run_info.json", {"script": "trace_from_addresses.py",
                                                  "tag": f"tron_swaps{self.suffix}",
                                                  "hops": config.MAX_HOPS,
                                                  "memos": f"{self.tron}/bridge_memos.csv",
                                                  "not_in_snapshot": f"{self.eth}/addresses.csv"}),
            self.btc_eth_swaps: (7, "run_info.json", {"tag": f"eth_swaps{self.suffix}",
                                                      "start_from": f"{self.eth}/thorchain_payouts.csv"}),
            self.joined: (9, "joined_info.json", {"eth_fbi": self.eth, "eth_swaps": self.eth_swaps, "tron": self.tron,
                                                  "btc_fbi": self.btc, "btc_swaps": self.btc_swaps,
                                                  **({"btc_eth_swaps": self.btc_eth_swaps}
                                                     if (self.places.case / self.btc_eth_swaps / "network_nodes.csv")
                                                     .exists() else {})}),
        }

    def settings_of(self, folder: str, file: str) -> dict | None:
        """The settings an existing folder was made with, in the keys of expected()."""
        record = read_json(self.places.case / folder / file)
        if record is None:
            return None
        if file == "joined_info.json":
            return {key: Path(trace["snapshot"]).name for key, trace in record["inputs"]["traces"].items()}
        source = record.get("start_list_source") or {}
        return {**record, "memos": source.get("memos"), "not_in_snapshot": source.get("not_in_snapshot")}

    def preflight(self) -> tuple[list[str], list[str]]:
        """Refuses output folders made with other settings; returns notes about the output folders that exist."""
        problems, notes = [], []
        for folder, (step, file, wanted) in self.expected().items():
            if not self.args.from_step <= step <= self.args.to_step or not (self.places.case / folder).exists():
                continue
            made_with = self.settings_of(folder, file)
            if made_with is None:
                notes.append(f"{folder} exists without {file}: step {step} resumes it (an interrupted run or a copied cache)")
                continue
            differing = {name: (made_with.get(name), value) for name, value in wanted.items()
                         if made_with.get(name) != value}
            if differing:
                problems.append(f"{folder} was made with other settings ({file}: "
                                + ", ".join(f"{name} {before!r}, this run {now!r}"
                                            for name, (before, now) in differing.items()) + ")")
            else:
                notes.append(f"{folder} exists with the same settings: step {step} runs again from its cache")
        return problems, notes
