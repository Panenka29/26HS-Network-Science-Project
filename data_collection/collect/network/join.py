"""Step 4 (step4_join_chains.py): the Binance traces of all chains joined into one network, with the swap links
between the chains, and the files and counts it writes.

The inputs arrive as one JoinInputs: the snapshot folders of the traces, in the order that decides the hop of an
address found in two traces, the files of swap links, the FBI's list and the output folder. The step works on the case
binance only: the case, the start of its window and the FBI's list are those of collect/binance.py.

Reads, for each trace, network_edges.csv, network_nodes.csv, addresses.csv, transfers.csv and outputs.csv (Bitcoin),
and the files of swap links; writes joined_edges.csv, joined_nodes.csv, joined.graphml and
joined_info.json into the output folder. No downloads. step4_join_chains.py calls run(args, folders).
"""
from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import networkx as nx
import numpy as np
import pandas as pd

from collect import config, fields
from collect.binance import CASE, FBI_LIST, START
from collect.domain import LINKED, SECONDS_FORMAT
from collect.folders import Folders
from collect.network.reach import reach, reach_in_time

# an address in two traces gets the first role of this list that any trace gives it
ROLE_ORDER = ["victim", "seed", "excluded", "exit", "traced", "funder", "depositor"]


@dataclass(frozen=True, slots=True)
class JoinInputs:
    """The files the joined network is built from, and the folder it is written to."""
    folder: Path                        # data/binance/: the snapshot folders named below
    traces: dict[str, tuple[str, str]]  # key -> (chain, snapshot folder); the order is the priority for the hop of an
                                        # address found in two traces
    out: Path                           # the output folder
    into_eth: Path                      # thorchain_into_eth.csv: the swaps from Tron into the funders, first 6 days
    out_links: Path                     # thorchain_out_links.csv of the Ethereum trace from the swaps out of Tron
    to_btc: Path                        # tron_to_bitcoin_links.csv: the swaps from Tron into Bitcoin
    tron_memos: Path                    # bridge_memos.csv of the Tron trace, for the check of the memos' coverage
    eth_to_btc: Path | None             # thorchain_links.csv of the Ethereum trace: the swaps into Bitcoin (optional)
    fbi_list: Path                      # the FBI's seed file
    start: pd.Timestamp                 # the start of the window
    root: Path                          # the paths written to joined_info.json and printed are relative to it

    def relative(self, path: Path) -> str:
        """A path as joined_info.json and the printed lines name it: relative to `root`."""
        return str(Path(path).relative_to(self.root))


def inputs_of(args: argparse.Namespace, folders: Folders) -> JoinInputs:
    """The inputs that the command line names (folders inside data/binance/). The swaps from Ethereum into Bitcoin
    are joined only if the --btc-eth-swaps folder holds a network."""
    folder = folders.case(CASE)
    traces = {"eth_fbi": ("ethereum", args.eth), "eth_swaps": ("ethereum", args.eth_swaps), "tron": ("tron", args.tron),
              "btc_fbi": ("bitcoin", args.btc), "btc_swaps": ("bitcoin", args.btc_swaps)}
    eth_to_btc = None
    if args.btc_eth_swaps and (folder / args.btc_eth_swaps / "network_nodes.csv").exists():
        traces["btc_eth_swaps"] = ("bitcoin", args.btc_eth_swaps)
        eth_to_btc = folder / args.eth / "thorchain_links.csv"
    elif args.btc_eth_swaps:
        print(f"{args.btc_eth_swaps} holds no network: built without the swaps from Ethereum into Bitcoin")
    return JoinInputs(folder=folder, traces=traces, out=folder / args.out, into_eth=folder / args.into_eth,
                      out_links=folder / args.eth_swaps / "thorchain_out_links.csv",
                      to_btc=folder / (args.to_btc or args.tron) / "tron_to_bitcoin_links.csv",
                      tron_memos=folder / args.tron / "bridge_memos.csv", eth_to_btc=eth_to_btc,
                      fbi_list=folders.seeds / FBI_LIST, start=pd.Timestamp(START), root=folders.code.parent)


def print_heading(title: str) -> None:
    print("\n" + "=" * 110 + "\n" + title + "\n" + "=" * 110)


def aggregate(transfers: pd.DataFrame) -> pd.DataFrame:
    """One link per pair src -> dst: summed USD, number of transfers, first and last time, assets (as step 3)."""
    return (transfers.groupby(["src", "dst"])
            .agg(weight=("usd", "sum"), n_transfers=("usd", "size"), first=("first", "min"), last=("last", "max"),
                 assets=("asset", lambda assets: "|".join(sorted(set(map(str, assets))))),
                 source=("source", lambda sources: "|".join(sorted(set(sources)))))
            .reset_index().round({"weight": 2}))


# ---------------------------------------------------------------- 1. build

def load_nodes(inputs: JoinInputs) -> pd.DataFrame:
    """Node rows of every trace, with followed = expanded in addresses.csv. On Bitcoin also held_only: every traced
    output at the address is still unspent at the window end (outputs.csv), so its k_out = 0 was observed."""
    tables = []
    for key, (chain, folder) in inputs.traces.items():
        snapshot = inputs.folder / folder
        nodes = pd.read_csv(snapshot / "network_nodes.csv", dtype=str, keep_default_na=False)
        addresses = pd.read_csv(snapshot / "addresses.csv", dtype=str, keep_default_na=False).set_index("address")
        nodes["expanded"] = nodes.address.map(addresses.expanded).eq("True")
        nodes["held_only"] = False
        if chain == "bitcoin":
            outputs = pd.read_csv(snapshot / "outputs.csv", dtype=str, keep_default_na=False)
            held = outputs.groupby("address").state.agg(lambda states: bool((states == "held").all()))
            nodes["held_only"] = nodes.address.map(held).eq(True) & ~nodes.expanded
        nodes["chain"], nodes["trace"] = chain, key
        tables.append(nodes[["address", "chain", "trace", "role", "exit_type", "label", "hop", "expanded",
                             "held_only"]])
    return pd.concat(tables, ignore_index=True)


def ethereum_links(inputs: JoinInputs, payouts: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Union of the transfers of both Ethereum traces (a transfer in both counts once), limited to the pairs that
    step 3 kept in either trace, without the THORChain payouts that the swap links replace (a transfer whose
    transaction, sender and recipient are those of one row of `payouts`); then one link per pair."""
    same_transfer = ["tx_hash", "idx", "kind", "src", "dst", "token", "amount", "timestamp"]
    transfers, traces_of_pair = [], {}
    for key in ["eth_fbi", "eth_swaps"]:
        snapshot = inputs.folder / inputs.traces[key][1]
        transfers.append(pd.read_csv(snapshot / "transfers.csv", dtype=str, keep_default_na=False))
        edges = pd.read_csv(snapshot / "network_edges.csv", dtype={"src": str, "dst": str})
        for pair in zip(edges.src, edges.dst):
            traces_of_pair.setdefault(pair, []).append(key)
    transfers = pd.concat(transfers, ignore_index=True)
    read = len(transfers)
    transfers = transfers.drop_duplicates(same_transfer)
    unique = len(transfers)
    transfers = transfers[[pair in traces_of_pair for pair in zip(transfers.src, transfers.dst)]]
    payout = set(zip(payouts.tx_hash, payouts.src, payouts.dst))
    is_payout = pd.Series([key in payout for key in zip(transfers.tx_hash, transfers.src, transfers.dst)],
                          index=transfers.index, dtype=bool)
    dropped = transfers[is_payout]
    transfers = transfers[~is_payout].copy()
    transfers["usd"] = pd.to_numeric(transfers.usd, errors="coerce")
    transfers = transfers.assign(first=transfers.timestamp, last=transfers.timestamp, asset=transfers.symbol, source="")
    links = aggregate(transfers).drop(columns="source")
    links["source"] = ["|".join(traces_of_pair[(src, dst)]) for src, dst in zip(links.src, links.dst)]
    # check: a pair kept from one trace only must have the same USD as in that trace's network_edges.csv
    differing = 0
    for key in ["eth_fbi", "eth_swaps"]:
        edges = (pd.read_csv(inputs.folder / inputs.traces[key][1] / "network_edges.csv",
                             dtype={"src": str, "dst": str})
                 .set_index(["src", "dst"]).weight)
        joined = links.set_index(["src", "dst"]).weight.reindex(edges.index).dropna()
        differing += int((abs(joined - edges.reindex(joined.index)) > 0.01).sum())
    info = {"transfers_read": read, "transfers_after_removing_doubles": unique,
            "thorchain_payout_transfers_dropped": len(dropped),
            "thorchain_payout_links_dropped": int(dropped.groupby(["src", "dst"]).ngroups),
            "pairs_in_both_traces": sum(1 for traces in traces_of_pair.values() if len(traces) == 2),
            "pairs_whose_usd_differs_from_their_trace": differing}
    return links, info


def tron_links(inputs: JoinInputs) -> tuple[pd.DataFrame, dict]:
    """The links of the Tron trace as step 3 wrote them."""
    edges = pd.read_csv(inputs.folder / inputs.traces["tron"][1] / "network_edges.csv", dtype={"src": str, "dst": str})
    return edges.assign(source="tron"), {"links": len(edges)}


def bitcoin_links(inputs: JoinInputs, carried: set[tuple[str, str]]) -> tuple[pd.DataFrame, dict]:
    """Every Bitcoin trace without the links out of the THORChain vaults: the swap links sender -> Bitcoin payout
    address carry their payouts. A vault is a sender of a payout that a swap link carries (`carried`: payout
    transaction, recipient) or a bridge exit, in any Bitcoin trace; its links out are left out of every Bitcoin trace.
    A link is one pair src -> dst of network_edges.csv and leaves with all its transfers, so no link is summed again.
    Counted per trace: the links left out and the links into a vault, the payout transfers that swap links carry,
    their senders that the trace does not label as bridge exits, and the transfers out of a vault that no swap link
    carries (left out as well)."""
    snapshots = {key: inputs.folder / folder for key, (chain, folder) in inputs.traces.items() if chain == "bitcoin"}
    traces = {}
    for key, snapshot in snapshots.items():
        transfers = pd.read_csv(snapshot / "transfers.csv", dtype=str, keep_default_na=False)
        nodes = pd.read_csv(snapshot / "network_nodes.csv", dtype=str, keep_default_na=False)
        is_payout = pd.Series([pair in carried for pair in zip(transfers.tx_hash, transfers.dst)],
                              index=transfers.index, dtype=bool)
        bridges = set(nodes.address[(nodes.role == "exit") & (nodes.exit_type == "bridge")])
        traces[key] = (transfers, is_payout, set(transfers.src[is_payout]), bridges)
    vaults = set().union(*(senders | bridges for _, _, senders, bridges in traces.values()))
    parts, info = [], {}
    for key, (transfers, is_payout, senders, bridges) in traces.items():
        edges = pd.read_csv(snapshots[key] / "network_edges.csv", dtype={"src": str, "dst": str})
        from_vaults = edges.src.isin(vaults)
        info[key] = {"links": len(edges), "vault_payout_links_dropped": int(from_vaults.sum()),
                     "vault_links_in": int(edges.dst.isin(vaults).sum()),
                     "payout_transfers_that_swap_links_carry": int(is_payout.sum()),
                     "their_senders_not_bridge_exits": len(senders - bridges),
                     "transfers_out_of_a_vault_that_no_swap_link_carries":
                         int((transfers.src.isin(vaults) & ~is_payout).sum())}
        parts.append(edges[~from_vaults].assign(source=key))
    links = pd.concat(parts, ignore_index=True)
    info["pairs_in_both_traces"] = int(links.duplicated(["src", "dst"]).sum())
    return links, info


RULE_FOR_THE_PAYOUT_TIME = "a deposit is a link only when its first payout came before the window end"
FULL_TIME = r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:?\d{2})"   # date, time of day and time zone


def paid_out_before(end: pd.Timestamp, first_payout_at: pd.Series) -> pd.Series:
    """True for each linked swap into Bitcoin whose first payout came before `end`; a deposit is kept or left out as a
    whole. A linked swap without a full time of its first payout (date, time of day and time zone, ISO 8601) stops the
    build, and so does an `end` without a time zone."""
    if end.tz is None:
        raise SystemExit(f"the window end {end} has no time zone")
    full = first_payout_at.fillna("").astype(str).str.fullmatch(FULL_TIME).astype(bool)
    times = pd.to_datetime(first_payout_at, utc=True, format="ISO8601", errors="coerce")
    missing = ~full | times.isna()
    if missing.any():
        raise SystemExit(f"{int(missing.sum())} linked swaps into Bitcoin have no full time of their first payout "
                         "(date, time of day and time zone)")
    return times < end


def paid_out_after_the_window(late: pd.DataFrame) -> dict:
    """The deposits that no link carries because their payout came at or after the window end."""
    return {"deposits": len(late), "usd_of_the_deposits": round(float(late.usd.astype(float).sum()), 2),
            "btc_of_the_payouts": round(float(late.btc.astype(float).sum()), 8),
            "pairs": len(late[["sender", "payout_address"]].drop_duplicates()),
            "payout_addresses": int(late.payout_address.nunique())}


def linked_swaps(swaps: pd.DataFrame, end: pd.Timestamp) -> tuple[pd.DataFrame, pd.DataFrame]:
    """The linked swaps into Bitcoin of a file of swap links (status in LINKED): (those whose first payout came before
    `end`, the others), by paid_out_before."""
    linked = swaps[swaps.status.isin(LINKED)]
    inside = paid_out_before(end, linked.first_payout_at)
    return linked[inside], linked[~inside]


def carried_bitcoin_payouts(inputs: JoinInputs, end: pd.Timestamp) -> set[tuple[str, str]]:
    """The Bitcoin payouts that the swap links carry, as (payout transaction, recipient): every payout transaction of a
    linked swap into Bitcoin that rule A keeps (linked_swaps), from Tron and, when they are joined, from Ethereum. A
    swap names its payout transactions in btc_txids, separated by |."""
    carried = set()
    for path in [inputs.to_btc, inputs.eth_to_btc]:
        if path is not None:
            kept = linked_swaps(pd.read_csv(path, dtype=str, keep_default_na=False), end)[0]
            carried |= {(txid, address) for txids, address in zip(kept.btc_txids, kept.payout_address)
                        for txid in txids.split("|") if txid}
    return carried


def swap_links(inputs: JoinInputs, end: pd.Timestamp) -> tuple[pd.DataFrame, dict]:
    """The swap links: one link per pair sender -> recipient (aggregate), the sender on Tron or Ethereum, the recipient
    on Ethereum or Bitcoin. They are formed from one row per payout into Ethereum and one row per deposit into Bitcoin
    (all payouts of a deposit in one row). weight = USD paid out, first = the deposit, last = the payout, for a deposit
    into Bitcoin the first of its payouts. A swap from Ethereum into Bitcoin counts its BTC at config.BTC_PRICE_USD.

    Limit of the data: a swap into Bitcoin is a link only when its first payout came before the window end (`end`),
    from Ethereum and from Tron alike (paid_out_before); a deposit is kept or left out as a whole. No Bitcoin trace
    starts from a payout at or after the window end (the Bitcoin tracer starts only from payouts inside the window).
    For a swap from Ethereum left out, the deposit stays in the Ethereum trace as a payment into THORChain.
    joined_info.json counts the swaps left out under details.swap_links, in paid_out_after_the_window_end of
    ethereum_to_bitcoin_links, and of tron_to_bitcoin_links when there are any. There `status` counts every row of the
    input file; `btc_of_the_linked` (from Ethereum) and `groups` (from Tron) count only the swaps that are links. The
    swaps into Ethereum are not filtered by the time of their payout."""
    rows, info = [], {}
    into_eth = pd.read_csv(inputs.into_eth, dtype=str, keep_default_na=False)
    into_eth = into_eth[into_eth.deposit_chain == "tron"]
    rows.append(pd.DataFrame({"src": into_eth.deposit_senders, "dst": into_eth.recipient,
                              "usd": into_eth.usd.astype(float), "first": into_eth.deposit_time,
                              "last": into_eth.timestamp, "asset": "ETH", "source": "thorchain_into_eth",
                              "payout": into_eth.eth_tx}))
    info["thorchain_into_eth"] = {"rows": int(len(pd.read_csv(inputs.into_eth))), "from_tron": len(into_eth),
                                  "senders_with_separator":
                                      int(into_eth.deposit_senders.str.contains(r"[|;, ]").sum()),
                                  "payouts_last": into_eth.timestamp.max()}
    out_links = pd.read_csv(inputs.out_links, dtype=str, keep_default_na=False)
    tron_transfers = pd.read_csv(inputs.folder / inputs.traces["tron"][1] / "transfers.csv", dtype=str,
                                 keep_default_na=False)
    tron_nodes = pd.read_csv(inputs.folder / inputs.traces["tron"][1] / "network_nodes.csv", dtype=str,
                             keep_default_na=False)
    bridges = set(tron_nodes.address[(tron_nodes.role == "exit") & (tron_nodes.exit_type == "bridge")])
    by_hash = (tron_transfers[tron_transfers.dst.isin(bridges)]
               .assign(deposit_hash=lambda table: table.tx_hash.str.lower())
               .drop_duplicates("deposit_hash").set_index("deposit_hash"))
    out_links["deposit_hash"] = out_links.memo.str.replace("OUT:", "", regex=False).str.lower()
    by_memo = out_links.tron_src != ""
    by_deposit_hash = ~by_memo & out_links.deposit_hash.isin(by_hash.index)
    out_links["sender"] = np.where(by_memo, out_links.tron_src, out_links.deposit_hash.map(by_hash.src).fillna(""))
    out_links["deposited_at"] = np.where(by_memo, out_links.tron_time,
                                         out_links.deposit_hash.map(by_hash.timestamp).fillna(""))
    out_links["how"] = np.where(by_memo, "thorchain_out_links", "thorchain_out_links_by_hash")
    out_linked = out_links[by_memo | by_deposit_hash]
    rows.append(pd.DataFrame({"src": out_linked.sender, "dst": out_linked.dst, "usd": out_linked.usd.astype(float),
                              "first": out_linked.deposited_at, "last": out_linked.timestamp,
                              "asset": out_linked.symbol, "source": out_linked.how, "payout": out_linked.tx_hash}))
    info["thorchain_out_links"] = {"rows": len(out_links), "status": out_links.status.value_counts().to_dict(),
                                   "linked_by_memo": int(by_memo.sum()),
                                   "linked_by_the_deposit_hash_in_the_tron_transfers": int(by_deposit_hash.sum()),
                                   "not_linked": int((~by_memo & ~by_deposit_hash).sum()),
                                   "usd_not_linked": round(float(out_links.usd[~by_memo & ~by_deposit_hash]
                                                                 .astype(float).sum()), 2)}
    to_btc = pd.read_csv(inputs.to_btc, dtype=str, keep_default_na=False)
    linked, late = linked_swaps(to_btc, end)
    rows.append(pd.DataFrame({"src": linked.sender, "dst": linked.payout_address, "usd": linked.btc_usd.astype(float),
                              "first": linked.timestamp, "last": linked.first_payout_at, "asset": "BTC",
                              "source": "tron_to_bitcoin_links", "payout": linked.btc_txids}))
    info["tron_to_bitcoin_links"] = {"rows": len(to_btc), "status": to_btc.status.value_counts().to_dict(),
                                     "groups": linked.group.value_counts().to_dict()}
    if len(late):
        info["tron_to_bitcoin_links"].update({"rule_for_the_payout_time": RULE_FOR_THE_PAYOUT_TIME,
                                              "paid_out_after_the_window_end": paid_out_after_the_window(late)})
    if inputs.eth_to_btc:
        eth_to_btc = pd.read_csv(inputs.eth_to_btc, dtype=str, keep_default_na=False)
        linked, late = linked_swaps(eth_to_btc, end)
        btc = linked.btc.astype(float)
        rows.append(pd.DataFrame({"src": linked.sender, "dst": linked.payout_address, "usd": btc * config.BTC_PRICE_USD,
                                  "first": linked.timestamp, "last": linked.first_payout_at, "asset": "BTC",
                                  "source": "ethereum_to_bitcoin_links", "payout": linked.btc_txids}))
        info["ethereum_to_bitcoin_links"] = {"rows": len(eth_to_btc),
                                             "status": eth_to_btc.status.value_counts().to_dict(),
                                             "btc_of_the_linked": round(float(btc.sum()), 8),
                                             "rule_for_the_payout_time": RULE_FOR_THE_PAYOUT_TIME,
                                             "paid_out_after_the_window_end": paid_out_after_the_window(late)}
    swaps = pd.concat(rows, ignore_index=True)
    info["payouts_in_two_files"] = int(swaps.duplicated(["payout", "dst"]).sum())
    swaps = swaps.drop_duplicates(["payout", "dst"])
    links = aggregate(swaps)
    info["links_by_source"] = links.source.value_counts().to_dict()
    info["swaps_by_source"] = swaps.source.value_counts().to_dict()
    return links, info


def memo_coverage(inputs: JoinInputs, pairs: set[tuple[str, str]], end: pd.Timestamp) -> dict:
    """Swap memos of the 7-hop Tron trace into Ethereum (e) and Bitcoin (b), against the deposits the swap links use.
    The destination is the part of the memo's destination before '/' (lower case on Ethereum)."""
    memos = pd.read_csv(inputs.tron_memos, dtype=str, keep_default_na=False)
    into_eth = pd.read_csv(inputs.into_eth, dtype=str, keep_default_na=False)
    out_links = pd.read_csv(inputs.out_links, dtype=str, keep_default_na=False)
    to_btc = linked_swaps(pd.read_csv(inputs.to_btc, dtype=str, keep_default_na=False), end)[0]
    used = (set(into_eth.deposit_hash.str.lower())
            | set(out_links.memo.str.replace("OUT:", "", regex=False).str.lower())
            | set(to_btc.tron_tx.str.lower()))
    coverage = {}
    for asset, name in [("e", "into_ethereum"), ("b", "into_bitcoin")]:
        of_asset = memos[memos.asset == asset]
        covered = of_asset.tx_hash.str.lower().isin(used)
        destination = of_asset.destination.str.split("/").str[0]
        destination = destination.str.lower() if asset == "e" else destination
        named = set(zip(of_asset.src[~covered], destination[~covered]))
        coverage[name] = {"memos": len(of_asset), "with_a_swap_link": int(covered.sum()),
                          "without": int((~covered).sum()),
                          "usd_without": round(float(of_asset.usd[~covered].astype(float).sum()), 2),
                          "pairs_named_by_those_without": len(named), "of_them_already_a_link": len(named & pairs)}
    into_eth = into_eth[into_eth.deposit_chain == "bitcoin"]
    bitcoin_addresses = set().union(*(set(pd.read_csv(inputs.folder / folder / "addresses.csv", dtype=str).address)
                                      for key, (chain, folder) in inputs.traces.items() if chain == "bitcoin"))
    coverage["bitcoin_into_ethereum_left_out"] = {
        "swaps": len(into_eth), "bitcoin_senders": into_eth.deposit_senders.nunique(),
        "senders_in_a_bitcoin_trace": int(into_eth.deposit_senders.drop_duplicates().isin(bitcoin_addresses).sum())}
    return coverage


def exit_rank(exit_type: str) -> int:
    """The order in which an exit found in two traces takes its exit type: bridge, then any other type, then busy, then
    none."""
    return {"bridge": 0, "busy": 2, "": 3}.get(exit_type, 1)


def merge_nodes(links: pd.DataFrame, trace_nodes: pd.DataFrame,
                traces: dict[str, tuple[str, str]]) -> tuple[pd.DataFrame, dict]:
    """One row per address that is the end of a link. An exit takes the exit type of its exit rows by exit_rank, then
    by the order of `traces`, and the first label of that exit type by the order of `traces`; any other address has no
    exit type and the first label by the order of `traces`."""
    ends = pd.Index(sorted(set(links.src) | set(links.dst)), name="address")
    trace_nodes = trace_nodes[trace_nodes.address.isin(ends)]
    rank = {role: i for i, role in enumerate(ROLE_ORDER)}
    order = {key: i for i, key in enumerate(traces)}
    trace_nodes = trace_nodes.assign(role_rank=trace_nodes.role.map(rank), trace_rank=trace_nodes.trace.map(order))
    first = trace_nodes.sort_values("trace_rank").drop_duplicates("address").set_index("address")
    role = trace_nodes.sort_values("role_rank").drop_duplicates("address").set_index("address").role
    labelled = lambda rows: (rows[rows.label != ""].sort_values("trace_rank").drop_duplicates("address")
                             .set_index("address").label)
    exits = trace_nodes[trace_nodes.role == "exit"]
    exit_type = (exits.assign(exit_rank=exits.exit_type.map(exit_rank)).sort_values(["exit_rank", "trace_rank"])
                 .drop_duplicates("address").set_index("address").exit_type)
    exits_of_that_type = exits[exits.exit_type == exits.address.map(exit_type)]
    nodes = pd.DataFrame(index=ends)
    nodes["chain"] = first.chain
    nodes["role"] = role
    is_exit = nodes.role == "exit"
    nodes["exit_type"] = exit_type.reindex(ends).where(is_exit)
    nodes["label"] = labelled(exits_of_that_type).reindex(ends).where(is_exit, labelled(trace_nodes).reindex(ends))
    nodes["hop"] = first.hop
    nodes["hop_trace"] = first.trace
    nodes["followed"] = (trace_nodes.groupby("address").expanded.any()
                         | trace_nodes.groupby("address").held_only.any())
    nodes["held_only"] = (trace_nodes.groupby("address").held_only.any()
                          & ~trace_nodes.groupby("address").expanded.any())
    # a Tron sender of a swap that the Tron trace did not reach is in no node file; any other address without a node
    # row stops the build
    without_row = nodes.chain.isna()
    other = [address for address in nodes.index[without_row] if not str(address).startswith("T")]
    if other:
        raise SystemExit(f"{len(other)} ends of links are in no node file and are not Tron addresses, e.g. {other[0]}")
    nodes.loc[without_row, ["chain", "role", "hop", "hop_trace"]] = ["tron", "depositor", "", ""]
    nodes["followed"] = nodes.followed.fillna(False).astype(bool)
    nodes["held_only"] = nodes.held_only.fillna(False).astype(bool)
    nodes = nodes.fillna({"exit_type": "", "label": ""})
    roles = trace_nodes.groupby("address").role.agg(lambda roles_of_address: "|".join(sorted(set(roles_of_address))))
    two_roles = roles[roles.str.contains("|", regex=False)]
    hops = trace_nodes.groupby("address").hop.agg(lambda hops_of_address: "|".join(hops_of_address))
    two_hops = hops[hops.str.contains("|", regex=False) & (trace_nodes.groupby("address").hop.nunique() > 1)]
    info = {"addresses_in_two_traces": int((trace_nodes.groupby("address").size() > 1).sum()),
            "of_them_with_another_hop_in_each_trace": len(two_hops),
            "their_hops_first_trace|second_trace": two_hops.value_counts().to_dict(),
            "role_pairs_of_those_with_two_roles": two_roles.value_counts().to_dict(),
            "depositors_not_in_the_tron_trace": int(without_row.sum()),
            "bitcoin_held_only_counted_as_followed": int(nodes.held_only.sum())}
    return nodes, info


def fbi_list(path: Path) -> dict[str, set[str]]:
    """The addresses of the FBI's seed file, by chain."""
    listed = pd.read_csv(path, dtype=str, keep_default_na=False)
    return {chain: set(listed.address[listed.chain == chain]) for chain in sorted(listed.chain.unique())}


def window_end(inputs: JoinInputs) -> pd.Timestamp:
    """End of the window: the end in the run_info.json of the Ethereum trace from the seeds."""
    info = json.loads((inputs.folder / inputs.traces["eth_fbi"][1] / "run_info.json").read_text())
    return pd.Timestamp(info["end"])


# The rules of the joined network as joined_info.json states them (with the number of self-loops removed)
RULES = {
    "link": "one per pair src -> dst; weight = summed USD at the fixed prices of each snapshot; first, last = first and last transfer",
    "ethereum": "transfers of both Ethereum traces, each counted once, limited to the pairs step 3 kept; THORChain payouts listed in thorchain_out_links.csv dropped (the swap links carry them)",
    "bitcoin": "links out of the THORChain vaults dropped, each with all its transfers (the swap links carry their payouts); a vault is a sender of a payout that a swap link carries (payout transaction and recipient in the files of swap links into Bitcoin) or a bridge exit, in any Bitcoin trace",
    "swap_link": "chain = thorchain; sender of the deposit (on Tron or Ethereum) -> recipient of the payout; weight = USD of the payout; first = deposit, last = payout; the source column names the file of the link",
    "role": "an address in two traces gets the first of " + ", ".join(ROLE_ORDER),
    "exit_type_and_label": "an exit in two traces takes the exit type bridge if a trace gives it, else any type but busy, else busy, from the first such trace in the order of inputs.traces, and the first label of that exit type in that order; any other address has no exit type and the first label in that order",
    "hop": "counted per trace (hop_trace names it); an address in two traces takes the hop of the first trace in the order of inputs.traces",
    "followed": "expanded in any trace (its outgoing transfers were downloaded); on Bitcoin also held_only (every traced output still unspent at the window end)",
    "from_theft": "a directed path from a drained wallet (role victim)",
    "from_theft_in_time": "the same, with every link usable only if the money reached its source no later than the link's last transfer (link level, an upper bound)",
}


def joined_links(inputs: JoinInputs, payouts: pd.DataFrame, end: pd.Timestamp) -> tuple[pd.DataFrame, dict]:
    """The links of each chain and the swap links between the chains in one table with the columns of
    joined_edges.csv (chain names the part), and the numbers each part reports. `end` is the end of the window."""
    ethereum, ethereum_info = ethereum_links(inputs, payouts)
    tron, tron_info = tron_links(inputs)
    bitcoin, bitcoin_info = bitcoin_links(inputs, carried_bitcoin_payouts(inputs, end))
    swaps, swaps_info = swap_links(inputs, end)
    links = pd.concat([ethereum.assign(chain="ethereum"), tron.assign(chain="tron"), bitcoin.assign(chain="bitcoin"),
                       swaps.assign(chain="thorchain")], ignore_index=True)[fields.JOINED_EDGES]
    return links, {"ethereum": ethereum_info, "tron": tron_info, "bitcoin": bitcoin_info, "swap_links": swaps_info}


def joined_graph(nodes: pd.DataFrame, links: pd.DataFrame) -> nx.DiGraph:
    """The directed network: every address of `nodes` a node, every link an edge weighted by its USD."""
    G = nx.DiGraph()
    G.add_nodes_from(nodes.index)
    G.add_weighted_edges_from(links[["src", "dst", "weight"]].itertuples(index=False))
    return G


def with_degrees(nodes: pd.DataFrame, G: nx.DiGraph) -> pd.DataFrame:
    """`nodes` with the degrees k_in, k_out and the strengths s_in, s_out of each node in G (strengths rounded to
    cents)."""
    nodes = nodes.copy()
    for column, degrees in [("k_in", G.in_degree()), ("k_out", G.out_degree()), ("s_in", G.in_degree(weight="weight")),
                            ("s_out", G.out_degree(weight="weight"))]:
        nodes[column] = pd.Series(dict(degrees))
    return nodes.round({"s_in": 2, "s_out": 2})


def write_network(out: Path, nodes: pd.DataFrame, links: pd.DataFrame, G: nx.DiGraph) -> None:
    """joined_edges.csv, joined_nodes.csv and joined.graphml in `out`; the graph gets the columns of both tables as
    attributes of its edges and nodes."""
    out.mkdir(exist_ok=True)
    links.to_csv(out / "joined_edges.csv", index=False)
    nodes.reset_index().to_csv(out / "joined_nodes.csv", index=False)
    for link in links.itertuples(index=False):
        G.edges[link.src, link.dst].update(n_transfers=int(link.n_transfers), first=link.first, last=link.last,
                                           assets=link.assets, chain=link.chain, source=link.source)
    for address, node in nodes.iterrows():
        G.nodes[address].update(chain=node.chain, role=node.role, exit_type=node.exit_type, label=node.label,
                                hop=str(node.hop), hop_trace=node.hop_trace, followed=bool(node.followed),
                                held_only=bool(node.held_only), fbi_listed=bool(node.fbi_listed),
                                from_theft=bool(node.from_theft), from_theft_in_time=bool(node.from_theft_in_time))
    nx.write_graphml(G, out / "joined.graphml")


def inputs_record(inputs: JoinInputs) -> dict:
    """The inputs as joined_info.json names them: the snapshot of each trace and the files of swap links."""
    return {
        "traces": {key: {"chain": chain, "snapshot": inputs.relative(inputs.folder / folder)}
                   for key, (chain, folder) in inputs.traces.items()},
        "swap_links": {"tron_into_ethereum_first_6_days": inputs.relative(inputs.into_eth),
                       "tron_into_ethereum": inputs.relative(inputs.out_links),
                       "tron_into_bitcoin": inputs.relative(inputs.to_btc),
                       **({"ethereum_into_bitcoin": inputs.relative(inputs.eth_to_btc)} if inputs.eth_to_btc else {})},
        "fbi_list": inputs.relative(inputs.fbi_list),
        "memos_for_the_coverage_check": inputs.relative(inputs.tron_memos),
    }


def reach_of_fbi_listed(fbi: dict[str, set[str]], nodes: pd.DataFrame, links: pd.DataFrame, victims: list[str],
                        direct: set[str], timed: set[str]) -> dict:
    """Per chain: the FBI-listed addresses, those in the network, and those with a path from a drained wallet, by
    direction and in time order; on Ethereum also by direction over the Ethereum links alone."""
    ethereum_graph = nx.DiGraph()
    ethereum_graph.add_edges_from(zip(links.src[links.chain == "ethereum"], links.dst[links.chain == "ethereum"]))
    ethereum_alone = reach(ethereum_graph, [victim for victim in victims if victim in ethereum_graph])
    fbi_reach = {chain: {"listed": len(listed), "in_network": len(listed & set(nodes.index)),
                         "path_by_direction": len(listed & direct), "path_in_time_order_at_most": len(listed & timed)}
                 for chain, listed in fbi.items()}
    fbi_reach["ethereum"]["path_by_direction_on_ethereum_links_alone"] = len(fbi["ethereum"] & ethereum_alone)
    return fbi_reach


def counts_of(G: nx.DiGraph, nodes: pd.DataFrame, links: pd.DataFrame, duplicates: int, victims: list[str],
              direct: set[str], timed: set[str], fbi: dict[str, set[str]]) -> dict:
    """The counts of joined_info.json: size and components, nodes and links by chain and role, the followed wallets,
    the paths from the drained wallets and the FBI-listed addresses."""
    components = sorted(nx.weakly_connected_components(G), key=len, reverse=True)
    sizes = [len(component) for component in components]
    chains_with_victim = [sorted(set(nodes.chain[sorted(component)])) for component in components
                          if set(victims) & component]
    followed = set(nodes.index[nodes.followed & nodes.role.isin(["seed", "traced"])])
    between_followed = links[links.src.isin(followed) & links.dst.isin(followed)]
    return {
        "N": G.number_of_nodes(), "L": G.number_of_edges(), "duplicate_pairs_after_merging": duplicates,
        "weakly_connected_components": len(sizes), "largest_weakly_connected_component": sizes[0],
        "nodes_by_chain": nodes.chain.value_counts().to_dict(), "links_by_chain": links.chain.value_counts().to_dict(),
        "nodes_by_role": nodes.role.value_counts().to_dict(),
        "followed": int(nodes.followed.sum()), "followed_wallets_seed_or_traced": len(followed),
        "links_between_followed_wallets": len(between_followed),
        "links_between_followed_wallets_by_chain": between_followed.chain.value_counts().to_dict(),
        "drained_wallets_by_chain": nodes.chain[victims].value_counts().to_dict(),
        "chains_of_the_weakly_connected_components_that_hold_a_drained_wallet": chains_with_victim,
        "nodes_with_a_path_from_a_drained_wallet": {"by_direction": len(direct), "in_time_order_at_most": len(timed)},
        "fbi_listed": reach_of_fbi_listed(fbi, nodes, links, victims, direct, timed),
    }


def print_report(inputs: JoinInputs, info: dict) -> None:
    """The numbers of joined_info.json that the build prints."""
    counts, details = info["counts"], info["details"]
    reached, fbi_reach = counts["nodes_with_a_path_from_a_drained_wallet"], counts["fbi_listed"]
    print(f"inputs: {len(inputs.traces)} traces and {4 if inputs.eth_to_btc else 3} files of swap links; "
          f"written to {inputs.relative(inputs.out)}")
    print(f"N = {counts['N']:,}, L = {counts['L']:,}; self-loops removed {info['rules']['self_loops_removed']}; "
          f"pairs left twice after merging {counts['duplicate_pairs_after_merging']}")
    print(f"weakly connected components {counts['weakly_connected_components']}, "
          f"largest {counts['largest_weakly_connected_component']:,}")
    print(f"nodes by chain {counts['nodes_by_chain']} | links by chain {counts['links_by_chain']}")
    print(f"nodes by role {counts['nodes_by_role']}")
    print(f"followed {counts['followed']:,}; followed wallets (seed or traced) "
          f"{counts['followed_wallets_seed_or_traced']:,}; links between followed wallets "
          f"{counts['links_between_followed_wallets']:,} {counts['links_between_followed_wallets_by_chain']}")
    print(f"drained wallets {counts['drained_wallets_by_chain']}; nodes with a path from one: by direction "
          f"{reached['by_direction']:,}, in time order at most {reached['in_time_order_at_most']:,}")
    print(f"weakly connected components that hold a drained wallet, by the chains of their nodes: "
          f"{counts['chains_of_the_weakly_connected_components_that_hold_a_drained_wallet']}")
    print(f"FBI-listed, ethereum, on Ethereum links alone (from the drained Ethereum wallets): "
          f"{fbi_reach['ethereum']['path_by_direction_on_ethereum_links_alone']}")
    for chain, numbers in fbi_reach.items():
        print(f"FBI-listed, {chain}: {numbers['listed']} listed, {numbers['in_network']} in the network, path by "
              f"direction {numbers['path_by_direction']}, in time order at most "
              f"{numbers['path_in_time_order_at_most']}")
    print("ethereum:", details["ethereum"])
    print("bitcoin:", details["bitcoin"])
    print("swap links:", json.dumps(details["swap_links"], default=int))
    print("nodes:", details["nodes"])
    print("memo coverage (7-hop Tron trace):", details["memo_coverage_7_hop_tron"])


def build(inputs: JoinInputs) -> tuple[pd.DataFrame, pd.DataFrame]:
    """The joined network of the traces in `inputs`: joined_edges.csv, joined_nodes.csv, joined.graphml and
    joined_info.json in inputs.out, and the printed report. Returns the nodes and the links."""
    end = window_end(inputs)
    print_heading(f"1. BUILD: the joined Binance network, {(end - inputs.start).days} days "
                  f"({inputs.start.day} {inputs.start:%b %H:%M} to {end.day} {end:%b %H:%M} UTC)")
    payouts = pd.read_csv(inputs.out_links, dtype=str, keep_default_na=False)[["tx_hash", "src", "dst"]]
    trace_nodes = load_nodes(inputs)
    links, link_details = joined_links(inputs, payouts, end)
    loops = int((links.src == links.dst).sum())
    links = links[links.src != links.dst].reset_index(drop=True)
    duplicates = int(links.duplicated(["src", "dst"]).sum())
    nodes, node_details = merge_nodes(links, trace_nodes, inputs.traces)
    G = joined_graph(nodes, links)
    nodes = with_degrees(nodes, G)
    fbi = fbi_list(inputs.fbi_list)
    nodes["fbi_listed"] = nodes.index.isin(set().union(*fbi.values()))
    victims = sorted(nodes.index[nodes.role == "victim"])
    direct = reach(G, victims)
    timed = reach_in_time(links, victims, inputs.start)
    nodes["from_theft"] = nodes.index.isin(direct)
    nodes["from_theft_in_time"] = nodes.index.isin(timed)
    write_network(inputs.out, nodes, links, G)

    info = {
        "built_by": "data_collection/step4_join_chains.py",
        "built_at": datetime.now(timezone.utc).strftime(SECONDS_FORMAT),
        "window": {"start": inputs.start.strftime(SECONDS_FORMAT), "end": end.strftime(SECONDS_FORMAT)},
        "inputs": inputs_record(inputs),
        "rules": {**RULES, "self_loops_removed": loops},
        "counts": counts_of(G, nodes, links, duplicates, victims, direct, timed, fbi),
        "details": {**link_details, "nodes": node_details,
                    "memo_coverage_7_hop_tron": memo_coverage(inputs, set(zip(links.src, links.dst)), end)},
    }
    (inputs.out / "joined_info.json").write_text(json.dumps(info, indent=2, default=int) + "\n")
    print_report(inputs, info)
    return nodes, links


def run(args: argparse.Namespace, folders: Folders) -> None:
    """step4_join_chains.py with its parsed options."""
    inputs = inputs_of(args, folders)
    print(f"networkx {nx.__version__}, pandas {pd.__version__}, numpy {np.__version__}")
    build(inputs)
