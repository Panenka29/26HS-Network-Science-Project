"""The single transfers behind the links of a joined network, the swaps between blockchains included.

A swap takes coins on one blockchain (the deposit into THORChain) and pays out on another (the payout). In the joined
network a swap link joins the depositor to the payout address. Each transfer gets a time it leaves its payer
(leaves_at) and a time it arrives at its receiver (arrives_at): the same time on one blockchain; for a swap the
deposit and the payout (into Bitcoin: the first payout of the deposit).

Reads the input files named in joined_info.json (the transfers.csv of each trace and the files of the swap links) and
the transfers.csv and network_nodes.csv of the Tron trace. Writes nothing. run_analysis.py calls joined_transfers for
part a).
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from networks import Folders, Network, on_links, to_naive_utc

CHAINS = ("ethereum", "tron", "bitcoin")
TRANSFER_KEY = ["tx_hash", "idx", "kind", "src", "dst", "token", "amount", "timestamp"]   # one row per transfer
# The 14-day joined networks name two input files of the swap links under these keys.
OTHER_KEYS = {"tron_into_ethereum_first_6_days": "tron_into_ethereum_6_days",
              "tron_into_ethereum": "tron_into_ethereum_14_days"}
FULL_TIME = r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:?\d{2})"   # date, time of day and time zone


def joined_transfers(network: Network, folders: Folders, btc_price_usd: float) -> pd.DataFrame:
    """Every single transfer of a joined network on one of its links: src, dst, leaves_at, arrives_at, usd, chain
    (chain thorchain for a swap). The swaps come first, then Ethereum, Tron and Bitcoin. Stops the run if the swaps do
    not give the swap links of the network."""
    inputs = network.info["inputs"]
    swaps = swap_transfers(inputs, network.end, folders, btc_price_usd)
    check_swaps_give_swap_links(swaps, network.links)
    payouts = read_text_csv(swap_file(folders, inputs, "tron_into_ethereum"))
    parts = [swaps] + [chain_transfers(chain, inputs, network.links, payouts, folders) for chain in CHAINS]
    return pd.concat(parts, ignore_index=True)


def chain_transfers(chain: str, inputs: dict, links: pd.DataFrame, payouts_into_ethereum: pd.DataFrame,
                    folders: Folders) -> pd.DataFrame:
    """The transfers of the traces on one blockchain, each once, on the links of that blockchain. On Ethereum a
    payout of a swap from Tron is left out, as the swap carries it: a transfer whose hash is the hash of a payout and
    whose payer is the payer of a payout."""
    files = [folders.root / trace["snapshot"] / "transfers.csv"
             for trace in inputs["traces"].values() if trace["chain"] == chain]
    parts = [read_text_csv(path) for path in files]
    key = [column for column in TRANSFER_KEY if column in parts[0].columns]
    transfers = pd.concat(parts, ignore_index=True).drop_duplicates(key)
    if chain == "ethereum":
        is_payout = transfers.tx_hash.isin(payouts_into_ethereum.tx_hash) & transfers.src.isin(payouts_into_ethereum.src)
        transfers = transfers[~is_payout]
    transfers = on_links(transfers, links[links.chain == chain])
    times = to_naive_utc(transfers.timestamp)
    return pd.DataFrame({"src": transfers.src.values, "dst": transfers.dst.values, "leaves_at": times,
                         "arrives_at": times, "usd": pd.to_numeric(transfers.usd, errors="coerce").values,
                         "chain": chain})


def swap_transfers(inputs: dict, end: pd.Timestamp, folders: Folders, btc_price_usd: float) -> pd.DataFrame:
    """One row per swap payout: from Tron into Ethereum (the first six days, then the rest), from Tron into Bitcoin
    (status linked: paid out) and, where the network has them, from Ethereum into Bitcoin (linked, or linked_and_refund:
    paid out with a part refunded). The swaps from Tron carry their USD (btc_usd for Bitcoin); a swap from Ethereum
    into Bitcoin is valued as btc * btc_price_usd. A payout found twice is kept the first time."""
    parts = [tron_into_ethereum_first_days(folders, inputs), tron_into_ethereum(folders, inputs)]
    into_bitcoin = paid_out_in_window(read_text_csv(swap_file(folders, inputs, "tron_into_bitcoin")), ["linked"], end)
    parts.append(pd.DataFrame({"src": into_bitcoin.sender, "dst": into_bitcoin.payout_address,
                               "usd": into_bitcoin.btc_usd, "leaves_at": into_bitcoin.timestamp,
                               "arrives_at": into_bitcoin.first_payout_at, "payout": into_bitcoin.btc_txids}))
    if "ethereum_into_bitcoin" in inputs["swap_links"]:
        deposits = read_text_csv(swap_file(folders, inputs, "ethereum_into_bitcoin"))
        from_ethereum = paid_out_in_window(deposits, ["linked", "linked_and_refund"], end)
        parts.append(pd.DataFrame({"src": from_ethereum.sender, "dst": from_ethereum.payout_address,
                                   "usd": from_ethereum.btc.astype(float) * btc_price_usd,
                                   "leaves_at": from_ethereum.timestamp, "arrives_at": from_ethereum.first_payout_at,
                                   "payout": from_ethereum.btc_txids}))
    swaps = pd.concat(parts, ignore_index=True).drop_duplicates(["payout", "dst"])
    return pd.DataFrame({"src": swaps.src.values, "dst": swaps.dst.values, "leaves_at": to_naive_utc(swaps.leaves_at),
                         "arrives_at": to_naive_utc(swaps.arrives_at), "usd": swaps.usd.astype(float).values,
                         "chain": "thorchain"})


def tron_into_ethereum_first_days(folders: Folders, inputs: dict) -> pd.DataFrame:
    """The swaps from Tron into Ethereum of the first six days, with their deposits on Tron."""
    swaps = read_text_csv(swap_file(folders, inputs, "tron_into_ethereum_first_6_days"))
    swaps = swaps[swaps.deposit_chain == "tron"]
    return pd.DataFrame({"src": swaps.deposit_senders, "dst": swaps.recipient, "usd": swaps.usd,
                         "leaves_at": swaps.deposit_time, "arrives_at": swaps.timestamp, "payout": swaps.eth_tx})


def tron_into_ethereum(folders: Folders, inputs: dict) -> pd.DataFrame:
    """The payouts on Ethereum of swaps from Tron whose deposit is known: from the file of the payouts (tron_src,
    tron_time) or else from the payout's memo OUT:<hash>, where <hash> is the transaction of the deposit into a bridge
    exit of the Tron trace."""
    payouts = read_text_csv(swap_file(folders, inputs, "tron_into_ethereum"))
    deposits = bridge_deposits_by_hash(folders.root / inputs["traces"]["tron"]["snapshot"])
    payouts["deposit_hash"] = payouts.memo.str.replace("OUT:", "", regex=False).str.lower()
    in_file = payouts.tron_src != ""
    by_memo = ~in_file & payouts.deposit_hash.isin(deposits.index)
    payouts["depositor"] = np.where(in_file, payouts.tron_src, payouts.deposit_hash.map(deposits.src).fillna(""))
    payouts["deposit_time"] = np.where(in_file, payouts.tron_time,
                                       payouts.deposit_hash.map(deposits.timestamp).fillna(""))
    known = payouts[in_file | by_memo]
    return pd.DataFrame({"src": known.depositor, "dst": known.dst, "usd": known.usd, "leaves_at": known.deposit_time,
                         "arrives_at": known.timestamp, "payout": known.tx_hash})


def bridge_deposits_by_hash(tron_snapshot: Path) -> pd.DataFrame:
    """The transfers of the Tron trace into its bridge exits, indexed by their hash in lower case (the first of each
    hash)."""
    transfers = read_text_csv(tron_snapshot / "transfers.csv")
    nodes = read_text_csv(tron_snapshot / "network_nodes.csv")
    bridges = set(nodes.address[(nodes.role == "exit") & (nodes.exit_type == "bridge")])
    into_bridges = transfers[transfers.dst.isin(bridges)]
    with_hash = into_bridges.assign(hash_lower=into_bridges.tx_hash.str.lower())
    return with_hash.drop_duplicates("hash_lower").set_index("hash_lower")


def paid_out_in_window(deposits: pd.DataFrame, statuses: list[str], end: pd.Timestamp) -> pd.DataFrame:
    """The deposits into Bitcoin whose status is in statuses and whose first payout came before end; a payout at end
    counts as after it. A kept row without a full time of its first payout, or an end without a time zone, stops the
    run."""
    if end.tz is None:
        raise ValueError(f"the window end {end} has no time zone")
    deposits = deposits[deposits.status.isin(statuses)]
    full = deposits.first_payout_at.astype(str).str.fullmatch(FULL_TIME)
    if not full.all():
        raise ValueError(f"{int((~full).sum())} kept swaps into Bitcoin have no full time of their first payout")
    return deposits[pd.to_datetime(deposits.first_payout_at, utc=True, format="ISO8601") < end]


def check_swaps_give_swap_links(swaps: pd.DataFrame, links: pd.DataFrame) -> None:
    """Stops the run unless the swaps give the swap links (chain thorchain): the same pairs, and per link the USD of
    its weight, which the joined network rounds to cents."""
    weight = links[links.chain == "thorchain"].set_index(["src", "dst"]).weight
    usd = swaps.groupby(["src", "dst"]).usd.sum()
    close = (usd.reindex(weight.index) - weight).abs() <= 0.005 + 1e-6
    if sorted(usd.index) != sorted(weight.index) or not close.all():
        raise ValueError("the swap transfers do not give the swap links of the joined network")


def swap_file(folders: Folders, inputs: dict, name: str) -> Path:
    """The path of an input file of the swap links, from inputs.swap_links of joined_info.json."""
    files = inputs["swap_links"]
    return folders.root / files[name if name in files else OTHER_KEYS[name]]


def read_text_csv(path: Path) -> pd.DataFrame:
    """A CSV file with every column as text and empty cells as empty strings."""
    return pd.read_csv(path, dtype=str, keep_default_na=False)
