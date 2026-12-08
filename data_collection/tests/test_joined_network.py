"""The joined network of step 4 (collect/network/): the inputs that its command line names, transfers aggregated into
links, the nodes of several traces merged into one, degrees and counts, which nodes the money from the drained
wallets can reach, by the direction of the links and in time order, and the payouts that the swap links carry
instead of the links of the chains. Hand-made folders, nodes and links."""
from __future__ import annotations

import dataclasses
from pathlib import Path

import networkx as nx
import pandas as pd
import pytest

import step4_join_chains
from collect.folders import Folders
from collect.network.join import (JoinInputs, aggregate, carried_bitcoin_payouts, counts_of, ethereum_links,
                                  inputs_of, inputs_record, joined_graph, joined_links, memo_coverage, merge_nodes,
                                  paid_out_after_the_window, paid_out_before, swap_links, with_degrees)
from collect.network.reach import reach, reach_in_time

START = pd.Timestamp("2026-10-29T20:00:00Z")      # the start of the window of the case binance
END = pd.Timestamp("2026-11-28T20:00:00Z")        # the end of the window of the swap files below

COMMAND = ["--eth", "until_E_fbi_theft", "--eth-swaps", "until_E_tron_swaps", "--tron", "tron_until_E",
           "--btc", "bitcoin_until_E_fbi", "--btc-swaps", "bitcoin_until_E_tron_swaps",
           "--into-eth", "until_2026-11-04T20_fbi/thorchain_into_eth.csv", "--out", "joined_until_E"]


def folders_in(tmp_path: Path) -> Folders:
    code = tmp_path / "data_collection"
    return Folders(code, code / "data")


def test_inputs_named_by_the_command_line(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    folders = folders_in(tmp_path)
    args = step4_join_chains.build_parser().parse_args(COMMAND + ["--btc-eth-swaps", "bitcoin_until_E_eth_swaps"])

    inputs = inputs_of(args, folders)

    case = folders.data / "binance"
    assert list(inputs.traces) == ["eth_fbi", "eth_swaps", "tron", "btc_fbi", "btc_swaps"]
    assert inputs.traces["tron"] == ("tron", "tron_until_E") and inputs.eth_to_btc is None
    assert capsys.readouterr().out == ("bitcoin_until_E_eth_swaps holds no network: built without the swaps from "
                                       "Ethereum into Bitcoin\n")
    assert (inputs.out, inputs.into_eth) == (case / "joined_until_E", case / "until_2026-11-04T20_fbi/thorchain_into_eth.csv")
    assert inputs.out_links == case / "until_E_tron_swaps" / "thorchain_out_links.csv"
    assert inputs.to_btc == case / "tron_until_E" / "tron_to_bitcoin_links.csv"
    assert inputs.tron_memos == case / "tron_until_E" / "bridge_memos.csv"
    assert inputs.fbi_list == folders.code / "seeds" / "binance_fbi_2026-10-31.csv" and inputs.start == START
    assert inputs.relative(inputs.out) == "data_collection/data/binance/joined_until_E"


def test_swaps_from_ethereum_into_bitcoin_join_when_their_trace_holds_a_network(tmp_path: Path) -> None:
    folders = folders_in(tmp_path)
    network = folders.data / "binance" / "bitcoin_until_E_eth_swaps"
    network.mkdir(parents=True)
    (network / "network_nodes.csv").write_text("address\n")
    args = step4_join_chains.build_parser().parse_args(COMMAND + ["--btc-eth-swaps", "bitcoin_until_E_eth_swaps",
                                                                  "--to-btc", "tron_until_E_hops5"])
    inputs = inputs_of(args, folders)
    assert list(inputs.traces)[-1] == "btc_eth_swaps"
    assert inputs.eth_to_btc == folders.data / "binance" / "until_E_fbi_theft" / "thorchain_links.csv"
    assert inputs.to_btc == folders.data / "binance" / "tron_until_E_hops5" / "tron_to_bitcoin_links.csv"


def test_reach_by_direction_and_in_time_order() -> None:
    """v pays a at 10:00; a paid b before that (09:00 to 09:30) and pays c later (11:00 to 12:00); c pays v."""
    links = pd.DataFrame([("v", "a", "2026-10-30T10:00:00Z", "2026-10-30T10:00:00Z"),
                          ("a", "b", "2026-10-30T09:00:00Z", "2026-10-30T09:30:00Z"),
                          ("a", "c", "2026-10-30T11:00:00Z", "2026-10-30T12:00:00Z"),
                          ("c", "v", "2026-10-30T12:30:00Z", "2026-10-30T12:30:00Z"),
                          ("x", "y", "2026-10-30T13:00:00Z", "2026-10-30T13:00:00Z")],
                         columns=["src", "dst", "first", "last"])
    G = nx.DiGraph(list(zip(links.src, links.dst)))
    assert reach(G, ["v"]) == {"v", "a", "b", "c"}
    assert reach_in_time(links, ["v"], START) == {"v", "a", "c"}
    assert reach_in_time(links, ["v"], pd.Timestamp("2026-10-30T10:30:00Z")) == {"v"}     # v paid a before that


def test_inputs_record_names_the_files_relative_to_the_folder_above_the_code(tmp_path: Path) -> None:
    folders = folders_in(tmp_path)
    case = "data_collection/data/binance"
    record = inputs_record(inputs_of(step4_join_chains.build_parser().parse_args(COMMAND), folders))
    assert record == {
        "traces": {"eth_fbi": {"chain": "ethereum", "snapshot": f"{case}/until_E_fbi_theft"},
                   "eth_swaps": {"chain": "ethereum", "snapshot": f"{case}/until_E_tron_swaps"},
                   "tron": {"chain": "tron", "snapshot": f"{case}/tron_until_E"},
                   "btc_fbi": {"chain": "bitcoin", "snapshot": f"{case}/bitcoin_until_E_fbi"},
                   "btc_swaps": {"chain": "bitcoin", "snapshot": f"{case}/bitcoin_until_E_tron_swaps"}},
        "swap_links": {"tron_into_ethereum_first_6_days": f"{case}/until_2026-11-04T20_fbi/thorchain_into_eth.csv",
                       "tron_into_ethereum": f"{case}/until_E_tron_swaps/thorchain_out_links.csv",
                       "tron_into_bitcoin": f"{case}/tron_until_E/tron_to_bitcoin_links.csv"},
        "fbi_list": "data_collection/seeds/binance_fbi_2026-10-31.csv",
        "memos_for_the_coverage_check": f"{case}/tron_until_E/bridge_memos.csv"}

    network = folders.data / "binance" / "bitcoin_until_E_eth_swaps"
    network.mkdir(parents=True)
    (network / "network_nodes.csv").write_text("address\n")
    args = step4_join_chains.build_parser().parse_args(COMMAND + ["--btc-eth-swaps", "bitcoin_until_E_eth_swaps"])
    with_swaps = inputs_record(inputs_of(args, folders))
    assert list(with_swaps["traces"])[-1] == "btc_eth_swaps"
    assert list(with_swaps["swap_links"].items())[-1] == ("ethereum_into_bitcoin",
                                                         f"{case}/until_E_fbi_theft/thorchain_links.csv")


def test_transfers_of_a_pair_become_one_link() -> None:
    transfers = pd.DataFrame([("a", "b", 10.004, "2026-10-30T01", "2026-10-30T01", "ETH", "eth_fbi"),
                              ("a", "b", 5.0, "2026-10-29T23", "2026-10-29T23", "USDT", "eth_swaps"),
                              ("a", "b", 1.0, "2026-10-31T00", "2026-10-31T00", "ETH", "eth_fbi"),
                              ("b", "c", 2.5, "2026-10-30T05", "2026-10-30T06", 1.5, "")],
                             columns=["src", "dst", "usd", "first", "last", "asset", "source"])
    assert aggregate(transfers).to_dict("records") == [
        {"src": "a", "dst": "b", "weight": 16.0, "n_transfers": 3, "first": "2026-10-29T23", "last": "2026-10-31T00",
         "assets": "ETH|USDT", "source": "eth_fbi|eth_swaps"},
        {"src": "b", "dst": "c", "weight": 2.5, "n_transfers": 1, "first": "2026-10-30T05", "last": "2026-10-30T06",
         "assets": "1.5", "source": ""}]


TRACES = {"eth_fbi": ("ethereum", "f1"), "eth_swaps": ("ethereum", "f2"), "tron": ("tron", "f3"),
          "btc_fbi": ("bitcoin", "f4")}
NODE_ROWS = [("0xa", "ethereum", "eth_fbi", "traced", "", "", "2", True, False),
             ("0xa", "ethereum", "eth_swaps", "seed", "", "", "0", False, False),
             ("0xb", "ethereum", "eth_swaps", "exit", "exchange", "Binance: Binance 14", "3", False, False),
             ("0xc", "ethereum", "eth_fbi", "exit", "", "", "1", False, False),
             ("0xc", "ethereum", "eth_swaps", "exit", "bridge", "THORChain vault", "1", False, False),
             ("bc1h", "bitcoin", "btc_fbi", "traced", "", "", "2", False, True),
             ("0xd", "ethereum", "eth_fbi", "traced", "", "", "1", True, False)]


def node_rows() -> pd.DataFrame:
    return pd.DataFrame(NODE_ROWS, columns=["address", "chain", "trace", "role", "exit_type", "label", "hop",
                                            "expanded", "held_only"])


def test_nodes_of_several_traces_merge_into_one_row_per_end_of_a_link() -> None:
    """0xa: role by ROLE_ORDER (seed before traced), hop of the first trace; 0xc: the exit type and label that a
    trace gives; TDep: a Tron sender of a swap in no node file; bc1h: every traced output still held; 0xd: no link."""
    links = pd.DataFrame([("0xa", "0xb"), ("0xa", "0xc"), ("TDep", "0xa"), ("0xa", "bc1h")], columns=["src", "dst"])

    nodes, info = merge_nodes(links, node_rows(), TRACES)

    assert nodes.reset_index().values.tolist() == [
        ["0xa", "ethereum", "seed", "", "", "2", "eth_fbi", True, False],
        ["0xb", "ethereum", "exit", "exchange", "Binance: Binance 14", "3", "eth_swaps", False, False],
        ["0xc", "ethereum", "exit", "bridge", "THORChain vault", "1", "eth_fbi", False, False],
        ["TDep", "tron", "depositor", "", "", "", "", False, False],
        ["bc1h", "bitcoin", "traced", "", "", "2", "btc_fbi", True, True]]
    assert list(nodes.columns) == ["chain", "role", "exit_type", "label", "hop", "hop_trace", "followed", "held_only"]
    assert info == {"addresses_in_two_traces": 2, "of_them_with_another_hop_in_each_trace": 1,
                    "their_hops_first_trace|second_trace": {"2|0": 1},
                    "role_pairs_of_those_with_two_roles": {"seed|traced": 1}, "depositors_not_in_the_tron_trace": 1,
                    "bitcoin_held_only_counted_as_followed": 1}


def test_an_end_of_a_link_in_no_node_file_stops_the_build_unless_it_is_a_tron_address() -> None:
    links = pd.DataFrame([("0xa", "0xzzz")], columns=["src", "dst"])
    with pytest.raises(SystemExit, match="1 ends of links are in no node file and are not Tron addresses, e.g. 0xzzz"):
        merge_nodes(links, node_rows(), TRACES)


def network() -> tuple[pd.DataFrame, pd.DataFrame]:
    """v (drained) pays a, a swaps into T1 on Tron, T1 pays the exit x; apart from them the seed s pays w."""
    nodes = pd.DataFrame({"chain": ["ethereum", "ethereum", "tron", "ethereum", "ethereum", "ethereum"],
                          "role": ["victim", "traced", "traced", "exit", "seed", "traced"],
                          "followed": [False, True, True, False, True, True]},
                         index=pd.Index(["v", "a", "T1", "x", "s", "w"], name="address"))
    links = pd.DataFrame([("v", "a", 10.126, "ethereum"), ("a", "T1", 1.0, "thorchain"), ("T1", "x", 2.0, "tron"),
                          ("s", "w", 4.0, "ethereum")], columns=["src", "dst", "weight", "chain"])
    return nodes, links


def test_degrees_and_strengths_of_the_joined_network() -> None:
    nodes, links = network()
    G = joined_graph(nodes, links)

    with_k = with_degrees(nodes, G)

    assert list(nodes.columns) == ["chain", "role", "followed"]
    assert with_k[["k_in", "k_out", "s_in", "s_out"]].to_dict("index") == {
        "v": {"k_in": 0, "k_out": 1, "s_in": 0.0, "s_out": 10.13}, "a": {"k_in": 1, "k_out": 1, "s_in": 10.13, "s_out": 1.0},
        "T1": {"k_in": 1, "k_out": 1, "s_in": 1.0, "s_out": 2.0}, "x": {"k_in": 1, "k_out": 0, "s_in": 2.0, "s_out": 0.0},
        "s": {"k_in": 0, "k_out": 1, "s_in": 0.0, "s_out": 4.0}, "w": {"k_in": 1, "k_out": 0, "s_in": 4.0, "s_out": 0.0}}


def test_counts_of_the_joined_network() -> None:
    nodes, links = network()
    G = joined_graph(nodes, links)
    direct = reach(G, ["v"])
    fbi = {"ethereum": {"a", "s", "not_in_it"}, "tron": {"T1"}}

    counts = counts_of(G, nodes, links, 0, ["v"], direct, {"v", "a"}, fbi)

    assert counts == {
        "N": 6, "L": 4, "duplicate_pairs_after_merging": 0, "weakly_connected_components": 2,
        "largest_weakly_connected_component": 4, "nodes_by_chain": {"ethereum": 5, "tron": 1},
        "links_by_chain": {"ethereum": 2, "thorchain": 1, "tron": 1},
        "nodes_by_role": {"traced": 3, "victim": 1, "exit": 1, "seed": 1}, "followed": 4,
        "followed_wallets_seed_or_traced": 4, "links_between_followed_wallets": 2,
        "links_between_followed_wallets_by_chain": {"thorchain": 1, "ethereum": 1},
        "drained_wallets_by_chain": {"ethereum": 1},
        "chains_of_the_weakly_connected_components_that_hold_a_drained_wallet": [["ethereum", "tron"]],
        "nodes_with_a_path_from_a_drained_wallet": {"by_direction": 4, "in_time_order_at_most": 2},
        "fbi_listed": {"ethereum": {"listed": 3, "in_network": 2, "path_by_direction": 1, "path_in_time_order_at_most": 1,
                                    "path_by_direction_on_ethereum_links_alone": 1},
                       "tron": {"listed": 1, "in_network": 1, "path_by_direction": 1, "path_in_time_order_at_most": 0}}}


def test_a_swap_into_bitcoin_paid_out_at_or_after_the_window_end_is_no_link() -> None:
    end = pd.Timestamp("2026-11-28T20:00:00Z")
    linked = pd.DataFrame({"sender": ["0xa", "0xa", "0xb", "0xa", "0xc"],
                           "payout_address": ["bc1x", "bc1x", "bc1y", "bc1x", "bc1x"],
                           "usd": ["100.5", "200", "50", "10", "1"], "btc": ["0.001", "0.002", "0.0005", "0.0001", "0.00001"],
                           "first_payout_at": ["2026-11-28T19:59:59.000000Z", "2026-11-28T20:00:00.000000Z",
                                               "2026-11-28T21:38:54.000000Z", "2026-11-28T20:07:05Z",
                                               "2026-11-29T00:00:00.000000Z"]})

    inside = paid_out_before(end, linked.first_payout_at)

    assert inside.tolist() == [True, False, False, False, False]
    assert paid_out_after_the_window(linked[~inside]) == {
        "deposits": 4, "usd_of_the_deposits": 261.0, "btc_of_the_payouts": 0.00261, "pairs": 3, "payout_addresses": 2}


@pytest.mark.parametrize("payout_time", ["", "2026-11-28", "2026-11-28T19:30:00", "2026-11-28T25:00:00Z"])
def test_a_linked_swap_into_bitcoin_without_a_full_payout_time_stops_the_build(payout_time: str) -> None:
    """No time, a date alone, no time zone, no valid time."""
    with pytest.raises(SystemExit, match=r"^1 linked swaps into Bitcoin have no full time of their first payout "
                                         r"\(date, time of day and time zone\)$"):
        paid_out_before(pd.Timestamp("2026-11-28T20:00:00Z"), pd.Series(["2026-11-28T19:59:59.000000Z", payout_time]))


def test_a_window_end_without_a_time_zone_stops_the_build() -> None:
    with pytest.raises(SystemExit, match=r"^the window end 2026-11-28 20:00:00 has no time zone$"):
        paid_out_before(pd.Timestamp("2026-11-28T20:00:00"), pd.Series(["2026-11-28T19:59:59.000000Z"]))


def write_csv(path: Path, rows: list[dict]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(path, index=False)
    return path


def swap_inputs(tmp_path: Path, eth_payout_time: str = "2026-11-28T19:00:00.000000Z", eth_txids: str = "b3",
                first_tron_status: str = "linked") -> JoinInputs:
    """Two swaps from Tron into Ethereum (one in thorchain_into_eth.csv, one by its memo in thorchain_out_links.csv),
    and swaps into Bitcoin from Tron and from Ethereum: one paid out inside the window, one at the window end or later,
    one never paid out (no payout time). `eth_txids` names the payout transactions of the swap from Ethereum paid out
    inside the window, `first_tron_status` the status of the swap from Tron paid out inside the window."""
    case = tmp_path / "binance"
    write_csv(case / "tron_until_E" / "transfers.csv", [{"tx_hash": "th", "src": "TX", "dst": "TY", "timestamp": "t"}])
    write_csv(case / "tron_until_E" / "network_nodes.csv", [{"address": "TY", "role": "traced", "exit_type": ""}])
    into_eth = write_csv(case / "thorchain_into_eth.csv", [
        {"deposit_chain": "tron", "deposit_senders": "TE", "recipient": "0xr", "usd": "5", "deposit_time": "d",
         "timestamp": "2026-10-30T01:00:00Z", "eth_tx": "0xp", "deposit_hash": "de"}])
    out_links = write_csv(case / "until_E_tron_swaps" / "thorchain_out_links.csv", [
        {"memo": "OUT:DO", "tron_src": "TO", "tron_time": "d", "dst": "0xo", "usd": "7", "timestamp": "t",
         "symbol": "ETH", "tx_hash": "0xq", "status": "tron_memo"}])
    bitcoin = {"timestamp": "d", "btc_txids": "", "usd": "", "btc": "", "btc_usd": "", "first_payout_at": ""}
    to_btc = write_csv(case / "tron_until_E" / "tron_to_bitcoin_links.csv", [
        {**bitcoin, "tron_tx": "T1", "group": "g", "sender": "TA", "payout_address": "bc1a", "status": first_tron_status,
         "btc_txids": "b1", "usd": "10", "btc": "0.0001", "btc_usd": "9", "first_payout_at": "2026-11-28T19:59:59.000000Z"},
        {**bitcoin, "tron_tx": "T2", "group": "g", "sender": "TB", "payout_address": "bc1c", "status": "linked",
         "btc_txids": "b2", "usd": "20", "btc": "0.0002", "btc_usd": "19", "first_payout_at": "2026-11-28T20:00:00.000000Z"},
        {**bitcoin, "tron_tx": "T3", "group": "g", "sender": "TC", "payout_address": "bc1e", "status": "no_payout_found"}])
    eth_to_btc = write_csv(case / "until_E_fbi_theft" / "thorchain_links.csv", [
        {**bitcoin, "sender": "0xs1", "payout_address": "bc1b", "status": "linked", "btc_txids": eth_txids, "usd": "50",
         "btc": "0.5", "first_payout_at": eth_payout_time},
        {**bitcoin, "sender": "0xs2", "payout_address": "bc1d", "status": "linked_and_refund", "btc_txids": "b4",
         "usd": "100", "btc": "0.25", "first_payout_at": "2026-11-28T20:07:05Z"},
        {**bitcoin, "sender": "0xs3", "payout_address": "bc1f", "status": "refunded"}])
    memos = write_csv(case / "tron_until_E" / "bridge_memos.csv", [
        {"asset": "b", "tx_hash": "T1", "destination": "bc1a", "src": "TA", "usd": "10"},
        {"asset": "b", "tx_hash": "T2", "destination": "bc1c", "src": "TB", "usd": "20"},
        {"asset": "e", "tx_hash": "DE", "destination": "0xR/1", "src": "TE", "usd": "5"}])
    return JoinInputs(folder=case, traces={"tron": ("tron", "tron_until_E")}, out=case / "joined_until_E",
                      into_eth=into_eth, out_links=out_links, to_btc=to_btc, tron_memos=memos, eth_to_btc=eth_to_btc,
                      fbi_list=tmp_path / "fbi.csv", start=START, root=tmp_path)


def test_swap_links_and_memo_coverage_leave_out_the_swaps_into_bitcoin_paid_out_at_or_after_the_window_end(
        tmp_path: Path) -> None:
    end = pd.Timestamp("2026-11-28T20:00:00Z")
    inputs = swap_inputs(tmp_path)

    links, info = swap_links(inputs, end)

    assert sorted(zip(links.src, links.dst, links.source)) == [
        ("0xs1", "bc1b", "ethereum_to_bitcoin_links"), ("TA", "bc1a", "tron_to_bitcoin_links"),
        ("TE", "0xr", "thorchain_into_eth"), ("TO", "0xo", "thorchain_out_links")]
    assert info["tron_to_bitcoin_links"] == {
        "rows": 3, "status": {"linked": 2, "no_payout_found": 1}, "groups": {"g": 1},
        "rule_for_the_payout_time": "a deposit is a link only when its first payout came before the window end",
        "paid_out_after_the_window_end": {"deposits": 1, "usd_of_the_deposits": 20.0, "btc_of_the_payouts": 0.0002,
                                          "pairs": 1, "payout_addresses": 1}}
    assert info["ethereum_to_bitcoin_links"] == {
        "rows": 3, "status": {"linked": 1, "linked_and_refund": 1, "refunded": 1}, "btc_of_the_linked": 0.5,
        "rule_for_the_payout_time": "a deposit is a link only when its first payout came before the window end",
        "paid_out_after_the_window_end": {"deposits": 1, "usd_of_the_deposits": 100.0, "btc_of_the_payouts": 0.25,
                                          "pairs": 1, "payout_addresses": 1}}
    assert memo_coverage(inputs, set(zip(links.src, links.dst)), end)["into_bitcoin"] == {
        "memos": 2, "with_a_swap_link": 1, "without": 1, "usd_without": 20.0, "pairs_named_by_those_without": 1,
        "of_them_already_a_link": 0}

    on_time = swap_links(swap_inputs(tmp_path / "later"), pd.Timestamp("2026-11-29T00:00:00Z"))[1]
    assert list(on_time["tron_to_bitcoin_links"]) == ["rows", "status", "groups"]


def test_a_linked_swap_from_ethereum_into_bitcoin_without_a_payout_time_stops_swap_links(tmp_path: Path) -> None:
    with pytest.raises(SystemExit, match=r"^1 linked swaps into Bitcoin have no full time of their first payout "
                                         r"\(date, time of day and time zone\)$"):
        swap_links(swap_inputs(tmp_path, eth_payout_time=""), pd.Timestamp("2026-11-28T20:00:00Z"))


def test_a_swap_from_tron_linked_and_refunded_is_a_swap_link_too(tmp_path: Path) -> None:
    """The swap T1 from Tron was paid out and part of it refunded (status linked_and_refund): a swap link, as a swap
    from Ethereum with that status is."""
    inputs = swap_inputs(tmp_path, first_tron_status="linked_and_refund")

    links, info = swap_links(inputs, END)

    assert ("TA", "bc1a", "tron_to_bitcoin_links") in set(zip(links.src, links.dst, links.source))
    assert info["tron_to_bitcoin_links"]["groups"] == {"g": 1}
    assert memo_coverage(inputs, set(zip(links.src, links.dst)), END)["into_bitcoin"]["with_a_swap_link"] == 1


def test_the_bitcoin_payouts_that_the_swap_links_carry(tmp_path: Path) -> None:
    """Each payout transaction of a linked swap that rule A keeps, with its recipient: from Tron b1 (linked and
    refunded; b2 came at the window end), from Ethereum b3 and b6 of one deposit (b4 came after the window end); none
    from Ethereum when the swaps from Ethereum into Bitcoin are not joined."""
    inputs = swap_inputs(tmp_path, eth_txids="b3|b6", first_tron_status="linked_and_refund")

    assert carried_bitcoin_payouts(inputs, END) == {("b1", "bc1a"), ("b3", "bc1b"), ("b6", "bc1b")}
    assert carried_bitcoin_payouts(dataclasses.replace(inputs, eth_to_btc=None), END) == {("b1", "bc1a")}
    assert carried_bitcoin_payouts(inputs, pd.Timestamp("2026-11-29T00:00:00Z")) == {
        ("b1", "bc1a"), ("b2", "bc1c"), ("b3", "bc1b"), ("b6", "bc1b"), ("b4", "bc1d")}
    empty_parts = swap_inputs(tmp_path / "empty_parts", eth_txids="b3||b6|", first_tron_status="linked_and_refund")
    assert carried_bitcoin_payouts(empty_parts, END) == {("b1", "bc1a"), ("b3", "bc1b"), ("b6", "bc1b")}


def write_bitcoin_trace(case: Path, folder: str, nodes: list[tuple[str, str, str]],
                        transfers: list[tuple[str, str, str]]) -> None:
    """A Bitcoin trace: network_nodes.csv from (address, role, exit_type), transfers.csv from (tx_hash, src, dst), 1 USD
    each, and network_edges.csv with one link per pair src -> dst."""
    write_csv(case / folder / "network_nodes.csv",
              [{"address": address, "role": role, "exit_type": exit_type, "label": "", "hop": "1"}
               for address, role, exit_type in nodes])
    rows = [{"tx_hash": tx_hash, "src": src, "dst": dst, "usd": "1", "timestamp": "2026-11-01T00:00:00.000000Z"}
            for tx_hash, src, dst in transfers]
    write_csv(case / folder / "transfers.csv", rows)
    pairs = pd.DataFrame(rows).groupby(["src", "dst"]).size()
    write_csv(case / folder / "network_edges.csv",
              [{"src": src, "dst": dst, "weight": float(n), "n_transfers": n, "first": "2026-11-01T00:00:00.000000Z",
                "last": "2026-11-01T00:00:00.000000Z", "assets": "BTC"} for (src, dst), n in pairs.items()])


def join_inputs(tmp_path: Path, bitcoin: dict[str, tuple[list, list]]) -> JoinInputs:
    """The swap files of swap_inputs, the swap from Ethereum into Bitcoin inside the window paid out by b3 and b6; one
    transfer in each Ethereum trace, one link in the Tron trace; and the Bitcoin traces `bitcoin`: key -> (nodes,
    transfers) as write_bitcoin_trace takes them."""
    inputs = swap_inputs(tmp_path, eth_txids="b3|b6")
    case = inputs.folder
    for folder, src, dst in [("until_E_fbi_theft", "0xa", "0xb"), ("until_E_tron_swaps", "0xc", "0xd")]:
        write_csv(case / folder / "transfers.csv",
                  [{"tx_hash": f"0xh{src}", "idx": "0", "kind": "native", "src": src, "dst": dst, "token": "",
                    "amount": "1", "timestamp": "2026-11-01T00:00:00.000000Z", "usd": "1", "symbol": "ETH"}])
        write_csv(case / folder / "network_edges.csv", [{"src": src, "dst": dst, "weight": 1.0}])
    write_csv(case / "tron_until_E" / "network_edges.csv",
              [{"src": "TX", "dst": "TY", "weight": 1.0, "n_transfers": 1, "first": "2026-11-01T00:00:00.000000Z",
                "last": "2026-11-01T00:00:00.000000Z", "assets": "USDT"}])
    traces = {"eth_fbi": ("ethereum", "until_E_fbi_theft"), "eth_swaps": ("ethereum", "until_E_tron_swaps"),
              "tron": ("tron", "tron_until_E")}
    for key, (nodes, transfers) in bitcoin.items():
        write_bitcoin_trace(case, f"bitcoin_{key}", nodes, transfers)
        traces[key] = ("bitcoin", f"bitcoin_{key}")
    return dataclasses.replace(inputs, traces=traces)


NO_ETHEREUM_PAYOUTS = pd.DataFrame({"tx_hash": pd.Series(dtype=str), "src": pd.Series(dtype=str),
                                    "dst": pd.Series(dtype=str)})


def test_every_link_out_of_a_thorchain_vault_on_bitcoin_is_left_out_whatever_its_label(tmp_path: Path) -> None:
    """V sent the payouts b3 and b6 of one swap from Ethereum (btc_txids b3|b6) but is labelled busy: it is a vault, so
    its link to the recipient bc1b goes (the swap link carries it); its link in from X stays, and so does bc1b's link
    onwards. W is a bridge exit: its payout b1 of a swap from Tron goes, and so does its transfer w9 to Z, which no swap
    link carries (counted). B is a bridge exit that sent no payout: its link to U goes (counted). V's transfer to bc1e
    in b3 is no payout (b3 pays bc1b): its link goes (counted)."""
    nodes = [("X", "traced", ""), ("V", "exit", "busy"), ("bc1b", "traced", ""), ("Y", "traced", ""),
             ("W", "exit", "bridge"), ("bc1a", "traced", ""), ("Z", "traced", ""), ("B", "exit", "bridge"),
             ("U", "traced", ""), ("bc1e", "traced", "")]
    transfers = [("s1", "X", "V"), ("b3", "V", "bc1b"), ("b6", "V", "bc1b"), ("n1", "bc1b", "Y"),
                 ("b1", "W", "bc1a"), ("w9", "W", "Z"), ("u7", "B", "U"), ("b3", "V", "bc1e")]
    inputs = join_inputs(tmp_path, {"btc_eth_swaps": (nodes, transfers)})

    links, details = joined_links(inputs, NO_ETHEREUM_PAYOUTS, END)

    bitcoin = links[links.chain == "bitcoin"]
    assert sorted(zip(bitcoin.src, bitcoin.dst)) == [("X", "V"), ("bc1b", "Y")]
    assert details["bitcoin"] == {
        "btc_eth_swaps": {"links": 7, "vault_payout_links_dropped": 5, "vault_links_in": 1,
                          "payout_transfers_that_swap_links_carry": 3, "their_senders_not_bridge_exits": 1,
                          "transfers_out_of_a_vault_that_no_swap_link_carries": 3},
        "pairs_in_both_traces": 0}


def test_a_vault_found_in_one_bitcoin_trace_loses_its_links_in_every_bitcoin_trace(tmp_path: Path) -> None:
    """V sent the payout b1 of a swap from Tron in one trace; another trace followed V as a plain wallet and saw it pay
    Q: that link goes too, counted as a transfer out of a vault that no swap link carries."""
    inputs = join_inputs(tmp_path, {
        "btc_fbi": ([("V", "traced", ""), ("Q", "traced", "")], [("q1", "V", "Q")]),
        "btc_swaps": ([("V", "exit", "busy"), ("bc1a", "traced", "")], [("b1", "V", "bc1a")])})

    links, details = joined_links(inputs, NO_ETHEREUM_PAYOUTS, END)

    assert links[links.chain == "bitcoin"].empty
    assert details["bitcoin"]["btc_fbi"]["transfers_out_of_a_vault_that_no_swap_link_carries"] == 1
    assert details["bitcoin"]["btc_swaps"]["their_senders_not_bridge_exits"] == 1


def test_an_ethereum_payout_is_its_transaction_sender_and_recipient_together(tmp_path: Path) -> None:
    """The payouts (h1, r1, u1) and (h2, r2, u2) leave the Ethereum links; the transfer of r2 in h1 and the transfer
    of r1 to u4 in h1 are no payouts and stay."""
    inputs = join_inputs(tmp_path, {})
    rows = [("h1", "r1", "u1"), ("h2", "r2", "u2"), ("h1", "r2", "u3"), ("h1", "r1", "u4")]
    for folder in ("until_E_fbi_theft", "until_E_tron_swaps"):
        write_csv(inputs.folder / folder / "transfers.csv",
                  [{"tx_hash": tx_hash, "idx": str(i), "kind": "native", "src": src, "dst": dst, "token": "",
                    "amount": "1", "timestamp": "2026-11-01T00:00:00.000000Z", "usd": "1", "symbol": "ETH"}
                   for i, (tx_hash, src, dst) in enumerate(rows)])
        write_csv(inputs.folder / folder / "network_edges.csv",
                  [{"src": src, "dst": dst, "weight": 1.0} for _, src, dst in rows])
    payouts = pd.DataFrame({"tx_hash": ["h1", "h2"], "src": ["r1", "r2"], "dst": ["u1", "u2"]})

    links, info = ethereum_links(inputs, payouts)

    assert sorted(zip(links.src, links.dst)) == [("r1", "u4"), ("r2", "u3")]
    assert (info["thorchain_payout_transfers_dropped"], info["thorchain_payout_links_dropped"]) == (2, 2)


def test_an_exit_in_two_traces_takes_bridge_before_busy_and_the_label_that_comes_with_it() -> None:
    """V: busy in the first trace, bridge in the second; 0xs: a seed in one trace, a bridge exit in the other, so no exit
    type; 0xe: an exit of one type in two traces, labelled in the second only."""
    traces = {"eth_fbi": ("ethereum", "f1"), "eth_swaps": ("ethereum", "f2"), "btc_fbi": ("bitcoin", "f4"),
              "btc_eth_swaps": ("bitcoin", "f6")}
    rows = pd.DataFrame([
        ("V", "bitcoin", "btc_fbi", "exit", "busy", "6,000 transactions (exchange or service?)", "1", False, False),
        ("V", "bitcoin", "btc_eth_swaps", "exit", "bridge", "THORChain-style memo", "2", False, False),
        ("0xs", "ethereum", "eth_fbi", "seed", "", "", "0", True, False),
        ("0xs", "ethereum", "eth_swaps", "exit", "bridge", "THORChain vault", "1", False, False),
        ("0xe", "ethereum", "eth_fbi", "exit", "contract", "", "2", False, False),
        ("0xe", "ethereum", "eth_swaps", "exit", "contract", "Some contract", "1", False, False)],
        columns=["address", "chain", "trace", "role", "exit_type", "label", "hop", "expanded", "held_only"])
    links = pd.DataFrame([("0xs", "0xe"), ("V", "0xs")], columns=["src", "dst"])

    nodes, _ = merge_nodes(links, rows, traces)

    assert nodes[["role", "exit_type", "label", "hop", "hop_trace"]].reset_index().values.tolist() == [
        ["0xe", "exit", "contract", "Some contract", "2", "eth_fbi"],
        ["0xs", "seed", "", "THORChain vault", "0", "eth_fbi"],
        ["V", "exit", "bridge", "THORChain-style memo", "1", "btc_fbi"]]


def test_an_exit_in_two_traces_takes_any_other_exit_type_before_busy() -> None:
    """0xw: busy in the first trace, dex in the second: dex, with the label of the second trace."""
    traces = {"eth_fbi": ("ethereum", "f1"), "eth_swaps": ("ethereum", "f2")}
    rows = pd.DataFrame([
        ("0xw", "ethereum", "eth_fbi", "exit", "busy", "", "1", False, False),
        ("0xw", "ethereum", "eth_swaps", "exit", "dex", "Some dex", "2", False, False),
        ("0xf", "ethereum", "eth_fbi", "traced", "", "", "0", True, False)],
        columns=["address", "chain", "trace", "role", "exit_type", "label", "hop", "expanded", "held_only"])
    links = pd.DataFrame([("0xf", "0xw")], columns=["src", "dst"])

    nodes, _ = merge_nodes(links, rows, traces)

    assert nodes.loc["0xw", ["role", "exit_type", "label"]].tolist() == ["exit", "dex", "Some dex"]


def test_an_exit_in_two_traces_takes_the_first_trace_on_a_tie_and_any_exit_type_before_none() -> None:
    """0xd: dex in the first trace, exchange in the second: dex; 0xl: dex in both, labelled in both: the first label;
    0xn: an exit without an exit type in the first trace, busy in the second: busy."""
    traces = {"eth_fbi": ("ethereum", "f1"), "eth_swaps": ("ethereum", "f2")}
    rows = pd.DataFrame([
        ("0xd", "ethereum", "eth_fbi", "exit", "dex", "A dex", "1", False, False),
        ("0xd", "ethereum", "eth_swaps", "exit", "exchange", "An exchange", "1", False, False),
        ("0xl", "ethereum", "eth_fbi", "exit", "dex", "First dex", "1", False, False),
        ("0xl", "ethereum", "eth_swaps", "exit", "dex", "Second dex", "1", False, False),
        ("0xn", "ethereum", "eth_fbi", "exit", "", "", "1", False, False),
        ("0xn", "ethereum", "eth_swaps", "exit", "busy", "6,000 transactions", "1", False, False),
        ("0xf", "ethereum", "eth_fbi", "traced", "", "", "0", True, False)],
        columns=["address", "chain", "trace", "role", "exit_type", "label", "hop", "expanded", "held_only"])
    links = pd.DataFrame([("0xf", "0xd"), ("0xf", "0xl"), ("0xf", "0xn")], columns=["src", "dst"])

    nodes, _ = merge_nodes(links, rows, traces)

    assert nodes.loc[["0xd", "0xl", "0xn"], ["exit_type", "label"]].values.tolist() == [
        ["dex", "A dex"], ["dex", "First dex"], ["busy", "6,000 transactions"]]
