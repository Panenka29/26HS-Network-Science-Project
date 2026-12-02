"""The network of one snapshot (collect/network/build.py, step 3): transfers aggregated into one link per pair, the
attributes and degrees of the nodes, the transfers that the options keep, and THORChain counted as a bridge.
Hand-made transfers and addresses."""
from __future__ import annotations

import networkx as nx
import pandas as pd
import pytest

from collect import config
from collect.network import build as step3

ROUTER = config.THORCHAIN_ROUTERS[0].lower()
T0, T1, T2 = "2026-10-30T00:30:00.000000Z", "2026-10-30T01:00:00.000000Z", "2026-11-05T02:00:00.000000Z"


def transfer_table(*rows: tuple) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=["src", "dst", "usd", "timestamp", "symbol", "kind"])


def address_table(*rows: tuple) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=["address", "role", "exit_type", "label", "hop"])


def test_transfers_become_one_link_per_pair_with_summed_usd() -> None:
    transfers = transfer_table(("s", "a", 100.0, T1, "USDT", "token"), ("s", "a", 50.5, T0, "ETH", "native"),
                               ("a", "x", 70.0, T2, "USDT", "token"), ("b", "x", 5.0, T1, "ETH", "native"),
                               ("b", "c", 1.0, T1, "ETH", "native"))
    addresses = address_table(("s", "seed", "", "", "0"), ("a", "traced", "", "", "1"), ("b", "traced", "", "", "1"),
                              ("x", "exit", "exchange", "Binance: Binance 14", "2"))

    G, edges = step3.build(transfers, addresses, {"x": "USDT|USDC"})

    assert edges.to_dict("records") == [
        {"src": "a", "dst": "x", "weight": 70.0, "n_transfers": 1, "first": T2, "last": T2, "assets": "USDT"},
        {"src": "b", "dst": "c", "weight": 1.0, "n_transfers": 1, "first": T1, "last": T1, "assets": "ETH"},
        {"src": "b", "dst": "x", "weight": 5.0, "n_transfers": 1, "first": T1, "last": T1, "assets": "ETH"},
        {"src": "s", "dst": "a", "weight": 150.5, "n_transfers": 2, "first": T0, "last": T1, "assets": "ETH|USDT"}]
    assert G.edges["s", "a"] == {"weight": 150.5, "n_transfers": 2, "first": T0, "last": T1, "assets": "ETH|USDT"}
    assert G.nodes["x"] == {"role": "exit", "exit_type": "exchange", "label": "Binance: Binance 14", "hop": 2,
                            "frozen": "USDT|USDC", "deposit_like": False}
    assert G.nodes["c"] == {"role": "", "exit_type": "", "label": "", "hop": -9, "frozen": "", "deposit_like": False}
    # a traced wallet that pays only exchanges looks like an exchange deposit address; a seed never does
    assert [n for n in G if G.nodes[n]["deposit_like"]] == ["a"]


def test_node_table_holds_attributes_degrees_and_strengths() -> None:
    G = nx.DiGraph()
    G.add_edge("s", "a", weight=150.5)
    G.add_edge("a", "x", weight=70.0)
    G.add_edge("s", "x", weight=1.25)
    G.nodes["s"]["role"] = "seed"

    nodes = step3.node_table(G)

    assert list(nodes.columns) == ["address", "role", "k_in", "k_out", "s_in", "s_out"]
    assert nodes.set_index("address")[["k_in", "k_out", "s_in", "s_out"]].to_dict("index") == {
        "s": {"k_in": 0, "k_out": 2, "s_in": 0.0, "s_out": 151.75},
        "a": {"k_in": 1, "k_out": 1, "s_in": 150.5, "s_out": 70.0},
        "x": {"k_in": 2, "k_out": 0, "s_in": 71.25, "s_out": 0.0}}


def test_options_select_transfers_and_name_the_files() -> None:
    transfers = transfer_table(("s", "a", 1.0, T0, "ETH", "native"), ("a", "b", 1.0, T2, "ETH", "via_token"),
                               ("a", "x", 1.0, T1, "ETH", "native"), ("a", "b", 1.0, T1, "USDT", "token"))
    addresses = address_table(("s", "seed", "", "", "0"), ("a", "traced", "", "", "1"), ("b", "traced", "", "", "2"),
                              ("x", "exit", "exchange", "", "2"))

    def kept(until: str | None=None, no_via: bool=False, wallets_only: bool=False) -> tuple[list, str]:
        chosen, suffix = step3.selected_transfers(transfers, addresses, until, no_via, wallets_only)
        return list(chosen.index), suffix

    assert kept() == ([0, 1, 2, 3], "")
    assert kept(until="2026-11-05") == ([0, 2, 3], "_until-2026-11-05")
    assert kept(no_via=True) == ([0, 2, 3], "_no-via")
    assert kept(wallets_only=True) == ([0, 1, 3], "_wallets-only")
    assert kept("2026-10-30T01", True, True) == ([0], "_until-2026-10-30T01_no-via_wallets-only")


def test_thorchain_routers_and_vaults_become_bridge_exits(capsys: pytest.CaptureFixture[str]) -> None:
    vault, other_router = "0x" + "7a" * 20, "0x" + "7b" * 20
    addresses = address_table((ROUTER, "exit", "contract", "THORChain Router", "2"), (other_router, "exit", "bridge",
                                                                                      "", "2"),
                              (vault, "traced", "", "", "2"), ("a", "traced", "", "", "1"))
    transfers = transfer_table(("a", ROUTER, 9.0, T0, "ETH", "native"), ("a", vault, 3.0, T0, "ETH", "native"),
                               (vault, ROUTER, 12.0, T1, "ETH", "native"))
    assert step3.thorchain_routers(addresses) == {ROUTER}

    kept = step3.thorchain_as_bridge_exits(transfers, addresses, {vault}, {ROUTER})

    assert list(kept.index) == [0, 1]
    assert addresses.set_index("address").loc[[ROUTER, vault], ["role", "exit_type", "label"]].values.tolist() == [
        ["exit", "bridge", "THORChain Router"], ["exit", "bridge", "THORChain vault"]]
    assert capsys.readouterr().out == (
        f"THORChain-style routers counted as bridge exits (config.THORCHAIN_ROUTERS): {ROUTER}\n"
        "THORChain vaults: 1 addresses counted as bridge exits (1 were wallets in addresses.csv); their own 1 "
        "transfers (USD 12) dropped; --keep-vaults keeps the network as step 2 wrote it\n")
