"""The printed summary of find_recoveries.py: the token transfers out of the trail by who moved them and how, what
reached 0xd45e... (most likely Binance's collection address) and went on to 0x690c3e..., and the comparison with the
USDT and USDC that Tether and Circle froze. Like the check, it is made for the case binance: the two addresses are
binance.COLLECTOR and binance.HOT_WALLET.

It reads the classified rows (one per transfer, the columns of recoveries.csv), and through the Finder the roles and
tags of addresses and step 2's cache of the victims' transfers. From the case folder it reads freezes.csv and the
newest Ethereum run of holdings_log.csv. The sections, in printed order: the candidates; A, out of the trail inside the
window; every transfer of the kinds in LISTED_KINDS; the service moves before a wallet's first freeze; the fake tokens;
B, the first legs of the take-backs; C, per token along the way; D, into and out of 0xd45e...; E, against the frozen
amounts.

checks/recoveries.py calls summary(finder, recoveries) after it has written recoveries.csv. This module writes no
file: it prints, and returns the numbers of section E for recoveries_info.json.
"""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pandas as pd

from collect.binance import COLLECTOR, HOT_WALLET
from collect.domain import short

if TYPE_CHECKING:
    from collect.checks.recoveries import Finder

# the kinds whose transfers are listed one by one, in this order
LISTED_KINDS = ["taken back", "minted", "returned after a take-back", "sent in from outside our trail", "not judged",
                "moved through a service", "other party, other", "moved by a wallet of the trail", "not looked up"]


def money(value: float | None) -> str:
    """A USD amount in whole dollars, '-' for no value (None or NaN)."""
    return f"{value:,.0f}" if value == value and value is not None else "-"


def table_by(rows: pd.DataFrame, by: list[str]) -> str:
    """Transfers, transactions, wallets and USD per group as a printed table: usd at the fixed prices of the listed
    tokens, usd_now at Blockscout's current rates of the unlisted ones."""
    table = rows.groupby(by).agg(transfers=("tx_hash", "size"), txs=("tx_hash", "nunique"), wallets=("src", "nunique"),
                                 usd=("usd", "sum"),
                                 usd_now=("usd_blockscout_now", lambda values: pd.to_numeric(values).sum()))
    table["usd"], table["usd_now"] = table.usd.map(money), table.usd_now.map(money)
    return table.to_string()


def transfer_line(row: Any) -> str:
    """One row as a printed line: time, token, amount and USD; who held it and where it went; who sent the
    transaction and which contract it called."""
    token_info = row.tinfo if isinstance(row.tinfo, dict) else {}
    now = row.usd_blockscout_now
    now = f", now USD {money(now)}" if isinstance(now, (int, float)) and now == now else ""
    return (f"   {row.timestamp[:16]} {str(row.symbol)[:12]:>12} {row.amount:>20,.2f} usd {money(row.usd):>12} "
            f"[{row.token_note}{', holders ' + str(token_info.get('holders')) if token_info else ''}{now}] "
            f"{short(row.src)} ({row.src_role}{'; ' + row.src_tags if row.src_tags else ''}) -> {short(row.dst)} "
            f"({row.dst_role}) | sent by {short(row.tx_sender)} ({row.tx_sender_role}), called {short(row.called)} "
            f"{row.called_name} {'{' + row.called_tags + '} ' if row.called_tags else ''}{row.method} "
            f"| {row.tx_hash[:12]}{'' if row.in_window else ' | after the window'}")


# ---------- which rows ----------

def taken_back_rows(recoveries: pd.DataFrame, holders: set[str]) -> pd.DataFrame:
    """The first legs of the take-backs: rows of kind taken back out of a seed or traced wallet."""
    return recoveries[(recoveries.kind == "taken back") & recoveries.src.isin(holders)]


def collector_rows(recoveries: pd.DataFrame) -> pd.DataFrame:
    """The rows into or out of 0xd45e..., without the fake tokens."""
    collector = recoveries[(recoveries.dst == COLLECTOR) | (recoveries.src == COLLECTOR)]
    return collector[collector.kind != "address poisoning (fake token)"]


def token_amounts(text: str) -> dict[str, float]:
    """The amount per symbol in the tokens column of holdings_log.csv ("USDT 1,234.5; USDC 10")."""
    amounts = {}
    for part in filter(None, (piece.strip() for piece in text.split(";"))):
        symbol, _, amount = part.rpartition(" ")
        amounts[symbol] = float(amount.replace(",", ""))
    return amounts


def frozen_amounts(case_folder: Path) -> tuple[dict[str, float], int, str]:
    """What the addresses of freezes.csv hold of the token of each issuer that froze them, in the newest Ethereum run
    of holdings_log.csv: the amount per issuer, the number of addresses that hold some, and the time of that run."""
    freezes = pd.read_csv(case_folder / "freezes.csv", dtype=str)
    holdings = pd.read_csv(case_folder / "holdings_log.csv", dtype=str).fillna("")
    holdings = holdings[holdings.chain == "ethereum"]
    last = holdings.checked_at.max()
    holdings = holdings[holdings.checked_at == last]
    issuers = freezes.groupby("address").issuer.agg(set).to_dict()
    frozen = defaultdict(float)
    holding_frozen = 0
    for row in holdings.itertuples():
        amounts = token_amounts(row.tokens)
        held = {symbol: amounts.get(symbol, 0) for symbol in issuers.get(row.address, ())}
        holding_frozen += any(amount > 0 for amount in held.values())
        for symbol, amount in held.items():
            frozen[symbol] += amount
    return frozen, holding_frozen, last


# ---------- the sections ----------

def print_candidates(recoveries: pd.DataFrame) -> None:
    """How many rows, from which source, inside or after the window, and by mover."""
    print(f"\n== candidates: {len(recoveries)} transfers in {recoveries.tx_hash.nunique()} transactions")
    print(recoveries.groupby("source").size().to_string())
    print(f"   in the window: {int(recoveries.in_window.sum())}; after the window end: "
          f"{int((~recoveries.in_window).sum())}")
    print("   by mover:\n" + recoveries.groupby("mover").size().to_string())


def print_out_of_trail(recoveries: pd.DataFrame, holders: set[str]) -> None:
    """A. The transfers out of seeds and traced wallets inside the window, by kind."""
    out_of_trail = recoveries[recoveries.in_window & recoveries.src.isin(holders)]
    print(f"\n== A. out of wallets on our trail (seed or traced), inside the window: {len(out_of_trail)} transfers, "
          f"{out_of_trail.tx_hash.nunique()} transactions, {out_of_trail.src.nunique()} wallets")
    print(table_by(out_of_trail, ["kind", "listed"]))
    out_of_collector = out_of_trail[out_of_trail.src == COLLECTOR]
    print(f"   of these out of 0xd45e... itself: {len(out_of_collector)} transfers, kinds "
          f"{out_of_collector.kind.value_counts().to_dict()}, listed USD {money(out_of_collector.usd.sum())}")


def print_kinds(recoveries: pd.DataFrame) -> None:
    """Every row of the kinds in LISTED_KINDS, one line each in time order."""
    for kind in LISTED_KINDS:
        of_kind = recoveries[recoveries.kind == kind]
        if of_kind.empty:
            continue
        print(f"\n== kind '{kind}': {len(of_kind)} transfers, {of_kind.tx_hash.nunique()} transactions, "
              f"listed tokens: {int(of_kind.listed.sum())} transfers, USD {money(of_kind.usd.sum())}")
        for row in of_kind.sort_values("timestamp").itertuples():
            print(transfer_line(row))


def print_service_moves_before_freezes(recoveries: pd.DataFrame, case_folder: Path) -> None:
    """For every wallet out of which a service moved tokens and which freezes.csv names: how many of those moves came
    before its first freeze."""
    service_moves = recoveries[recoveries.kind == "moved through a service"]
    freezes = pd.read_csv(case_folder / "freezes.csv", dtype=str)
    for wallet, moves in service_moves.groupby("src"):
        its_freezes = freezes[freezes.address == wallet].sort_values("timestamp")
        if its_freezes.empty:
            continue
        first_freeze = its_freezes.timestamp.iloc[0]
        before = moves[moves.timestamp < first_freeze]
        print(f"   {short(wallet)}: frozen by {', '.join(its_freezes.issuer + ' ' + its_freezes.timestamp.str[:19])}; "
              f"service moves before the first freeze: {len(before)} of {len(moves)}, "
              f"listed USD {money(before.usd.sum())}, "
              f"{before.timestamp.min()[11:19] if len(before) else '-'} to "
              f"{before.timestamp.max()[11:19] if len(before) else '-'}")


def print_poisoning(recoveries: pd.DataFrame) -> None:
    """The rows of fake tokens: token contracts, transaction senders, wallets shown as senders, and symbols."""
    poisoning = recoveries[recoveries.kind == "address poisoning (fake token)"]
    print(f"\n== kind 'address poisoning (fake token)': {len(poisoning)} transfers, "
          f"{poisoning.tx_hash.nunique()} transactions, {poisoning.token.nunique()} token contracts, "
          f"{poisoning.tx_sender.nunique()} transaction senders, {poisoning.src.nunique()} wallets shown as senders; "
          f"look-alike symbol: {int((poisoning.token_note == 'NOT LISTED, look-alike symbol').sum())}; "
          f"symbols: {poisoning.symbol.astype(str).value_counts().head(8).to_dict()}")


def print_taken_back(taken_back: pd.DataFrame, finder: Finder) -> None:
    """B. The first legs of the take-backs by token, by destination and by called contract."""
    print("\n== B. first legs: taken back out of wallets on our trail (by token)")
    print(table_by(taken_back, ["symbol", "listed"]))
    print("   by destination: " + "; ".join(f"{short(destination)} ({finder.role(destination)}): {len(rows)}"
                                            for destination, rows in taken_back.groupby("dst")))
    print("   by called contract: " + "; ".join(
        f"{short(called)} {rows.called_name.iloc[0]} {{{rows.called_tags.iloc[0]}}}: "
        f"{', '.join(sorted(set(rows.symbol.astype(str))))}"
        for called, rows in taken_back.groupby("called")))
    print(f"   distinct transaction senders: {taken_back.tx_sender.nunique()}, distinct called contracts: "
          f"{taken_back.called.nunique()}, wallets taken from: {taken_back.src.nunique()} "
          f"({', '.join(short(wallet) for wallet in sorted(set(taken_back.src)))})")


def print_per_token(taken_back: pd.DataFrame, collector: pd.DataFrame, finder: Finder) -> None:
    """C. Per token symbol, the amounts along the way: stolen into the trail, taken back out of it, into 0xd45e...,
    on to 0x690c3e... and to others."""
    print("\n== C. per token: stolen into our trail -> taken back out of it -> into 0xd45e... -> on to 0x690c3e... "
          "(amounts; 'stolen' = victims' transfers to seeds or traced wallets in step 2's cache)")
    stolen = finder.stolen_into_trail()
    symbols = sorted(set(taken_back.symbol.astype(str)) | set(collector.symbol.astype(str)))
    for symbol in symbols:
        tokens = (set(taken_back[taken_back.symbol.astype(str) == symbol].token)
                  | set(collector[collector.symbol.astype(str) == symbol].token))
        print(f"   {symbol:>8}: stolen into our trail {sum(stolen.get(token, 0) for token in tokens):>18,.2f}",
              end=" | ")
        out_of_trail = taken_back[taken_back.symbol.astype(str) == symbol].amount.sum()
        into = collector[(collector.dst == COLLECTOR) & (collector.symbol.astype(str) == symbol)]
        out_of = collector[(collector.src == COLLECTOR) & (collector.symbol.astype(str) == symbol)]
        hot = out_of[out_of.dst == HOT_WALLET]
        into_usd = into.usd.sum() if into.listed.all() else pd.to_numeric(into.usd_blockscout_now).sum()
        print(f"out of our trail {out_of_trail:>18,.2f} | into 0xd45e {into.amount.sum():>18,.2f} "
              f"(USD {money(into_usd) if len(into) else '-'}{'' if into.listed.all() else ' now'}; "
              f"{', '.join(sorted(set(into.kind))) or '-'}) | to 0x690c3e {hot.amount.sum():>18,.2f}"
              f"{' (after the window: ' + format(hot[~hot.in_window].amount.sum(), ',.2f') + ')' if (~hot.in_window).any() else ''}"
              f" | to others {out_of[out_of.dst != HOT_WALLET].amount.sum():,.2f}")


def print_into_collector(recoveries: pd.DataFrame, into_collector: pd.DataFrame, finder: Finder) -> None:
    """D. What reached 0xd45e... by kind, the senders from outside the trail, and for every contract whose transfer
    was not judged, what it had received from the trail before."""
    print("\n== D. into 0xd45e... since the window start, by kind (fake tokens excluded)")
    print(table_by(into_collector, ["kind", "listed"]))
    print("   senders from outside our trail: " + "; ".join(
        f"{short(sender)} [{finder.tags_of(sender) or 'no Blockscout tag'}; {finder.role(sender)}]: "
        f"{', '.join(f'{row.symbol} {row.amount:,.2f}' for row in rows.itertuples())}"
        for sender, rows in into_collector[into_collector.kind.isin(['sent in from outside our trail', 'not judged'])]
        .groupby("src")))
    for row in into_collector[into_collector.kind == "not judged"].itertuples():
        before = recoveries[(recoveries.dst == row.src) & (recoveries.token == row.token)
                            & (recoveries.timestamp < row.timestamp)]
        print(f"   not judged {row.symbol} {row.amount:,.2f} from the contract {short(row.src)} "
              f"[{finder.tags_of(row.src)}]; earlier into that contract in our rows: " + ("; ".join(
                  f"{earlier.timestamp[:16]} {earlier.amount:,.2f} from {short(earlier.src)} ({earlier.src_role}, "
                  f"{earlier.kind})" for earlier in before.itertuples()) or "none")
              + f"; that contract received {int((recoveries.dst == row.src).sum())} transfers "
              f"from our trail in {recoveries[recoveries.dst == row.src].token.nunique()} tokens "
              f"({', '.join(sorted(set(recoveries[recoveries.dst == row.src].symbol.astype(str))))})")


def print_out_of_collector(recoveries: pd.DataFrame, collector: pd.DataFrame) -> None:
    """What 0xd45e... paid out, to 0x690c3e... and to others, and every row into 0x690c3e..."""
    out = collector[collector.src == COLLECTOR]
    print(f"   out of 0xd45e...: {len(out)} transfers, to 0x690c3e...: {int((out.dst == HOT_WALLET).sum())}, "
          f"to others: {int((out.dst != HOT_WALLET).sum())}; after the window end: {int((~out.in_window).sum())} "
          f"(newest {out.timestamp.max()[:16] if len(out) else '-'})")
    print("   into 0x690c3e... in our data: " + ", ".join(
        f"{short(row.src)} {row.symbol} {row.amount:,.2f}"
        for row in recoveries[recoveries.dst == HOT_WALLET].itertuples()))


def share_of_frozen(amount: float, total_frozen: float, words: str = "") -> str:
    """ (<amount as a share of total_frozen><words>), or nothing when nothing frozen is held."""
    return f" ({amount / total_frozen:.2%}{words})" if total_frozen else ""


def compare_with_frozen(case_folder: Path, taken_back: pd.DataFrame, into_collector: pd.DataFrame) -> dict:
    """E. The frozen USDT and USDC (frozen_amounts) against what was taken back out of the trail and what reached
    0xd45e...; returns these numbers for recoveries_info.json, the frozen amounts in the order of their symbols. When
    the run holds no frozen USDT or USDC, no share is printed and a line says why."""
    frozen, holding_frozen, last = frozen_amounts(case_folder)
    total_frozen = sum(frozen.values())
    taken_back_usd = taken_back.usd.sum()
    taken_back_now = pd.to_numeric(taken_back.usd_blockscout_now).sum()
    into_usd = into_collector.usd.sum()
    into_now = pd.to_numeric(into_collector.usd_blockscout_now).sum()
    print(f"\n== E. frozen USDT and USDC (holdings_log.csv run {last[:19]}, Ethereum, addresses in freezes.csv): "
          f"{holding_frozen} addresses; " + ", ".join(f"{symbol} {money(amount)}"
                                                      for symbol, amount in sorted(frozen.items()))
          + f"; together {money(total_frozen)} (amounts, 1 token = 1 USD)")
    print(f"   taken back out of our trail: listed tokens USD {money(taken_back_usd)} at the fixed prices"
          f"{share_of_frozen(taken_back_usd, total_frozen, ' of the frozen amount')}; unlisted tokens USD "
          f"{money(taken_back_now)} at Blockscout's current rates; both {money(taken_back_usd + taken_back_now)}"
          f"{share_of_frozen(taken_back_usd + taken_back_now, total_frozen)}")
    print(f"   into 0xd45e... (all kinds, fake tokens excluded): listed USD {money(into_usd)} at the fixed prices, "
          f"unlisted USD {money(into_now)} at Blockscout's current rates; both {money(into_usd + into_now)}"
          f"{share_of_frozen(into_usd + into_now, total_frozen, ' of the frozen amount')}")
    if not total_frozen:
        print("   no share of the frozen amount: the addresses of freezes.csv hold no frozen USDT or USDC in that run")
    return {"frozen_usdt_usdc": {symbol: round(amount, 2) for symbol, amount in sorted(frozen.items())},
            "frozen_total": round(total_frozen, 2), "frozen_addresses": holding_frozen, "holdings_run": last,
            "taken_back_out_of_trail": {"transfers": int(len(taken_back)), "usd_listed_fixed": round(taken_back_usd, 2),
                                        "usd_unlisted_blockscout_now": round(float(taken_back_now), 2)},
            "into_collector": {"transfers": int(len(into_collector)), "usd_listed_fixed": round(into_usd, 2),
                               "usd_unlisted_blockscout_now": round(float(into_now), 2),
                               "by_kind": {kind: int(count)
                                           for kind, count in into_collector.kind.value_counts().items()}}}


def summary(finder: Finder, recoveries: pd.DataFrame) -> dict:
    """Prints the summary, section by section; these are the numbers quoted from the screen. Returns the comparison
    with the frozen amounts (section E), for recoveries_info.json."""
    print_candidates(recoveries)
    print_out_of_trail(recoveries, finder.holders)
    print_kinds(recoveries)
    print_service_moves_before_freezes(recoveries, finder.case_folder)
    print_poisoning(recoveries)
    taken_back = taken_back_rows(recoveries, finder.holders)
    print_taken_back(taken_back, finder)
    collector = collector_rows(recoveries)
    print_per_token(taken_back, collector, finder)
    into_collector = collector[collector.dst == COLLECTOR]
    print_into_collector(recoveries, into_collector, finder)
    print_out_of_collector(recoveries, collector)
    return compare_with_frozen(finder.case_folder, taken_back, into_collector)
