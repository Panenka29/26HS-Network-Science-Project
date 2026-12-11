"""The networks of one run of the analysis, the FBI lists and the transfers that another party moved.

A node is an address; a link i -> j means i paid j at least once in the window. A followed wallet is a node with role
seed or traced whose outgoing transfers the tracer read, so its k_out is observed and not just unknown.

Reads, per network, the snapshot folder data_collection/data/<case>/<folder>/: run_info.json, addresses.csv,
network_nodes.csv, network_edges.csv, transfers.csv and, on Bitcoin, outputs.csv; for a joined network
joined_info.json, joined_nodes.csv and joined_edges.csv. Reads the FBI lists in data_collection/seeds/ and the
recoveries.csv of the Binance Ethereum trace. Writes nothing. run_analysis.py calls load_networks, load_fbi_lists and
load_moved_by_another_party.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

WALLET_ROLES = ("seed", "traced")

# the networks of each run: name -> (case, snapshot folder in data_collection/data/<case>/)
RUNS = {
    "14d": {
        "binance_eth": ("binance", "until_2026-11-12T20_fbi_theft_hops5"),
        "binance_tron": ("binance", "tron_until_2026-11-12T20_hops7_cap2000"),
        "binance_btc": ("binance", "bitcoin_until_2026-11-12T20_fbi"),
        "binance_eth_swaps": ("binance", "until_2026-11-12T20_tron_swaps_cap2000"),
        "binance_btc_swaps": ("binance", "bitcoin_until_2026-11-12T20_tron_swaps_cap2000"),
        "bybit": ("bybit", "until_2025-03-23T14_fbi_theft_cap20000"),
        "binance_joined": ("binance", "joined_until_2026-11-12T20_nocap"),
        "binance_joined_form": ("binance", "joined_until_2026-11-12T20"),   # the network named in the registration
    },
    "30d": {
        "binance_eth": ("binance", "until_2026-11-28T20_fbi_theft"),
        "binance_tron": ("binance", "tron_until_2026-11-28T20_hops7_cap2000"),
        "binance_btc": ("binance", "bitcoin_until_2026-11-28T20_fbi"),
        "binance_eth_swaps": ("binance", "until_2026-11-28T20_tron_swaps"),
        "binance_btc_swaps": ("binance", "bitcoin_until_2026-11-28T20_tron_swaps"),
        "binance_btc_swaps_from_eth": ("binance", "bitcoin_until_2026-11-28T20_eth_swaps"),
        "bybit": ("bybit", "until_2025-03-23T14_fbi_theft_cap20000"),
        "binance_joined": ("binance", "joined_until_2026-11-28T20"),
    },
}
RECOVERIES_SNAPSHOT = {"14d": "until_2026-11-12T20_fbi_theft", "30d": "until_2026-11-28T20_fbi_theft"}
FBI_LIST_FILES = {"binance": "binance_fbi_2026-10-31.csv", "bybit": "bybit_fbi_2025-02-26.csv"}


@dataclass(frozen=True, slots=True)
class Folders:
    """The top folder of the repository, which holds analysis/ and data_collection/."""
    root: Path

    @classmethod
    def of_code(cls) -> Folders:
        """The repository this code sits in: the parent of analysis/."""
        return cls(Path(__file__).resolve().parents[1])

    @property
    def data(self) -> Path:
        """The snapshots: data_collection/data/."""
        return self.root / "data_collection" / "data"

    @property
    def seeds(self) -> Path:
        """The seed lists, the FBI lists among them: data_collection/seeds/."""
        return self.root / "data_collection" / "seeds"

    @property
    def output(self) -> Path:
        """Where the tables go: analysis/output/."""
        return self.root / "analysis" / "output"


@dataclass(frozen=True, slots=True, eq=False)
class Network:
    """One network: its nodes (indexed by address, with the columns followed and hop_class), its links (src, dst,
    weight, ...), the window and the run record of its snapshot. transfers: the single transfers behind the links, in
    time order, with a column time (only for a single trace, None for a joined network)."""
    name: str
    case: str
    folder: str
    nodes: pd.DataFrame
    links: pd.DataFrame
    start: pd.Timestamp
    end: pd.Timestamp
    info: dict
    transfers: pd.DataFrame | None = None


@dataclass(frozen=True, slots=True)
class FbiLists:
    """The addresses on the FBI's lists: Binance by blockchain, Bybit (Ethereum only)."""
    binance_by_chain: dict[str, set[str]]
    bybit: set[str]

    def listed(self, case: str) -> set[str]:
        """Every listed address of a case."""
        return set().union(*self.binance_by_chain.values()) if case == "binance" else self.bybit


def load_networks(folders: Folders, run: str) -> tuple[dict[str, Network], list[str]]:
    """Every network of a run whose snapshot folder exists, and the ones not found."""
    networks, missing = {}, []
    for name, (case, folder) in RUNS[run].items():
        if (folders.data / case / folder).is_dir():
            networks[name] = load_network(folders, run, name)
        else:
            missing.append(f"{name}: {case}/{folder}")
    return networks, missing


def load_network(folders: Folders, run: str, name: str) -> Network:
    """One network of a run, by its name in RUNS."""
    case, folder = RUNS[run][name]
    if name.startswith("binance_joined"):
        return load_joined(folders, name, case, folder)
    return load_trace(folders, name, case, folder)


def load_trace(folders: Folders, name: str, case: str, folder: str) -> Network:
    """A trace on one blockchain: its nodes, its links without self-loops, and its transfers on those links."""
    snapshot = folders.data / case / folder
    info = json.loads((snapshot / "run_info.json").read_text())
    nodes = pd.read_csv(snapshot / "network_nodes.csv", low_memory=False).set_index("address")
    links = without_self_loops(pd.read_csv(snapshot / "network_edges.csv", low_memory=False))
    nodes["followed"] = followed_in_trace(snapshot, nodes)
    for column in ("exit_type", "label", "frozen"):
        nodes[column] = nodes[column].fillna("")
    nodes["hop_class"] = nodes.hop.astype(str)
    transfers = load_transfers(snapshot, links)
    return Network(name, case, folder, nodes, links, pd.Timestamp(info["start"]), pd.Timestamp(info["end"]), info,
                   transfers)


def followed_in_trace(snapshot: Path, nodes: pd.DataFrame) -> pd.Series:
    """True for a wallet whose outgoing transfers the tracer read (expanded in addresses.csv). Bitcoin keeps coins as
    outputs of transactions, and the tracer follows outputs: an address with a traced output still unspent at the window
    end (state held in outputs.csv) was looked at too, so its k_out = 0 is observed."""
    addresses = pd.read_csv(snapshot / "addresses.csv", low_memory=False).drop_duplicates("address")
    expanded = addresses.set_index("address").expanded.reindex(nodes.index).astype(str).eq("True")
    outputs_file = snapshot / "outputs.csv"
    if outputs_file.exists():
        outputs = pd.read_csv(outputs_file, low_memory=False)
        holds_output = outputs.groupby("address").state.agg(lambda states: bool((states == "held").any()))
        expanded = expanded | nodes.index.to_series().map(holds_output).eq(True).to_numpy()
    return expanded & nodes.role.isin(WALLET_ROLES)


def load_transfers(snapshot: Path, links: pd.DataFrame) -> pd.DataFrame:
    """The transfers of a trace whose pair src -> dst is a link of the network, sorted by time (ties keep the file's
    order)."""
    transfers = pd.read_csv(snapshot / "transfers.csv", low_memory=False, dtype={"src": str, "dst": str})
    transfers = on_links(transfers[transfers.src != transfers.dst], links).copy()
    transfers["time"] = pd.to_datetime(transfers.timestamp, utc=True, format="ISO8601")
    return transfers.sort_values("time", kind="stable").reset_index(drop=True)


def load_joined(folders: Folders, name: str, case: str, folder: str) -> Network:
    """A joined network of several traces: hop_class is the trace and the hop in it, e.g. tron/2.0."""
    snapshot = folders.data / case / folder
    info = json.loads((snapshot / "joined_info.json").read_text())
    nodes = pd.read_csv(snapshot / "joined_nodes.csv", low_memory=False).set_index("address")
    links = without_self_loops(pd.read_csv(snapshot / "joined_edges.csv", low_memory=False))
    nodes["followed"] = nodes.followed.astype(str).eq("True") & nodes.role.isin(WALLET_ROLES)
    nodes["hop"] = pd.to_numeric(nodes.hop, errors="coerce")
    nodes["exit_type"] = nodes.exit_type.fillna("")
    nodes["hop_class"] = nodes.hop_trace.astype(str) + "/" + nodes.hop.astype(str)
    window = info["window"]
    return Network(name, case, folder, nodes, links, pd.Timestamp(window["start"]), pd.Timestamp(window["end"]), info)


def without_self_loops(links: pd.DataFrame) -> pd.DataFrame:
    """The links i -> j with i != j."""
    return links[links.src != links.dst].reset_index(drop=True)


def on_links(transfers: pd.DataFrame, links: pd.DataFrame) -> pd.DataFrame:
    """The transfers whose pair (src, dst) is one of the links."""
    pairs = pd.MultiIndex.from_frame(transfers[["src", "dst"]])
    return transfers[pairs.isin(pd.MultiIndex.from_frame(links[["src", "dst"]]))]


def to_naive_utc(times: pd.Series) -> np.ndarray:
    """Time stamps in UTC without the time zone, as numpy datetime64 values."""
    return pd.to_datetime(times, utc=True, format="ISO8601").dt.tz_localize(None).to_numpy()


def load_fbi_lists(folders: Folders) -> FbiLists:
    """The FBI lists: Binance by the column chain; Bybit's Ethereum addresses in lower case, as in the snapshots."""
    binance = pd.read_csv(folders.seeds / FBI_LIST_FILES["binance"], dtype=str, keep_default_na=False)
    by_chain = {chain: set(binance.address[binance.chain == chain]) for chain in sorted(binance.chain.unique())}
    bybit = set(pd.read_csv(folders.seeds / FBI_LIST_FILES["bybit"], dtype=str).address.str.lower())
    return FbiLists(by_chain, bybit)


def load_moved_by_another_party(folders: Folders, run: str) -> pd.MultiIndex:
    """The token transfers (tx_hash, src) that another party moved out of a wallet of the Binance Ethereum trace: taken
    back, or moved through a service (recoveries.csv; only tokens with a fixed price, its column listed). Empty if the
    file is not there."""
    path = folders.data / "binance" / RECOVERIES_SNAPSHOT[run] / "recoveries.csv"
    if not path.exists():
        return pd.MultiIndex.from_arrays([[], []])
    recoveries = pd.read_csv(path, low_memory=False)
    moved = recoveries[recoveries["listed"].astype(str).eq("True") & recoveries.mover.eq("another party")
                       & recoveries.kind.isin(["taken back", "moved through a service"])]
    return pd.MultiIndex.from_frame(moved[["tx_hash", "src"]])
