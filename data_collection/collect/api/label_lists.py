"""Dune's open-source lists of exchange wallets (Spellbook), pinned to one commit in the settings.

Each list is an SQL file of value rows. A row of the list of EVM addresses reads (0x<address>, '<exchange>',
'<wallet>'); a row of the Tron list ('tron', '<address>', '<exchange>', '<wallet>'). A list is downloaded once, with
one call through a transport of its own: the project's User-Agent, no pause and no retry. A call that fails raises,
so the step that needs the list stops.

collect/labels.py calls download() when data/labels/ does not hold a list yet, and writes the rows there.
"""
from __future__ import annotations

import re

from collect.api.transport import Transport

TIMEOUT = 60
ETHEREUM_ROW = re.compile(r"\(\s*(0x[0-9a-fA-F]{40})\s*,\s*'([^']*)'\s*,\s*'([^']*)'")
TRON_ROW = re.compile(r"\(\s*'tron'\s*,\s*'(T[1-9A-HJ-NP-Za-km-z]{33})'\s*,\s*'([^']*)'\s*,\s*'([^']*)'")


def download(url: str, transport: Transport | None = None) -> str:
    """The text of the file at `url`, whatever the status of the answer."""
    transport = transport or Transport(0)
    return transport.call("GET", url, errors=(), timeout=TIMEOUT).text


def exchange_rows(sql: str) -> list[dict[str, str]]:
    """The rows of the EVM list, addresses in lower case."""
    return [{"address": address.lower(), "exchange": exchange, "wallet": wallet}
            for address, exchange, wallet in ETHEREUM_ROW.findall(sql)]


def tron_exchange_rows(sql: str) -> list[dict[str, str]]:
    """The rows of the Tron list."""
    return [{"address": address, "exchange": exchange, "wallet": wallet}
            for address, exchange, wallet in TRON_ROW.findall(sql)]
