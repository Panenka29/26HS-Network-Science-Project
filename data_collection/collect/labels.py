"""The labels the steps read: the followed tokens with their fixed prices (tokens.csv), Dune's lists of exchange
wallets (in data/labels/, downloaded on first use from the commits pinned in the settings), and the kind of service
that the name or the tags of a contract name.

Reads tokens.csv and data/labels/; writes data/labels/exchanges.csv and tron_exchanges.csv the first time a step needs
them (the download is in collect/api/label_lists.py).
"""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from collect import config, fields
from collect.api import label_lists
from collect.csv_files import read_csv, write_csv

EXCHANGES = "exchanges.csv"             # Dune's list of exchange wallets on EVM chains, in data/labels/
TRON_EXCHANGES = "tron_exchanges.csv"   # Dune's list of exchange wallets on Tron, in data/labels/


def load_tokens(path: Path) -> dict[str, tuple[str, float]]:
    """Followed tokens: {contract address: (symbol, fixed price in USD)} from tokens.csv."""
    return {row["token"].lower(): (row["symbol"], float(row["price_usd"] or 0)) for row in read_csv(path)}


def load_exchanges(labels: Path,
                   download: Callable[[str], str] = label_lists.download) -> dict[str, tuple[str, str]]:
    """{address: (exchange, wallet name)} from <labels>/exchanges.csv. Downloads Dune's pinned list on first use."""
    path = labels / EXCHANGES
    if not path.exists():
        print("downloading the exchange list (Dune Spellbook, pinned commit)")
        rows = label_lists.exchange_rows(download(config.EXCHANGE_LIST_URL))
        if len(rows) < 1000:
            raise SystemExit("the exchange list looks wrong (fewer than 1,000 rows); check EXCHANGE_LIST_URL")
        write_csv(path, rows, fields.EXCHANGE_LABELS)
    return {row["address"]: (row["exchange"], row["wallet"]) for row in read_csv(path)}


def load_tron_exchanges(labels: Path,
                        download: Callable[[str], str] = label_lists.download) -> dict[str, tuple[str, str]]:
    """{Tron address: (exchange, wallet name)} from <labels>/tron_exchanges.csv. Downloads Dune's pinned list of Tron
    exchange wallets on first use."""
    path = labels / TRON_EXCHANGES
    if not path.exists():
        print("downloading the Tron exchange list (Dune Spellbook, pinned commit)")
        rows = label_lists.tron_exchange_rows(download(config.TRON_EXCHANGE_LIST_URL))
        if len(rows) < 100:
            raise SystemExit("the Tron exchange list looks wrong (fewer than 100 rows); check TRON_EXCHANGE_LIST_URL")
        write_csv(path, rows, fields.EXCHANGE_LABELS)
    return {row["address"]: (row["exchange"], row["wallet"]) for row in read_csv(path)}


def service_type(name: str, tags: str) -> str:
    """Kind of service from a contract's name, else from its tags, using config.SERVICE_WORDS.
    The name goes first: a Uniswap pool of the AAVE token is a DEX pool, not a lending protocol."""
    for text in (name.lower(), tags.lower()):
        for kind, words in config.SERVICE_WORDS:
            if any(word in text for word in words):
                return kind
    return ""
