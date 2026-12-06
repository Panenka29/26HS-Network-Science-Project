"""The USDT and USDC freezes in the window of a case (step 1): the blacklist events of the two issuers
(config.FREEZE_EVENTS), read from Blockscout's Etherscan-style log endpoint. Nothing is cached and no file is written
here: step 1 (seeds/merge.py) writes what freezes() returns into freezes.csv."""
from __future__ import annotations

from datetime import datetime, timezone

from collect import config
from collect.api.blockscout import Blockscout
from collect.domain import iso, iso_of
from collect.snapshots import window


def freezes(blockscout: Blockscout, case: str, days: float | None = None) -> list[dict]:
    """The freezes of USDT and USDC (config.FREEZE_EVENTS) inside the window of the case, in time order: the address,
    the issuer, the time, the transaction and the block of each."""
    start, end = window(case, days)
    start_iso, end_iso = iso(start), iso(end)
    first = config.CASES[case]["start_block"]
    # About 7,200 blocks a day (one every 12 s); ask a little beyond the window, then filter by time.
    last = first + int((days or config.CASES[case]["days"]) * 7300) if end < datetime.now(timezone.utc) else "latest"
    found = []
    for issuer, (contract, topic) in config.FREEZE_EVENTS.items():
        for log in blockscout.logs(contract, topic, first, last):
            timestamp = iso_of(int(log["timeStamp"], 16))
            if not start_iso <= timestamp < end_iso:
                continue
            word = log["topics"][1] if len(log["topics"]) > 1 and log["topics"][1] else log["data"]
            found.append({"address": "0x" + word[-40:].lower(), "issuer": issuer, "timestamp": timestamp,
                          "tx_hash": log["transactionHash"], "block": int(log["blockNumber"], 16)})
        print(f"  {issuer}: {sum(1 for freeze in found if freeze['issuer'] == issuer)} freezes in the window")
    return sorted(found, key=lambda freeze: freeze["timestamp"])
