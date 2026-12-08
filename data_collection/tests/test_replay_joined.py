"""Replay of step 4 on the reference data: the joined network of the 14-day Binance traces.

The reference joined_info.json was written by another script than step4_join_chains.py (its built_by says so), with
other names and wording in inputs.swap_links and in two rules. Step 4 also writes a rule and three counts per Bitcoin
trace that the reference does not hold (the THORChain vaults on Bitcoin). The csv and graphml files and every other
count are the same. The test expects what step4_join_chains.py writes in those places.
"""
from __future__ import annotations

from pathlib import Path

import workspace as ws

FOLDER = "joined_until_2026-11-12T20_nocap"
DATA = "data_collection/data/binance"
BITCOIN_RULE = ("links out of the THORChain vaults dropped, each with all its transfers (the swap links carry their "
                "payouts); a vault is a sender of a payout that a swap link carries (payout transaction and recipient "
                "in the files of swap links into Bitcoin) or a bridge exit, in any Bitcoin trace")
EXIT_TYPE_RULE = ("an exit in two traces takes the exit type bridge if a trace gives it, else any type but busy, else "
                  "busy, from the first such trace in the order of inputs.traces, and the first label of that exit "
                  "type in that order; any other address has no exit type and the first label in that order")
# per Bitcoin trace: payout transfers that swap links carry, their senders not bridge exits, transfers out of a vault
# that no swap link carries
NEW_BITCOIN_COUNTS = {"btc_fbi": (0, 0, 0), "btc_swaps": (149, 0, 0)}


def as_written_by_step4(info: dict) -> dict:
    info["built_by"] = "data_collection/step4_join_chains.py"
    info["inputs"]["swap_links"] = {
        "tron_into_ethereum_first_6_days": f"{DATA}/until_2026-11-04T20_fbi/thorchain_into_eth.csv",
        "tron_into_ethereum": f"{DATA}/until_2026-11-12T20_tron_swaps_cap2000/thorchain_out_links.csv",
        "tron_into_bitcoin": f"{DATA}/tron_until_2026-11-12T20_hops7_cap2000/tron_to_bitcoin_links.csv",
    }
    rules = {}
    for key, text in info["rules"].items():
        rules[key] = text
        if key == "role":
            rules["exit_type_and_label"] = EXIT_TYPE_RULE
    rules["bitcoin"] = BITCOIN_RULE
    rules["swap_link"] = ("chain = thorchain; sender of the deposit (on Tron or Ethereum) -> recipient of the payout; "
                          "weight = USD of the payout; first = deposit, last = payout; the source column names the "
                          "file of the link")
    info["rules"] = rules
    for key, (carried, not_bridge, not_carried) in NEW_BITCOIN_COUNTS.items():
        info["details"]["bitcoin"][key].update({"payout_transfers_that_swap_links_carry": carried,
                                                "their_senders_not_bridge_exits": not_bridge,
                                                "transfers_out_of_a_vault_that_no_swap_link_carries": not_carried})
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
