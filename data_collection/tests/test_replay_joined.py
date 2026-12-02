"""Replay of step 4 on the reference data: the joined network of the 14-day Binance traces.

The reference joined_info.json was written by another script than step4_join_chains.py (its built_by says so), with
other names and wording in inputs.swap_links and in two rules. The csv and graphml files and every count are the same.
The test expects what step4_join_chains.py writes in those four places.
"""
from __future__ import annotations

from pathlib import Path

import workspace as ws

FOLDER = "joined_until_2026-11-12T20_nocap"
DATA = "data_collection/data/binance"


def as_written_by_step4(info: dict) -> dict:
    info["built_by"] = "data_collection/step4_join_chains.py"
    info["inputs"]["swap_links"] = {
        "tron_into_ethereum_first_6_days": f"{DATA}/until_2026-11-04T20_fbi/thorchain_into_eth.csv",
        "tron_into_ethereum": f"{DATA}/until_2026-11-12T20_tron_swaps_cap2000/thorchain_out_links.csv",
        "tron_into_bitcoin": f"{DATA}/tron_until_2026-11-12T20_hops7_cap2000/tron_to_bitcoin_links.csv",
    }
    info["rules"]["bitcoin"] = "links out of the THORChain vaults (payouts of swaps) dropped (the swap links carry them)"
    info["rules"]["swap_link"] = ("chain = thorchain; sender of the deposit (on Tron or Ethereum) -> recipient of the "
                                  "payout; weight = USD of the payout; first = deposit, last = payout; the source "
                                  "column names the file of the link")
    return info


def test_joined_network_14_days(replay_copy: Path, reference_data: Path) -> None:
    out = replay_copy / "data" / "binance" / FOLDER
    ws.clear_snapshot(out)

    printed = ws.run(replay_copy, "step4_join_chains.py",
                     "--eth", "until_2026-11-12T20_fbi_theft_hops5",
                     "--eth-swaps", "until_2026-11-12T20_tron_swaps_cap2000",
                     "--tron", "tron_until_2026-11-12T20_hops7_cap2000",
                     "--btc", "bitcoin_until_2026-11-12T20_fbi",
                     "--btc-swaps", "bitcoin_until_2026-11-12T20_tron_swaps_cap2000",
                     "--into-eth", "until_2026-11-04T20_fbi/thorchain_into_eth.csv",
                     "--out", FOLDER)

    ws.assert_same_folder(out, reference_data / "binance" / FOLDER,
                          json_changes={"joined_info.json": as_written_by_step4})
    assert "N = 7,019, L = 12,828;" in printed
