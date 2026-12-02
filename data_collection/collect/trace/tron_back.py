"""Steps back on Tron from the depositors of the THORChain swaps paid out to Ethereum (trace_tron_back.py): who sent
them the TRX and USDT they deposited. Downloads from TronGrid are kept in <snapshot>/cache/tron_back/.

Reads the snapshot's run_info.json and thorchain_into_eth.csv and the Tron rows of seeds.csv; writes tron_inflow.csv
and tron_inflow_info.json into the snapshot folder (nothing with --limit). trace_tron_back.py calls
run(args, trongrid, folders).
"""
from __future__ import annotations

import argparse
import json
import time
from dataclasses import dataclass

import pandas as pd

from collect import config, fields
from collect.api.trongrid import TronGrid
from collect.cache import Cache, GzipJsonFiles
from collect.domain import TRON_USDT, ms_to_iso, now_iso, tron_address, unix_ms
from collect.folders import Folders
from collect.records.tron import tron_vaults
from collect.thorchain.into_ethereum import stored_tron_deposits


def inflow(trongrid: TronGrid, received: Cache, address: str, start_ms: int, end_ms: int) -> dict:
    """TRX and USDT received by `address` between the two times, as rows (kept in `received`; a damaged file stops
    the run)."""
    key = f"{address}_{end_ms}"
    if received.contains(key):
        return received.get(key)
    rows = []
    common_params = {"only_to": "true", "min_timestamp": start_ms, "max_timestamp": end_ms, "limit": 200}
    trx, trx_complete = trongrid.pages(f"accounts/{address}/transactions", common_params)
    usdt, usdt_complete = trongrid.pages(f"accounts/{address}/transactions/trc20",
                                         {**common_params, "contract_address": TRON_USDT})
    for item in trx:
        contract = ((item.get("raw_data") or {}).get("contract") or [{}])[0]
        value = (contract.get("parameter") or {}).get("value") or {}
        succeeded = ((item.get("ret") or [{}])[0]).get("contractRet") == "SUCCESS"
        if (contract.get("type") == "TransferContract" and succeeded and value.get("to_address")
                and tron_address(value["to_address"]) == address):
            rows.append({"tx_hash": item["txID"], "ms": item.get("block_timestamp"),
                         "sender": tron_address(value["owner_address"]),
                         "asset": "TRX", "amount": value.get("amount", 0) / 1e6})
    for item in usdt:
        if item.get("to") == address and item.get("type") == "Transfer":       # the list also holds Approval events
            decimals = int((item.get("token_info") or {}).get("decimals") or 6)
            rows.append({"tx_hash": item["transaction_id"], "ms": item.get("block_timestamp"),
                         "sender": item.get("from"),
                         "asset": "USDT", "amount": int(item.get("value") or 0) / 10 ** decimals})
    stored = {"complete": trx_complete and usdt_complete, "rows": rows}
    received.set(key, stored)
    return stored


@dataclass(frozen=True, slots=True)
class Senders:
    """What is known about the senders of TRX and USDT before the walk back: the Tron attacker seeds and victims of
    seeds.csv, the THORChain vaults on Tron, and the depositors of the swaps."""
    tron_seeds: set[str]
    tron_victims: set[str]
    vaults: set[str]
    depositors: set[str]

    def class_of(self, sender: str, known: set[str]) -> str:
        """The class of a sender in tron_inflow.csv; 'sender' if a step reads it too (`known`), else 'other'."""
        return ("tron_seed" if sender in self.tron_seeds else "tron_victim" if sender in self.tron_victims else
                "thorchain_vault" if sender in self.vaults else
                "depositor" if sender in self.depositors else "sender" if sender in known else "other")


class StepsBack:
    """The walk back from the depositors. Each step reads the TRX and USDT that its addresses received from the
    window start up to each one's own time, and keeps the transfers of at least config.TRON_MIN_AMOUNT with the class
    of their sender (rows of tron_inflow.csv)."""

    def __init__(self, trongrid: TronGrid, received: Cache, start_ms: int, senders: Senders) -> None:
        self.trongrid, self.received, self.start_ms, self.senders = trongrid, received, start_ms, senders
        self.rows, self.incomplete, self.started = [], [], time.time()

    def walk(self, depositors: list[str], last: pd.Series, steps: int) -> dict[str, int]:
        """Step 1 reads the depositors up to their last deposit (`last`), each later step the targets that the step
        before gives (next_targets), up to `steps` steps or until there is none. Returns the targets of step 2."""
        self.step(1, depositors, {depositor: unix_ms(last[depositor]) for depositor in depositors}, set())
        known, done, second_step = set(), set(depositors), {}
        for level in range(2, steps + 1):
            until = self.next_targets(level, done)
            if level == 2:
                second_step = until
            if not until:
                break
            known |= set(until)
            done |= set(until)
            self.step(level, sorted(until), until, known)
        return second_step

    def step(self, level: int, targets: list[str], until: dict[str, int], known: set[str]) -> None:
        """Reads what each target received up to until[target] (milliseconds) and adds its transfers in. An address
        whose list is cut by the page cap, or that TronGrid does not answer, is counted as incomplete."""
        for i, target in enumerate(targets, 1):
            try:
                got = inflow(self.trongrid, self.received, target, self.start_ms, until[target])
            except RuntimeError as error:
                print(f"    ! skipped {target}: {error}", flush=True)
                self.incomplete.append(target)
                continue
            if not got["complete"]:
                self.incomplete.append(target)
            for row in got["rows"]:
                if row["amount"] < config.TRON_MIN_AMOUNT or row["ms"] > until[target]:
                    continue
                sender = row["sender"]
                self.rows.append({"level": level, "depositor": target, "tx_hash": row["tx_hash"],
                                  "timestamp": ms_to_iso(row["ms"]),
                                  "sender": sender, "sender_class": self.senders.class_of(sender, known),
                                  "asset": row["asset"], "amount": row["amount"]})
            if i % 20 == 0 or i == len(targets):
                print(f"  step {level}: {i}/{len(targets)} addresses, {len(self.rows)} transfers in, "
                      f"{self.trongrid.calls} TronGrid calls, {time.time() - self.started:.0f} s", flush=True)

    def next_targets(self, level: int, done: set[str]) -> dict[str, int]:
        """The addresses that step `level` (2 or later) reads, each up to the time of its last transfer in the step
        before: the senders of class other in that step that no step has read yet (`done`). From step 3 on only those
        that paid receivers with at most config.TRON_MAX_SENDERS senders (more look like a service) and sent them at
        least TRON_MIN_EXPAND_TRX TRX or TRON_MIN_EXPAND_USDT USDT."""
        previous = pd.DataFrame([row for row in self.rows if row["level"] == level - 1], columns=fields.TRON_INFLOW)
        others = previous[previous.sender_class == "other"]
        if level >= 3:
            sender_counts = previous.groupby("depositor").sender.nunique()
            private = set(sender_counts.index[sender_counts <= config.TRON_MAX_SENDERS])
            others = others[others.depositor.isin(private)]
            sent = (others.groupby(["sender", "asset"]).amount.sum().unstack(fill_value=0)
                    .reindex(columns=["TRX", "USDT"], fill_value=0))
            big = set(sent.index[(sent.TRX >= config.TRON_MIN_EXPAND_TRX) | (sent.USDT >= config.TRON_MIN_EXPAND_USDT)])
            others = others[others.sender.isin(big)]
        return {sender: unix_ms(last) for sender, last in others.groupby("sender").timestamp.max().items()
                if sender not in done}


def print_steps(inflows: pd.DataFrame) -> None:
    """For each step: the transfers in by class of sender and asset, and the other senders that paid the most
    receivers."""
    for level, step in inflows.groupby("level"):
        print(f"\nstep {level}: TRX and USDT into {step.depositor.nunique()} addresses: {len(step)} transfers from "
              f"{step.sender.nunique()} senders")
        for (sender_class, asset), group in step.groupby(["sender_class", "asset"]):
            print(f"  {sender_class:12} {asset:5} {group.sender.nunique():5d} senders {group.depositor.nunique():5d} "
                  f"receivers {len(group):6d} transfers {group.amount.sum():>18,.2f}")
        others = step[step.sender_class == "other"].groupby("sender").agg(transfers=("amount", "size"),
                                                                          receivers=("depositor", "nunique"))
        if len(others):
            print("  other senders reaching the most receivers: " + ", ".join(
                f"{sender} ({int(row.receivers)}, {int(row.transfers)} transfers)"
                for sender, row in others.sort_values("receivers", ascending=False).head(5).iterrows()))


def run_record(args: argparse.Namespace, steps: StepsBack, depositors: list[str], second_step: dict[str, int],
               inflows: pd.DataFrame) -> dict:
    """tron_inflow_info.json: the options, the settings and the counts of the walk back."""
    return {"snapshot": args.snapshot, "finished_at": now_iso(), "seconds": round(time.time() - steps.started),
            "tron_calls": steps.trongrid.calls, "tron_retries": steps.trongrid.retries, "depositors": len(depositors),
            "second_step_senders": len(second_step), "incomplete": steps.incomplete,
            "transfers": len(inflows), "senders": int(inflows.sender.nunique()),
            "amount_by_step_and_class": {f"{level} {sender_class} {asset}": round(float(amount), 6)
                                         for (level, sender_class, asset), amount in
                                         inflows.groupby(["level", "sender_class", "asset"]).amount.sum().items()},
            "steps": args.steps, "thorchain_vaults": sorted(steps.senders.vaults),
            "settings": {name: getattr(config, name) for name in ("TRON_API", "TRON_MIN_AMOUNT", "TRON_MAX_PAGES",
                                                                  "TRON_MAX_SENDERS", "TRON_MIN_EXPAND_TRX",
                                                                  "TRON_MIN_EXPAND_USDT")}}


def run(args: argparse.Namespace, trongrid: TronGrid, folders: Folders) -> None:
    """trace_tron_back.py with its parsed options."""
    case_folder = folders.case(args.case)
    snapshot = case_folder / args.snapshot
    cache = snapshot / "cache" / "tron_back"
    cache.mkdir(parents=True, exist_ok=True)
    received = GzipJsonFiles(cache)
    info = json.loads((snapshot / "run_info.json").read_text())
    payouts = pd.read_csv(snapshot / "thorchain_into_eth.csv")
    payouts = payouts[payouts.deposit_chain == "tron"]
    last = payouts.groupby("deposit_senders").deposit_time.max()
    depositors = sorted(last.index)[:args.limit] if args.limit else sorted(last.index)
    seeds = pd.read_csv(case_folder / "seeds.csv", dtype=str).fillna("")
    tron_seeds = seeds[seeds.chain == "tron"]
    senders = Senders(set(tron_seeds.address[tron_seeds.role == "attacker"]),
                      set(tron_seeds.address[tron_seeds.role == "victim"]),
                      tron_vaults(stored_tron_deposits(snapshot), payouts), set(last.index))
    start_ms = unix_ms(info["start"])
    print(f"{args.snapshot}: {len(depositors)} Tron depositors; window {info['start'][:16]} to each one's last deposit; "
          f"{len(senders.tron_seeds)} Tron attacker seeds, {len(senders.tron_victims)} Tron victims, "
          f"{len(senders.vaults)} THORChain vaults on Tron" + ("  (TEST)" if args.limit else ""), flush=True)

    steps = StepsBack(trongrid, received, start_ms, senders)
    second_step = steps.walk(depositors, last, args.steps)
    inflows = pd.DataFrame(steps.rows, columns=fields.TRON_INFLOW)
    print_steps(inflows)
    print(f"  incomplete (page cap or no answer): {len(steps.incomplete)}; TronGrid calls {trongrid.calls}, "
          f"retries {trongrid.retries}")
    if args.limit:
        print("TEST run: nothing written")
        return
    inflows.to_csv(snapshot / "tron_inflow.csv", index=False)
    (snapshot / "tron_inflow_info.json").write_text(json.dumps(run_record(args, steps, depositors, second_step,
                                                                          inflows), indent=2))
    print(f"wrote tron_inflow.csv, tron_inflow_info.json in {snapshot}")
