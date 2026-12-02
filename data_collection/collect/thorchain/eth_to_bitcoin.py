"""Deposits from Ethereum into THORChain linked to their payouts on Bitcoin (link_thorchain.py).

The memos of the deposits come from the senders' own transactions; a swap memo names the chain and the address of the
payout, and a Bitcoin payout carries OUT:<hash of the deposit> in its OP_RETURN, so each link is an exact match. Also
the vaults, the refunds on Ethereum and the start list of a Bitcoin trace (thorchain_payouts.csv).

Reads the snapshot's run_info.json, transfers.csv and addresses.csv; downloads through the Linker
(collect/thorchain/linker.py, kept in <snapshot>/cache/thorchain/). Writes thorchain_links.csv, thorchain_payouts.csv,
thorchain_vaults.csv and thorchain_info.json into the snapshot folder; nothing with --deposit or --limit.
link_thorchain.py calls run(args, blockscout, bitcoin, folders).
"""
from __future__ import annotations

import argparse
import json
import time
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from collect import config, fields
from collect.api.bitcoin import BitcoinApis
from collect.api.blockscout import Blockscout
from collect.domain import BTC_ADDRESS, SAT, iso_of, now_iso, unix
from collect.folders import Folders
from collect.snapshots import newest_snapshot
from collect.thorchain.linker import Linker, LinkerCaches, first_confirmed, payouts_in
from collect.thorchain.memos import OUT_MEMO, REFUND_MEMO, VAULT_MEMO_TYPES, memo_type, parse_memo


def status_of(row: dict, payouts: list[dict], refunds: list[dict], follow: set[str], incomplete: set[str]) -> str:
    """The status of a deposit in thorchain_links.csv: linked to payouts or refunds, or why it is not."""
    if payouts and refunds:
        return "linked_and_refund"
    if payouts:
        return "linked"
    if refunds:
        return "refunded"
    if not row["memo"]:
        return "no_memo"
    if row["memo_type"] != "swap":
        return "not_a_swap"
    if row["target_kind"] != "layer1":
        return "stays_on_thorchain"
    if row["target_chain"] not in follow:
        return "target_not_followed"
    if not BTC_ADDRESS.match(row["payout_address"]):
        return "not_a_bitcoin_address"
    if row["payout_address"] in incomplete:
        return "payout_history_incomplete"
    return "no_payout_found"


@dataclass(frozen=True, slots=True)
class Deposits:
    """What the transfers into THORChain show: the memo of each transaction, the vaults, and the deposits to link."""
    memos: dict[str, dict]          # transaction hash -> its deposit record (Linker: memo, vault, asset ...)
    named: Counter                  # vault -> the number of deposits through a router that name it
    router_of: dict[str, str]       # vault -> the router of a deposit that names it
    vault_memo_senders: Counter     # address -> the number of its router calls with a vault memo (out, refund ...)
    vaults: set[str]                # the vaults: named in a deposit or sender of a vault memo
    out_of_vaults: pd.DataFrame     # the vaults' own router calls, with their memo: not deposits
    into_vaults: pd.DataFrame       # the transfers straight into a vault from outside
    deposits: pd.DataFrame          # the deposits to link, in time order, with via (router or vault) and memo


@dataclass(frozen=True, slots=True)
class Payouts:
    """What the payouts on Bitcoin and the refunds on Ethereum show, each by the hash of its deposit."""
    bitcoin: dict[str, list[dict]]      # Bitcoin transactions that pay out a deposit (OUT:<hash>)
    incomplete: set[str]                # payout addresses whose Bitcoin history is incomplete
    refunds: dict[str, list[dict]]      # router transfers back to the sender (REFUND:<hash>)
    ethereum: dict[str, list[dict]]     # router payouts to the sender on Ethereum (OUT:<hash>)
    refunds_unchecked: set[str]         # senders whose refunds could not be read completely


def print_unknown_routers(addresses: pd.DataFrame, routers: set[str]) -> None:
    """Warns of addresses that the snapshot labels THORChain and that config.THORCHAIN_ROUTERS does not list."""
    unknown = [address for address in addresses.index[addresses.label.str.contains("thorchain", case=False)]
               if address not in routers]
    if unknown:
        print(f"! addresses labelled THORChain that are not in config.THORCHAIN_ROUTERS: {', '.join(unknown)}")


def add_memos(linker: Linker, records: dict[str, dict], senders: list[str], hashes: pd.Series, label: str) -> None:
    """The memos of these transfers, by transaction hash in `records`: from the senders' own transactions, else from
    each transaction read alone."""
    linker.read_memos(senders, records, label)
    for tx_hash in hashes:
        if not records.get(tx_hash, {}).get("memo"):
            records[tx_hash] = linker.one_deposit(tx_hash)


def deposits_and_vaults(linker: Linker, transfers: pd.DataFrame, into_routers: pd.DataFrame, routers: set[str],
                        deposit: str | None, limit: int | None) -> Deposits:
    """The memos of everything paid into a router (`into_routers`); from them the vaults; then the transfers straight
    into vaults. The deposits are the router transfers of senders that are not vaults and the transfers into a vault
    from outside; --deposit keeps those whose hash starts with it, --limit the first ones."""
    records = {}
    add_memos(linker, records, sorted(into_routers.src.unique()), into_routers.tx_hash.str.lower(), "router")
    into_routers = into_routers.assign(memo=into_routers.tx_hash.str.lower().map(
        lambda tx_hash: records.get(tx_hash, {}).get("memo", "")))
    named = Counter(records[tx_hash]["vault"] for tx_hash in into_routers.tx_hash.str.lower()
                    if records.get(tx_hash, {}).get("vault"))
    router_of = {records[tx_hash]["vault"]: dst
                 for tx_hash, dst in zip(into_routers.tx_hash.str.lower(), into_routers.dst)
                 if records.get(tx_hash, {}).get("vault")}
    vault_memo_senders = Counter(into_routers.src[into_routers.memo.map(memo_type).isin(VAULT_MEMO_TYPES)])
    vaults = set(named) | set(vault_memo_senders)
    out_of_vaults = into_routers[into_routers.src.isin(vaults)]
    into_vaults = transfers[transfers.dst.isin(vaults) & ~transfers.src.isin(vaults) & ~transfers.src.isin(routers)]
    add_memos(linker, records, sorted(set(into_vaults.src) - set(into_routers.src)), into_vaults.tx_hash.str.lower(),
              "vault")
    deposits = pd.concat([into_routers[~into_routers.src.isin(vaults)].assign(via="router"),
                          into_vaults.assign(via="vault")]).sort_values(["timestamp", "tx_hash"])
    deposits = deposits.assign(memo=deposits.tx_hash.str.lower().map(
        lambda tx_hash: records.get(tx_hash, {}).get("memo", "")))
    if deposit:
        deposits = deposits[deposits.tx_hash.str.lower().str.startswith(deposit.lower())]
    elif limit:
        deposits = deposits.head(limit)
    return Deposits(records, named, router_of, vault_memo_senders, vaults, out_of_vaults, into_vaults, deposits)


def print_deposits(found: Deposits, blockscout: Blockscout) -> None:
    """The vaults, the vaults' own router calls by memo type, and the deposits by the way they went in."""
    vaults, named, vault_memo_senders = found.vaults, found.named, found.vault_memo_senders
    out_of_vaults, deposits = found.out_of_vaults, found.deposits
    print(f"  vaults: {len(vaults)} ({len(named)} named in router deposits, {len(vault_memo_senders)} sent vault memos)")
    print(f"  not deposits, the vaults' own router calls: {len(out_of_vaults)} transfers, "
          f"USD {out_of_vaults.usd.sum():,.0f} "
          f"(" + ", ".join(f"{kind or '?'} {count}"
                           for kind, count in Counter(out_of_vaults.memo.map(memo_type)).most_common()) + ")")
    print(f"  deposits: {int((deposits.via == 'router').sum())} through a router "
          f"(USD {deposits.usd[deposits.via == 'router'].sum():,.0f}) and "
          f"{int((deposits.via == 'vault').sum())} straight into a vault "
          f"(USD {deposits.usd[deposits.via == 'vault'].sum():,.0f}), "
          f"from {deposits.src.nunique()} senders; memos found for {int((deposits.memo != '').sum())}; "
          f"{blockscout.calls} Blockscout calls", flush=True)


def deposit_rows(deposits: pd.DataFrame, records: dict[str, dict], router_of: dict[str, str]) -> list[dict]:
    """One row of thorchain_links.csv per deposit: the transfer, its router (for a transfer straight into a vault, the
    router of the deposits that name the vault), its vault, and its memo with the memo's fields."""
    rows = []
    for deposit in deposits.itertuples():
        record = records.get(deposit.tx_hash.lower(), {})
        rows.append({"eth_tx": deposit.tx_hash.lower(), "timestamp": deposit.timestamp, "block": deposit.block,
                     "sender": deposit.src,
                     "router": deposit.dst if deposit.via == "router" else router_of.get(deposit.dst, ""),
                     "via": deposit.via, "symbol": deposit.symbol, "amount": deposit.amount, "usd": deposit.usd,
                     "to": deposit.dst,
                     "vault": record.get("vault", "") or (deposit.dst if deposit.via == "vault" else ""),
                     "memo": record.get("memo", ""), **parse_memo(record.get("memo", ""))})
    return rows


def wanted_payouts(rows: list[dict], follow: set[str]) -> dict[str, list[dict]]:
    """The deposits whose memo asks for a swap paid out on a followed layer-1 chain to a Bitcoin address, by that
    address."""
    wanted = defaultdict(list)
    for row in rows:
        if (row["memo_type"] == "swap" and row["target_kind"] == "layer1" and row["target_chain"] in follow
                and BTC_ADDRESS.match(row["payout_address"])):
            wanted[row["payout_address"]].append(row)
    return wanted


def bitcoin_payouts(linker: Linker, wanted: dict[str, list[dict]]) -> tuple[dict[str, list[dict]], set[str]]:
    """The Bitcoin payouts of the deposits, by deposit hash, from the history of each payout address back to an hour
    before its first deposit; and the payout addresses whose history is incomplete."""
    payouts, incomplete, started = defaultdict(list), set(), time.time()
    for i, (address, deposits) in enumerate(sorted(wanted.items()), 1):
        history = linker.payout_history(address, min(unix(deposit["timestamp"]) for deposit in deposits) - 3600)
        if not history["complete"]:
            incomplete.add(address)
        for tx_hash, payout in payouts_in(history, address, {deposit["eth_tx"] for deposit in deposits}, "0x"):
            payouts[tx_hash].append(payout)
        if i % 50 == 0 or i == len(wanted):
            minutes_left = (time.time() - started) / i * (len(wanted) - i) / 60
            print(f"  payouts: {i}/{len(wanted)} payout addresses, {len(payouts)} deposits linked, "
                  f"{linker.bitcoin.calls} Bitcoin API calls, {time.time() - linker.started:.0f} s, "
                  f"about {minutes_left:.0f} min left", flush=True)
    return payouts, incomplete


def ethereum_refunds(linker: Linker,
                     deposits: pd.DataFrame) -> tuple[dict[str, list[dict]], dict[str, list[dict]], set[str]]:
    """The transfers from a router back to the senders of the deposits, by the deposit hash their memo names: refunds
    (REFUND:) and payouts on Ethereum (OUT:); and the senders whose refunds could not be read completely."""
    senders = sorted(deposits.src.unique())
    token_senders = set(deposits.src[deposits.kind == "token"])
    refunds, eth_outs, refunds_unchecked = defaultdict(list), defaultdict(list), set()
    for i, sender in enumerate(senders, 1):
        read = linker.refunds(sender, sender in token_senders)
        if not read["complete"]:
            refunds_unchecked.add(sender)
        for item in read["items"]:
            for pattern, target in ((REFUND_MEMO, refunds), (OUT_MEMO, eth_outs)):
                match = pattern.match(item["memo"])
                if match:
                    target["0x" + match.group(1).lower()].append(item)
        if i % 50 == 0 or i == len(senders):
            print(f"  refunds: {i}/{len(senders)} senders, {sum(map(len, refunds.values()))} refunds, "
                  f"{linker.blockscout.calls} Blockscout calls, {time.time() - linker.started:.0f} s", flush=True)
    return refunds, eth_outs, refunds_unchecked


def link_columns(row: dict, payouts: list[dict], refunds: list[dict], eth_outs: list[dict], follow: set[str],
                 incomplete: set[str]) -> dict:
    """The columns of thorchain_links.csv that the Bitcoin payouts (in time order), the refunds and the payouts on
    Ethereum of one deposit fill; the time of the first payout and the delay are those of the first confirmed one."""
    btc = sum(value for payout in payouts for _, value in payout["outs"]) / SAT
    first = first_confirmed(payouts)
    return dict(status=status_of(row, payouts, refunds, follow, incomplete),
                btc_txids="|".join(payout["txid"] for payout in payouts),
                n_payouts=len(payouts), btc=round(btc, 8) if payouts else "",
                first_payout_at=iso_of(first) if first else "",
                delay_minutes=round((first - unix(row["timestamp"])) / 60, 1) if first else "",
                refund_txs="|".join(refund["tx"] for refund in refunds),
                refund_amount=round(sum(refund["amount"] for refund in refunds), 8) if refunds else "",
                eth_out_txs="|".join(out["tx"] for out in eth_outs))


def payout_rows(row: dict, payouts: list[dict]) -> list[dict]:
    """One row of thorchain_payouts.csv per output that the Bitcoin payouts of a deposit pay to its address."""
    return [{"eth_tx": row["eth_tx"], "sender": row["sender"], "router": row["router"], "address": payout["address"],
             "txid": payout["txid"], "vout": vout, "btc": value / SAT,
             "block_time": iso_of(payout["block_time"]) if payout["block_time"] else "",
             "block": payout["block"], "source_label": "THORChain vault (OUT: payout)"}
            for payout in payouts for vout, value in payout["outs"]]


def link(rows: list[dict], paid: Payouts, follow: set[str]) -> tuple[list[dict], list[dict]]:
    """The deposit rows with their payouts and refunds filled in (thorchain_links.csv), and the rows of
    thorchain_payouts.csv."""
    links, out_rows = [], []
    for row in rows:
        tx_hash = row["eth_tx"]
        payouts, refunds = (sorted(paid.bitcoin.get(tx_hash, []), key=lambda payout: (payout["block_time"] or 0,
                                                                                      payout["txid"])),
                            paid.refunds.get(tx_hash, []))
        links.append({**row, **link_columns(row, payouts, refunds, paid.ethereum.get(tx_hash, []), follow,
                                            paid.incomplete)})
        out_rows += payout_rows(row, payouts)
    return links, out_rows


def vault_rows(found: Deposits, addresses: pd.DataFrame) -> list[dict]:
    """One row of thorchain_vaults.csv per vault: how it was found, its role in the snapshot, its own router calls and
    the transfers straight into it."""
    out_of_vaults, into_vaults = found.out_of_vaults, found.into_vaults
    rows = []
    for vault in sorted(found.vaults):
        own_calls, direct = out_of_vaults[out_of_vaults.src == vault], into_vaults[into_vaults.dst == vault]
        rows.append({"vault": vault, "named_in_deposits": found.named.get(vault, 0),
                     "sent_vault_memos": found.vault_memo_senders.get(vault, 0),
                     "role_in_snapshot": addresses.role.get(vault, ""), "router_calls": len(own_calls),
                     "router_calls_usd": round(own_calls.usd.sum(), 2), "direct_deposits": len(direct),
                     "direct_deposits_usd": round(direct.usd.sum(), 2)})
    return rows


def print_summary(links: pd.DataFrame, payouts: pd.DataFrame, vaults: pd.DataFrame, paid: Payouts,
                  linker: Linker) -> None:
    """The deposits by router and by status, their targets, the linked payouts with their delay, the refunds, the
    vaults by their role in the snapshot, and the API calls."""
    for router, group in links.groupby("router"):
        print(f"  router {router}: {len(group)} deposits, USD {group.usd.sum():,.0f}, "
              f"linked {int(group.status.str.startswith('linked').sum())}")
    print(f"\n{len(links)} deposits, USD {links.usd.sum():,.0f}:")
    for status, group in links.groupby("status"):
        print(f"  {status:26} {len(group):6d} deposits  USD {group.usd.sum():>15,.0f}  "
              f"({group.usd.sum() / max(links.usd.sum(), 1):.1%})")
    print("  targets: " + ", ".join(f"{target or '?'} {count}" for target, count in Counter(
        asset if kind == "swap" else f"({kind or 'no memo'})"
        for asset, kind in zip(links.target_asset, links.memo_type)).most_common(8)))
    linked = links[links.status.str.startswith("linked")]
    if len(linked):
        delays = pd.to_numeric(linked.delay_minutes)
        print(f"  linked: {len(linked)} deposits (USD {linked.usd.sum():,.0f}) -> {payouts.txid.nunique()} Bitcoin "
              f"payout transactions, {payouts.btc.sum():,.4f} BTC to {payouts.address.nunique()} addresses; more than "
              f"one payout: {int((linked.n_payouts > 1).sum())}; delay minutes min {delays.min():.0f}, "
              f"median {delays.median():.0f}, max {delays.max():.0f}")
    print(f"  refunds: {sum(map(len, paid.refunds.values()))} on {len(paid.refunds)} deposits; payouts on Ethereum to "
          f"the sender: {len(paid.ethereum)}; payout addresses with an incomplete history: {len(paid.incomplete)}; "
          f"senders whose refunds could not be checked completely: {len(paid.refunds_unchecked)}")
    print(f"  vaults with a role in the snapshot: " + ", ".join(
        f"{role or '(not in it)'} {count}" for role, count in vaults.role_in_snapshot.value_counts().items()))
    print(f"  API calls: Blockscout {linker.blockscout.calls}, Bitcoin API {linker.bitcoin.calls}; "
          f"{time.time() - linker.started:.0f} s")


def run_record(snapshot: Path, info: dict, linker: Linker, transfers_into_routers: int, found: Deposits,
               paid: Payouts, links: pd.DataFrame, payouts: pd.DataFrame) -> dict:
    """thorchain_info.json: the window, the settings and the API calls of the run, and the counts of the links."""
    out_of_vaults = found.out_of_vaults
    return {"snapshot": snapshot.name, "window_start": info["start"], "window_end": info["end"],
            "finished_at": now_iso(), "seconds": round(time.time() - linker.started),
            "blockscout_calls": linker.blockscout.calls, "bitcoin_api_calls": linker.bitcoin.calls,
            "bitcoin_api_answers": linker.bitcoin.answers_by_api,
            "transfers_into_routers": transfers_into_routers,
            "vaults": len(found.vaults), "vault_router_calls": len(out_of_vaults),
            "vault_router_calls_usd": round(float(out_of_vaults.usd.sum()), 2),
            "vault_router_calls_by_memo": dict(Counter(out_of_vaults.memo.map(memo_type))),
            "deposits": len(links), "deposits_usd": round(float(links.usd.sum()), 2),
            "deposits_by_via": {via: int(count) for via, count in links.via.value_counts().items()},
            "by_status": {status: int(count) for status, count in links.status.value_counts().items()},
            "usd_by_status": {status: round(float(usd), 2)
                              for status, usd in links.groupby("status").usd.sum().items()},
            "payout_transactions": int(payouts.txid.nunique()), "payout_btc": round(float(payouts.btc.sum()), 8),
            "payout_addresses": int(payouts.address.nunique()), "payout_histories_incomplete": len(paid.incomplete),
            "senders_refunds_unchecked": sorted(paid.refunds_unchecked),
            "settings": {name: getattr(config, name) for name in ("THORCHAIN_ROUTERS", "THORCHAIN_FOLLOW_CHAINS",
                                                                  "MAX_PAGES", "BITCOIN_API", "BITCOIN_API_FALLBACK",
                                                                  "ETH_PRICE_USD")}}


def run(args: argparse.Namespace, blockscout: Blockscout, bitcoin: BitcoinApis, folders: Folders) -> None:
    """link_thorchain.py with its parsed options."""
    case_folder = folders.case(args.case)
    snapshot = case_folder / args.snapshot if args.snapshot else newest_snapshot(case_folder, "until")
    info = json.loads((snapshot / "run_info.json").read_text())
    transfers = pd.read_csv(snapshot / "transfers.csv", dtype={"src": str, "dst": str, "token": str, "idx": str})
    addresses = pd.read_csv(snapshot / "addresses.csv", dtype=str).fillna("").set_index("address")
    routers = {router.lower() for router in config.THORCHAIN_ROUTERS}
    follow = {chain.upper() for chain in config.THORCHAIN_FOLLOW_CHAINS}
    print_unknown_routers(addresses, routers)
    test = bool(args.deposit or args.limit)
    linker = Linker(info["start"], info["end"], blockscout, bitcoin, LinkerCaches.in_snapshot(snapshot))

    # 1. memos of everything paid into a router; from them the vaults; then the transfers straight into vaults
    into_routers = transfers[transfers.dst.isin(routers)]
    print(f"{snapshot.name}: {len(into_routers)} transfers into THORChain routers, USD {into_routers.usd.sum():,.0f}, "
          f"from {into_routers.src.nunique()} senders; following payouts on {', '.join(sorted(follow))}"
          + ("  (TEST: writes nothing)" if test else ""))
    found = deposits_and_vaults(linker, transfers, into_routers, routers, args.deposit, args.limit)
    print_deposits(found, blockscout)
    rows = deposit_rows(found.deposits, found.memos, found.router_of)
    # 2. payouts on Bitcoin; 3. refunds and payouts on Ethereum
    bitcoin_paid, incomplete = bitcoin_payouts(linker, wanted_payouts(rows, follow))
    refunds, eth_outs, refunds_unchecked = ethereum_refunds(linker, found.deposits)
    paid = Payouts(bitcoin_paid, incomplete, refunds, eth_outs, refunds_unchecked)

    link_list, payout_list = link(rows, paid, follow)
    links = pd.DataFrame(link_list, columns=fields.THORCHAIN_LINKS)
    payouts = pd.DataFrame(payout_list, columns=fields.THORCHAIN_PAYOUTS)
    vaults = pd.DataFrame(vault_rows(found, addresses), columns=fields.THORCHAIN_VAULTS)
    print_summary(links, payouts, vaults, paid, linker)
    if test:
        columns = ["eth_tx", "via", "symbol", "amount", "memo", "status", "btc_txids", "btc", "delay_minutes",
                   "refund_txs"]
        print(links[columns].head(40).to_string(index=False, max_colwidth=60))
        print("TEST run: nothing written")
        return
    links.to_csv(snapshot / "thorchain_links.csv", index=False)
    payouts.to_csv(snapshot / "thorchain_payouts.csv", index=False)
    vaults.to_csv(snapshot / "thorchain_vaults.csv", index=False)
    record = run_record(snapshot, info, linker, len(into_routers), found, paid, links, payouts)
    (snapshot / "thorchain_info.json").write_text(json.dumps(record, indent=2))
    print(f"wrote thorchain_links.csv, thorchain_payouts.csv, thorchain_vaults.csv, thorchain_info.json in {snapshot}")
    print(f"next: python step2_trace_bitcoin.py {args.case} --start-from {snapshot.name}/thorchain_payouts.csv "
          f"--tag thorchain")
