"""Definitions that several steps share: the roles of addresses and the types of exits, addresses and words with a
fixed meaning, the status of a linked swap, the unit of bitcoin amounts, the timestamp formats, and the forms of Tron
and Bitcoin addresses. Imported by the steps; no file is read or written here."""
from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone

# ---------- roles and exit types ----------

# Every value of the column role in the files of a trace, its networks and the holdings log (addresses.csv,
# start_list.csv, network_nodes.csv, joined_nodes.csv, holdings_log.csv). The steps write no other value.
ROLES = {
    "seed": "an attacker address of a seed file (the FBI's list or a public report): a walk starts there, at hop 0",
    "attacker_contract": "a contract that a seed file names as the attacker's: recorded, not followed",
    "victim": "a wallet of the exchange that the theft drained, named by a seed file: recorded, not followed",
    "excluded": "an address that a seed file excludes from the trace (role exclude there): recorded, not followed",
    "traced": "a plain wallet that traced money reached: followed in the next hop if the expansion policy picks it",
    "funder": "paid into a seed (Bitcoin: spent with traced coins) and received no traced money: hop -1, not followed",
    "exit": "an address where the trail leaves the walk, of a type in EXIT_TYPES: recorded, not followed",
    "depositor": "joined network only: a Tron sender of a THORChain swap that the Tron trace did not reach",
    "receiver": "holdings_log.csv only: a plain wallet that received at least 1,000 ETH in a moved_after_*.csv list",
}

# Every value of the column exit_type in the same files. The steps write no other value.
EXIT_TYPES = {
    "": "not an exit",
    "exchange": "a wallet of an exchange: in a list of exchange wallets, or tagged Exchange by Blockscout",
    "bridge": "a bridge to another chain: a THORChain router or vault, or a contract named or tagged as a bridge",
    "mixer": "a contract (or named address) named or tagged as a mixer (config.SERVICE_WORDS)",
    "bot": "a contract (or named address) named or tagged as a trading bot (config.SERVICE_WORDS)",
    "lending": "a contract (or named address) named or tagged as a lending service (config.SERVICE_WORDS)",
    "staking": "a contract (or named address) named or tagged as a staking service (config.SERVICE_WORDS)",
    "dex": "a contract (or named address) named or tagged as a decentralised exchange or swap (config.SERVICE_WORDS)",
    "token": "a contract (or named address) named or tagged as a token (config.SERVICE_WORDS)",
    "contract": "a contract of no known kind; on Tron every contract that the trail pays",
    "named": "a plain address with a public name or tag of no known kind",
    "burn": "a burn address (BURN_ADDRESSES)",
    "busy": "too active for a person's wallet, a bot or a service (rules.is_busy; on Tron: TronGrid's page cap)",
    "coinjoin": "Bitcoin only: a CoinJoin-like transaction, recorded as the address coinjoin:<txid>",
}

# The role of an address in seeds.csv -> its role in a trace (addresses.csv). Seeds with another role are not used.
ROLE_OF_SEED = {"attacker": "seed", "attacker_contract": "attacker_contract", "victim": "victim", "exclude": "excluded"}

# ---------- addresses and words with a fixed meaning ----------

BURN_ADDRESSES = {"0x0000000000000000000000000000000000000000", "0x000000000000000000000000000000000000dead"}
# words that explorers put in the tags of addresses they connect with a hack
ATTACKER_WORDS = ("exploit", "hacker", "heist", "lazarus", "attacker", "drainer")
SAFE_TAGS = {"gnosissafeproxy", "safeproxy", "safe", "smart account by safe", "gnosis safe"}   # generic, not an owner

# ---------- swaps ----------

# the status of a swap into Bitcoin that a linker matched to its payouts (thorchain_links.csv,
# tron_to_bitcoin_links.csv); linked_and_refund: part of the deposit also came back as a refund
LINKED = ("linked", "linked_and_refund")

# ---------- units ----------

SAT = 100_000_000          # satoshi in one bitcoin

# ---------- time ----------

ISO_FORMAT = "%Y-%m-%dT%H:%M:%S.000000Z"    # timestamps in the data files, as the APIs write them
SECONDS_FORMAT = "%Y-%m-%dT%H:%M:%SZ"       # times in run records and logs


def iso(moment: datetime) -> str:
    """Timestamp in the API's format, so that plain string comparison orders correctly."""
    return moment.astimezone(timezone.utc).strftime(ISO_FORMAT)


def now_iso() -> str:
    """The current time in the API's format (ISO_FORMAT)."""
    return iso(datetime.now(timezone.utc))


def iso_of(seconds: float) -> str:
    """A Unix time in seconds (Bitcoin's block times) in the API's format."""
    return iso(datetime.fromtimestamp(seconds, timezone.utc))


def iso_ms(ms: int) -> str:
    """A Unix time in milliseconds (TronGrid's times) in the API's format."""
    return iso(datetime.fromtimestamp(ms / 1000, timezone.utc))


def ms_to_iso(ms: int | None) -> str:
    """As iso_ms, but '' for a time that is missing or 0."""
    return iso(datetime.fromtimestamp(ms / 1000, tz=timezone.utc)) if ms else ""


def unix(timestamp: str) -> int:
    """The Unix time in seconds of an ISO timestamp (ending in Z or with an offset)."""
    return int(datetime.fromisoformat(timestamp.replace("Z", "+00:00")).timestamp())


def unix_ms(timestamp: str) -> int:
    """The Unix time in milliseconds of an ISO timestamp (ending in Z or with an offset)."""
    return int(datetime.fromisoformat(timestamp.replace("Z", "+00:00")).timestamp() * 1000)


# ---------- addresses ----------

TRON_USDT = "TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t"    # Tether's USDT contract on Tron
B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
BTC_ADDRESS = re.compile(r"^(bc1[02-9ac-hj-np-z]{8,87}|BC1[02-9AC-HJ-NP-Z]{8,87}|[13][1-9A-HJ-NP-Za-km-z]{25,34})$")


def tron_address(hex41: str) -> str:
    """Base58check form (T...) of a Tron address given in hex with its 41 prefix."""
    raw = bytes.fromhex(hex41)
    number = int.from_bytes(raw + hashlib.sha256(hashlib.sha256(raw).digest()).digest()[:4], "big")
    text = ""
    while number:
        number, digit = divmod(number, 58)
        text = B58[digit] + text
    return text


def tron_hex20(address: str) -> str:
    """The 20-byte address in hex (without the 41 prefix) of a base58check Tron address."""
    number = 0
    for character in address:
        number = number * 58 + B58.index(character)
    return number.to_bytes(25, "big")[1:21].hex()


def short(address: str | None) -> str:
    """An address cut to its first 10 characters, for printed lists."""
    return (address or "")[:10]
