"""The printed summary of a trace from a start list (trace_from_addresses.py --summary): the numbers of a finished run.

It reads the files of the snapshot (addresses.csv, transfers.csv, start_list.csv, thorchain_out_links.csv,
run_info.json), the swap memos the start list came from (--memos) and the transfers of the Tron trace next to them,
the addresses of the --not-in snapshot, and, where they exist, Elliptic's list and funders_back.csv. API calls only
for the memos of the trail's THORChain deposits, one cached Blockscout call each (SummaryCaches).

The sections, in printed order: the start list; what THORChain paid the start addresses (hop 0) and how the payouts
link to the memos; the trace by role and hop and its edge; where the money went; the seeds and the FBI's list; the
trail's deposits into THORChain; the overlap with --not-in; the transfers from binance.LATE_FROM on; Elliptic's list.

The summary is made for the case binance: it reads the FBI's list of that case (binance.FBI_LIST) and lists the
transfers from binance.LATE_FROM on. trace_from_addresses.py --summary refuses another case.

trace/start_list.py calls summary(...) for trace_from_addresses.py --summary. It writes no file but the memos it reads
from Blockscout, kept in <snapshot>/cache/thorchain_out/deposit/ (SummaryCaches).
"""
from __future__ import annotations

import json
import statistics
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from collect import config
from collect.api.blockscout import Blockscout
from collect.binance import FBI_LIST, LATE_FROM
from collect.cache import Cache, GzipJsonFiles
from collect.csv_files import read_csv
from collect.domain import short
from collect.folders import Folders
from collect.labels import load_tokens
from collect.records.ethereum import params_of
from collect.snapshots import load_vaults
from collect.thorchain.memos import ethereum_memos, memo_from_raw, parse_memo, text_memo


@dataclass(frozen=True, slots=True)
class SummaryCaches:
    """What the summary of a run reads from <snapshot>/cache/."""
    transfers: Cache        # step 2's downloads: <address>_to, the transfers into a start address (read as data)
    deposit_memos: Cache    # thorchain_out/deposit/<hash>: the memo of a deposit of the trail into THORChain

    @classmethod
    def in_snapshot(cls, snapshot: Path) -> SummaryCaches:
        """The stores in <snapshot>/cache/. A damaged download of step 2 stops the summary; a damaged memo counts as
        missing and is downloaded again (deposit_memo)."""
        folder = snapshot / "cache"
        return cls(GzipJsonFiles(folder), GzipJsonFiles(folder / "thorchain_out" / "deposit", damaged_is_missing=True))


def deposit_memo(blockscout: Blockscout, memos: Cache, tx_hash: str) -> str:
    """Memo of a deposit into THORChain: the memo parameter of a router call, else the memo in its raw call data, else
    the input data as text (ETH sent straight to a vault). One Blockscout call per transaction, kept in `memos`."""
    stored = memos.get(tx_hash)
    if stored is None:
        transaction = blockscout.get(f"transactions/{tx_hash}") or {}
        raw = transaction.get("raw_input") or ""
        stored = {"memo": params_of(transaction.get("decoded_input")).get("memo") or memo_from_raw(raw)
                  or text_memo(raw)}
        memos.set(tx_hash, stored)
    return stored["memo"]


# ---------- what the summary reads, and its small pieces ----------

def read_transfers(path: Path) -> list[dict]:
    """The rows of a transfers.csv, with usd and hop as numbers."""
    transfers = read_csv(path)
    for transfer in transfers:
        transfer["usd"], transfer["hop"] = float(transfer["usd"]), int(transfer["hop"])
    return transfers


def elliptic_addresses(path: Path) -> set[str] | None:
    """The Ethereum addresses (0x...) of a list with one address per line, lower case; None if there is no file."""
    return ({line.strip().lower() for line in path.read_text().splitlines() if line.strip().lower().startswith("0x")}
            if path.exists() else None)


def role_of(addresses: dict[str, dict], address: str) -> str:
    """The role of an address in the snapshot, '' if the snapshot does not hold it."""
    return addresses.get(address, {}).get("role", "")


def role_and_exit_type(addresses: dict[str, dict], address: str) -> str:
    """The role of an address, with the type of the exit for an exit (exit:busy)."""
    role = role_of(addresses, address)
    return role + (":" + addresses[address]["exit_type"] if role == "exit" else "")


def received_through_trail(transfers: list[dict]) -> defaultdict[str, float]:
    """USD received per address in the transfers of hop 1 and later."""
    received = defaultdict(float)
    for transfer in transfers:
        if transfer["hop"] >= 1:
            received[transfer["dst"]] += transfer["usd"]
    return received


def inflow_of_start_addresses(starts: list[dict], addresses: dict[str, dict], tokens: dict, bridge: set[str],
                              downloads: Cache) -> defaultdict[str, float]:
    """USD that the start addresses received from their first THORChain transfer to the end of the window (their
    cached downloads, transfers of at least MIN_USD_EDGE in ETH or a listed token), by the kind of sender: THORChain, a
    start address, <role> in this trail, or outside this trail."""
    start_addresses = {start["address"] for start in starts}
    inflow = defaultdict(float)
    for start in starts:
        key = f"{start['address']}_to"
        if not downloads.contains(key) or not start["first_thorchain"]:
            continue
        for row in downloads.get(key)["rows"]:
            usd = (row["amount"] * config.ETH_PRICE_USD if row["token"] == "" else
                   row["amount"] * tokens[row["token"]][1] if row["token"] in tokens else None)
            if (row["dst"] != start["address"] or usd is None or usd < config.MIN_USD_EDGE
                    or row["timestamp"] < start["first_thorchain"]):
                continue
            kind = ("THORChain"
                    if row["src"] in bridge or addresses.get(row["src"], {}).get("label") == "THORChain vault"
                    else "a start address" if row["src"] in start_addresses
                    else f"{role_of(addresses, row['src'])} in this trail" if row["src"] in addresses
                    else "outside this trail")
            inflow[kind] += usd
    return inflow


# ---------- the sections ----------

def print_start_list(name: str, info: dict, starts: list[dict]) -> None:
    """The run in one line; the start list by status, and the start addresses that were not followed."""
    print(f"{name}: {info['start'][:16]} to {info['end'][:16]} UTC, {info['hops']} hops, "
          f"{info['transfers']} transfers, {info['addresses']} addresses, {info['api_calls']} API calls in this run")
    print(f"\nSTART LIST: {len(starts)} addresses from {info['start_list_source']['memos']}, "
          f"{sum(int(start['memos']) for start in starts)} memos, "
          f"memo USD {sum(float(start['memo_usd']) for start in starts):,.0f}")
    for status, count in Counter(start["status"] for start in starts).most_common():
        group = [start for start in starts if start["status"] == status]
        print(f"  {status:26} {count:3d}  memo USD {sum(float(start['memo_usd']) for start in group):>12,.0f}  "
              f"from THORChain USD {sum(float(start['thorchain_usd'] or 0) for start in group):>12,.0f}")
    for start in starts:
        if start["status"] not in ("followed",):
            print(f"    {short(start['address'])}  {start['status']:26} memo USD {float(start['memo_usd']):>10,.0f}  "
                  f"from THORChain USD {float(start['thorchain_usd'] or 0):>10,.0f}  {start['role']} "
                  f"{start['exit_type']} {start['label'][:40]}")


def print_hop_zero(transfers: list[dict], addresses: dict[str, dict]) -> None:
    """FROM THORCHAIN: the hop-0 transfers (THORChain's payouts to the start addresses), by sender and by day."""
    hop_0 = [transfer for transfer in transfers if transfer["hop"] == 0]
    print(f"\nFROM THORCHAIN (hop 0): {len(hop_0)} transfers, USD {sum(transfer['usd'] for transfer in hop_0):,.0f}, "
          f"{sum(float(transfer['amount']) for transfer in hop_0 if transfer['symbol'] == 'ETH'):,.4f} ETH, to "
          f"{len({transfer['dst'] for transfer in hop_0})} addresses, from " + ", ".join(
              f"{short(sender)} {addresses.get(sender, {}).get('label', '')[:25]} ({count})"
              for sender, count in Counter(transfer['src'] for transfer in hop_0).most_common()))
    if hop_0:
        print(f"  first {min(transfer['timestamp'] for transfer in hop_0)[:16]}, "
              f"last {max(transfer['timestamp'] for transfer in hop_0)[:16]} UTC; by day: "
              + ", ".join(f"{day} {count} (USD "
                          f"{sum(transfer['usd'] for transfer in hop_0 if transfer['timestamp'][:10] == day):,.0f})"
                          for day, count in sorted(Counter(transfer["timestamp"][:10] for transfer in hop_0).items())))


def print_payout_memos(links: list[dict], tron_transfers: Path) -> None:
    """The hop-0 transfers by the status of their memo (thorchain_out_links.csv); for the deposits that the memos do
    not hold, how many name a transfer of the Tron trace (tron_transfers, its transfers.csv)."""
    for status, count in Counter(link["status"] for link in links).most_common():
        group = [link for link in links if link["status"] == status]
        print(f"  memo of the payout: {status:24} {count:4d} transfers  "
              f"USD {sum(float(link['usd']) for link in group):>12,.0f}")
    other = [link for link in links if link["status"] == "deposit_not_in_memos"]
    if other and tron_transfers.exists():
        symbol_of = {}
        for transfer in read_csv(tron_transfers):
            symbol_of.setdefault(transfer["tx_hash"].lower(), transfer["symbol"])
        named = [link for link in other if link["memo"][4:].lower() in symbol_of]
        print(f"  deposit_not_in_memos: {len(named)} of {len(other)} name a transfer of "
              f"{tron_transfers.parent.name}/transfers.csv "
              f"({dict(Counter(symbol_of[link['memo'][4:].lower()] for link in named))}; "
              f"a TRC-20 transfer has no note, so no memo row), USD {sum(float(link['usd']) for link in named):,.0f}; "
              f"the other {len(other) - len(named)} (USD "
              f"{sum(float(row['usd']) for row in other) - sum(float(row['usd']) for row in named):,.0f}) "
              f"are not in that trace")


def print_memos_without_payout(linked: list[dict], starts: list[dict], memos_csv: Path) -> None:
    """The memos to the start addresses whose deposit no hop-0 transfer links to (`linked`: the links by memo)."""
    start_addresses = {start["address"] for start in starts}
    of_starts = [memo for address, memos in ethereum_memos(read_csv(memos_csv))[0].items()
                 if address in start_addresses for memo in memos]
    linked_deposits = {link["tron_tx"] for link in linked}
    missing = [memo for memo in of_starts if memo["tx_hash"] not in linked_deposits]
    print(f"  memos of the start list without a linked payout in the window: {len(missing)} of {len(of_starts)}, "
          f"memo USD {sum(float(memo['usd']) for memo in missing):,.0f}, to "
          f"{len({memo['destination'].split('/')[0].lower() for memo in missing})} addresses, "
          f"{min((memo['timestamp'] for memo in missing), default='')[:16]} to "
          f"{max((memo['timestamp'] for memo in missing), default='')[:16]} UTC")


def print_start_inflow(starts: list[dict], addresses: dict[str, dict], folders: Folders, downloads: Cache) -> None:
    """Everything the start addresses received after their first THORChain transfer, by kind of sender."""
    tokens = load_tokens(folders.tokens)
    bridge = {router.lower() for router in config.THORCHAIN_ROUTERS} | load_vaults(folders.data)
    inflow = inflow_of_start_addresses(starts, addresses, tokens, bridge, downloads)
    print("  everything the start addresses received from their first THORChain transfer to the end of the window "
          "(cached downloads): " + ", ".join(f"from {kind} USD {usd:,.0f}"
                                             for kind, usd in sorted(inflow.items(), key=lambda item: -item[1])))


def print_payout_delays(linked: list[dict]) -> None:
    """The minutes from the Tron deposit to THORChain's payout, for the payouts linked by their memo: the least, the
    median (for an even count the mean of the two middle values) and the most."""
    if linked:
        delay = sorted((datetime.fromisoformat(link["timestamp"].replace("Z", "+00:00"))
                        - datetime.fromisoformat(link["tron_time"].replace("Z", "+00:00"))).total_seconds() / 60
                       for link in linked)
        print(f"  linked payouts: delay after the Tron deposit min {delay[0]:.1f}, "
              f"median {statistics.median(delay):.1f}, max {delay[-1]:.1f} minutes; "
              f"{len({link['tron_tx'] for link in linked})} Tron deposits (memo USD "
              f"{sum(float(link['tron_usd']) for link in {link['tron_tx']: link for link in linked}.values()):,.0f}) "
              f"from {len({link['tron_src'] for link in linked})} Tron senders")


def print_trace(addresses: dict[str, dict], received: dict[str, float]) -> None:
    """THE TRACE: the addresses by role and hop, the traced wallets, and the edge of the trace (traced wallets not
    followed that received at least MIN_USD_TO_EXPAND)."""
    print(f"\nTHE TRACE: addresses by role and hop")
    for (role, hop), count in sorted(Counter((row["role"], row["hop"]) for row in addresses.values()).items()):
        print(f"  {role:9} hop {hop:>2}: {count}")
    traced = [row for row in addresses.values() if row["role"] == "traced"]
    print(f"  traced wallets: {len(traced)}, followed {sum(row['expanded'] == 'True' for row in traced)}, "
          f"incomplete downloads {sum(row['complete'] == 'False' for row in addresses.values())}")
    edge = [address for address, usd in received.items()
            if role_of(addresses, address) == "traced" and addresses[address]["expanded"] != "True"
            and usd >= config.MIN_USD_TO_EXPAND]
    print(f"  traced wallets not followed that received at least USD {config.MIN_USD_TO_EXPAND:,} (the edge of the "
          f"trace): {len(edge)}, USD {sum(received[address] for address in edge):,.0f}; by hop: "
          + ", ".join(f"{hop} {count}"
                      for hop, count in sorted(Counter(addresses[address]['hop'] for address in edge).items())))


def print_where_money_went(addresses: dict[str, dict], from_hop_1: list[dict]) -> None:
    """WHERE THE MONEY WENT: the transfers of hop 1 and later (`from_hop_1`) by the role of the receiver, the largest
    exits, and hop 1 alone."""
    print("\nWHERE THE MONEY WENT (transfers of hop 1 and later; a coin is counted again each time it moves)")
    by_role = defaultdict(float)
    for transfer in from_hop_1:
        by_role[role_and_exit_type(addresses, transfer["dst"])] += transfer["usd"]
    for role, usd in sorted(by_role.items(), key=lambda item: -item[1]):
        count = len({transfer["dst"] for transfer in from_hop_1
                     if role_and_exit_type(addresses, transfer["dst"]) == role})
        print(f"  into {role:18} USD {usd:>14,.0f}  ({count} addresses)")
    exits = defaultdict(float)
    for transfer in from_hop_1:
        if role_of(addresses, transfer["dst"]) == "exit":
            exits[transfer["dst"]] += transfer["usd"]
    print("  largest exits:")
    for address, usd in sorted(exits.items(), key=lambda item: -item[1])[:10]:
        print(f"    {short(address)}  USD {usd:>12,.0f}  hop {addresses[address]['hop']:>2}  "
              f"{addresses[address]['exit_type']:9} {addresses[address]['label'][:45]}")
    hop_1 = defaultdict(float)
    for transfer in from_hop_1:
        if transfer["hop"] == 1:
            hop_1[role_and_exit_type(addresses, transfer["dst"])] += transfer["usd"]
    print("  hop 1 only (paid by the start addresses): " + ", ".join(f"{role} USD {usd:,.0f}" for role, usd in
                                                                     sorted(hop_1.items(), key=lambda item: -item[1])))


def print_seeds_and_fbi_list(addresses: dict[str, dict], transfers: list[dict], fbi: set[str]) -> None:
    """SEEDS AND FBI LIST: the seeds the trail reached, how many of them and of all addresses are on the FBI's list,
    the transfers into seeds, and the other roles from seeds.csv or step 2."""
    seeds = [address for address, row in addresses.items() if row["role"] == "seed"]
    print(f"\nSEEDS AND FBI LIST: {len(seeds)} seeds reached, {sum(seed in fbi for seed in seeds)} of them on the FBI "
          f"list; FBI-listed addresses in the snapshot (any role): {sum(address in fbi for address in addresses)}")
    into = [transfer for transfer in transfers if role_of(addresses, transfer["dst"]) == "seed"]
    if into:
        per_seed = defaultdict(float)
        for transfer in into:
            per_seed[transfer["dst"]] += transfer["usd"]
        print(f"  {len(into)} transfers, USD {sum(transfer['usd'] for transfer in into):,.0f}, "
              f"{sum(float(transfer['amount']) for transfer in into if transfer['symbol'] == 'ETH'):,.4f} ETH; assets "
              f"{dict(Counter(transfer['symbol'] for transfer in into))}; by hop "
              f"{dict(sorted(Counter(transfer['hop'] for transfer in into).items()))}; "
              f"{min(transfer['timestamp'] for transfer in into)[:16]} to "
              f"{max(transfer['timestamp'] for transfer in into)[:16]} UTC; seeds with one transfer: "
              f"{sum(count == 1 for count in Counter(transfer['dst'] for transfer in into).values())}")
        print("  largest: " + ", ".join(f"{short(seed)} USD {usd:,.0f}"
                                        for seed, usd in sorted(per_seed.items(), key=lambda item: -item[1])[:5]))
    other = Counter(row["role"] for address, row in addresses.items()
                    if row["role"] in ("victim", "excluded", "attacker_contract", "funder"))
    print(f"  other roles from seeds.csv or step 2: {dict(other)}")


def print_payers_of_seeds(addresses: dict[str, dict], transfers: list[dict], received: dict[str, float],
                          funders_back: Path) -> None:
    """The wallets that paid the seeds: what they paid them and received in this trail, and their row of
    funders_back.csv where it has one."""
    paid = defaultdict(float)
    for transfer in transfers:
        if role_of(addresses, transfer["dst"]) == "seed":
            paid[transfer["src"]] += transfer["usd"]
    funder_rows = {row["funder"]: row for row in read_csv(funders_back)} if funders_back.exists() else {}
    print(f"  the payers of the seeds: {len(paid)} wallets "
          f"({dict(Counter(role_of(addresses, payer) for payer in paid))}); "
          f"they paid the seeds USD {sum(paid.values()):,.0f} and received USD "
          f"{sum(received.get(payer, 0) for payer in paid):,.0f} in this trail; "
          f"{sum(payer in funder_rows for payer in paid)} of them are in "
          f"{funders_back.parent.name}/{funders_back.name}:")
    for payer in sorted(paid, key=lambda payer: -paid[payer]):
        funder = funder_rows.get(payer, {})
        print(f"    {short(payer)}  hop {addresses[payer]['hop']}  paid seeds USD {paid[payer]:>10,.0f}  "
              f"received in this trail USD {received.get(payer, 0):>10,.0f}"
              + (f"  | funders_back: usd_in {float(funder['usd_in']):>10,.0f}, "
                 f"usd_bridge {float(funder['usd_bridge']):>10,.0f}, "
                 f"usd_other {float(funder['usd_other']):>10,.0f}" if funder else ""))


def print_thorchain_deposits(addresses: dict[str, dict], transfers: list[dict], case_folder: Path, memos_file: str,
                             blockscout: Blockscout, deposit_memos: Cache) -> None:
    """THORCHAIN DEPOSITS BY THE TRAIL: every transfer of hop 1 and later into a router or vault, with the target of
    its memo (deposit_memo), and the memos of --memos that name the same payout address."""
    bridges = ({router.lower() for router in config.THORCHAIN_ROUTERS}
               | {address for address, row in addresses.items() if row["label"] == "THORChain vault"})
    deposits = [transfer for transfer in transfers if transfer["hop"] >= 1 and transfer["dst"] in bridges]
    print(f"\nTHORCHAIN DEPOSITS BY THE TRAIL: {len(deposits)} transfers, "
          f"USD {sum(deposit['usd'] for deposit in deposits):,.0f}, "
          f"{len({deposit['tx_hash'] for deposit in deposits})} transactions (memo: one cached Blockscout call each)")
    memos_by_destination = defaultdict(list)
    for row in read_csv(case_folder / memos_file):
        memos_by_destination[row["destination"].split("/")[0].strip().lower()].append(row)
    for deposit in sorted(deposits, key=lambda deposit: deposit["timestamp"]):
        memo = deposit_memo(blockscout, deposit_memos, deposit["tx_hash"])
        parsed = parse_memo(memo) if memo else {}
        destination = parsed.get("payout_address", "")
        print(f"    {deposit['timestamp'][:16]}  {short(deposit['src'])} ({addresses[deposit['src']]['hop']}) -> "
              f"{short(deposit['dst'])}  {float(deposit['amount']):,.4f} {deposit['symbol']}  "
              f"USD {deposit['usd']:,.0f}  to {parsed.get('target_asset', '') or '?'} {destination[:10]}"
              f"{' (in this snapshot: ' + role_of(addresses, destination.lower()) + ')'
                 if destination.lower() in addresses else ''}"
              + (f" (also named in {len(memos_by_destination[destination.lower()])} memos of "
                 f"{memos_file.split('/')[0]}, "
                 f"USD {sum(float(memo['usd']) for memo in memos_by_destination[destination.lower()]):,.0f}, "
                 f"{min(memo['timestamp'] for memo in memos_by_destination[destination.lower()])[:16]} to "
                 f"{max(memo['timestamp'] for memo in memos_by_destination[destination.lower()])[:16]})"
                 if destination.lower() in memos_by_destination else ""))


def print_overlap(addresses: dict[str, dict], not_in_addresses: dict[str, dict], received: dict[str, float],
                  from_hop_1: list[dict], not_in: str) -> None:
    """OVERLAP WITH --not-in: the addresses in both snapshots by their two roles, the largest traced ones, and what the
    trail paid into addresses of that snapshot."""
    both = [address for address in addresses if address in not_in_addresses]
    print(f"\nOVERLAP WITH {not_in}: {len(both)} of {len(addresses)} addresses are in both")
    for (role_here, role_there), count in Counter((addresses[address]["role"], not_in_addresses[address]["role"])
                                                  for address in both).most_common():
        print(f"  here {role_here:8} there {role_there:8} {count}")
    traced_in_both = [address for address in both if addresses[address]["role"] == "traced"]
    for address in sorted(traced_in_both, key=lambda address: -received.get(address, 0))[:10]:
        print(f"    traced here: {short(address)}  received USD {received.get(address, 0):>12,.0f} here; there role "
              f"{not_in_addresses[address]['role']}, hop {not_in_addresses[address]['hop']}, "
              f"{not_in_addresses[address]['exit_type']} {not_in_addresses[address]['label'][:30]}")
    paid_into = [transfer for transfer in from_hop_1 if transfer["dst"] in not_in_addresses]
    print(f"  transfers of the trail into addresses of {not_in}: {len(paid_into)}, "
          f"USD {sum(transfer['usd'] for transfer in paid_into):,.0f}"
          f" (into its exits USD "
          f"{sum(row['usd'] for row in paid_into if not_in_addresses[row['dst']]['role'] == 'exit'):,.0f}, "
          f"its seeds USD "
          f"{sum(row['usd'] for row in paid_into if not_in_addresses[row['dst']]['role'] == 'seed'):,.0f}, "
          f"its traced wallets USD "
          f"{sum(row['usd'] for row in paid_into if not_in_addresses[row['dst']]['role'] == 'traced'):,.0f})")


def print_late(addresses: dict[str, dict], transfers: list[dict]) -> None:
    """The transfers from binance.LATE_FROM on ("AFTER 4 NOV 2026 20:00 UTC"): by hop and day, their receivers by role,
    and the ten largest. The times are compared as text, with LATE_FROM without its final Z."""
    late = [transfer for transfer in transfers if transfer["timestamp"] >= LATE_FROM.removesuffix("Z")]
    print(f"\nAFTER 4 NOV 2026 20:00 UTC: {len(late)} transfers, USD {sum(transfer['usd'] for transfer in late):,.0f}")
    if late:
        print("  by hop: " + ", ".join(f"{hop} {count}"
                                       for hop, count in sorted(Counter(transfer["hop"] for transfer in late).items()))
              + "; by day: " + ", ".join(f"{day} {count}" for day, count in
                                         sorted(Counter(transfer["timestamp"][:10] for transfer in late).items())))
        print(f"  senders {len({transfer['src'] for transfer in late})}, receivers by role: "
              + ", ".join(f"{role} {count}"
                          for role, count in Counter(role_of(addresses, transfer['dst']) for transfer in late).items()))
        for transfer in sorted(late, key=lambda transfer: -transfer["usd"])[:10]:
            print(f"    {transfer['timestamp'][:16]}  {short(transfer['src'])} -> {short(transfer['dst'])} "
                  f"({role_of(addresses, transfer['dst'])} {addresses.get(transfer['dst'], {}).get('exit_type', '')})  "
                  f"{float(transfer['amount']):,.4f} {transfer['symbol']}  USD {transfer['usd']:,.0f}  "
                  f"hop {transfer['hop']}")


def print_elliptic(addresses: dict[str, dict], starts: list[dict], not_in_addresses: dict[str, dict],
                   elliptic_list: set[str] | None, list_name: str, not_in: str) -> None:
    """ELLIPTIC'S LIST: how many start addresses, addresses of each role and traced wallets that the --not-in
    snapshot does not hold are on it; or that there is no file (None), or no Ethereum address in it."""
    note = ("; file not found" if elliptic_list is None else "" if elliptic_list
            else "; no Ethereum address in the file")
    print(f"\nELLIPTIC'S LIST ({list_name}, {len(elliptic_list or ())} Ethereum addresses{note})")
    if elliptic_list:
        start_addresses = [start["address"] for start in starts]
        print(f"  start addresses on it: {sum(address in elliptic_list for address in start_addresses)} of "
              f"{len(start_addresses)}; followed ones: "
              f"{sum(address in elliptic_list for address in start_addresses
                     if addresses.get(address, {}).get('expanded') == 'True')} of "
              f"{sum(addresses.get(address, {}).get('expanded') == 'True' for address in start_addresses)}")
        print("  all addresses of the snapshot on it, by role: " + ", ".join(
            f"{role} {sum(address in elliptic_list for address in addresses if addresses[address]['role'] == role)} of "
            f"{sum(addresses[address]['role'] == role for address in addresses)}"
            for role in sorted({row['role'] for row in addresses.values()})))
        traced_not_in = [address for address in addresses
                         if addresses[address]["role"] == "traced" and address not in not_in_addresses]
        print(f"  traced wallets not in {not_in}: {sum(address in elliptic_list for address in traced_not_in)} of "
              f"{len(traced_not_in)} on it")


def summary(folders: Folders, case_folder: Path, snapshot: Path, memos_file: str, not_in: str, elliptic: Path,
            funders_back: Path, blockscout: Blockscout, caches: SummaryCaches) -> None:
    """Prints the numbers of a finished run. API calls only for the memos of THORChain deposits (cached)."""
    addresses = {row["address"]: row for row in read_csv(snapshot / "addresses.csv")}
    transfers = read_transfers(snapshot / "transfers.csv")
    starts = read_csv(snapshot / "start_list.csv")
    links = read_csv(snapshot / "thorchain_out_links.csv")
    info = json.loads((snapshot / "run_info.json").read_text())
    fbi = {row["address"].lower() for row in read_csv(folders.seeds / FBI_LIST)}
    not_in_addresses = {row["address"]: row for row in read_csv(case_folder / not_in / "addresses.csv")}
    elliptic_list = elliptic_addresses(elliptic)

    print_start_list(snapshot.name, info, starts)
    print_hop_zero(transfers, addresses)
    print_payout_memos(links, case_folder / memos_file.split("/")[0] / "transfers.csv")
    linked = [link for link in links if link["status"] == "tron_memo"]
    print_memos_without_payout(linked, starts, case_folder / memos_file)
    print_start_inflow(starts, addresses, folders, caches.transfers)
    print_payout_delays(linked)
    received = received_through_trail(transfers)
    print_trace(addresses, received)
    from_hop_1 = [transfer for transfer in transfers if transfer["hop"] >= 1]
    print_where_money_went(addresses, from_hop_1)
    print_seeds_and_fbi_list(addresses, transfers, fbi)
    print_payers_of_seeds(addresses, transfers, received, funders_back)
    print_thorchain_deposits(addresses, transfers, case_folder, memos_file, blockscout, caches.deposit_memos)
    print_overlap(addresses, not_in_addresses, received, from_hop_1, not_in)
    print_late(addresses, transfers)
    print_elliptic(addresses, starts, not_in_addresses, elliptic_list, elliptic.name, not_in)
    print(f"\nAPI calls of this summary: {blockscout.calls} (memos of THORChain deposits not cached yet)")
