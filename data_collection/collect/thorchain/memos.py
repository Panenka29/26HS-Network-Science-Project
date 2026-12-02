"""THORChain memos: the text that tells THORChain what to do with a deposit, and the text its payouts carry.

A swap memo such as =:BTC.BTC:<address>:0/10/0 has the form type:asset:destination:limit:...; the type '=', 's' or
'swap' asks for a swap, a one-letter asset such as 'b' stands for BTC.BTC. THORChain's payout of a swap carries
OUT:<deposit hash>, a refund REFUND:<deposit hash>.

Patterns and functions of the memo text only; no file is read or written. Used by the THORChain linkers, the tracers
(swap memos in bridge_memos.csv) and the start list of trace_from_addresses.py.
"""
from __future__ import annotations

import re
from collections import defaultdict

OUT_MEMO = re.compile(r"^OUT:([0-9A-Fa-f]{64})$")
REFUND_MEMO = re.compile(r"^REFUND:([0-9A-Fa-f]{64})$")
# a swap (a TRX or USDT transfer into a vault on Tron carries it in its note)
SWAP_MEMO = re.compile(r"^(=|s|swap)\s*:", re.IGNORECASE)
# any deposit that moves coins into THORChain: a swap, a liquidity add, a loan, a trade or secured-asset deposit
DEPOSIT_MEMO = re.compile(r"^(=|s|swap|\+|a|add|loan\+|trade\+|secure\+)\s*:", re.IGNORECASE)

SWAP_PREFIXES = {"=", "s", "swap"}
VAULT_MEMO_TYPES = {"out", "refund", "migrate", "ragnarok", "consolidate", "yggdrasil+", "yggdrasil-"}
SHORT_ASSETS = {"a": "AVAX.AVAX", "b": "BTC.BTC", "c": "BCH.BCH", "d": "DOGE.DOGE", "e": "ETH.ETH",
                "g": "GAIA.ATOM", "l": "LTC.LTC", "r": "THOR.RUNE", "s": "BSC.BNB"}
ASSET = re.compile(r"^([A-Za-z0-9]+)([./~-])(.+)$")
ASSET_KIND = {".": "layer1", "/": "synth", "~": "trade", "-": "secured"}
DEPOSIT_SELECTORS = {"44bc937b", "1fece7b4"}    # depositWithExpiry(address,address,uint256,string,uint256), deposit(address,address,uint256,string)
ETH_ADDRESS = re.compile(r"0x[0-9a-f]{40}")


def memo_from_raw(raw: str) -> str:
    """Memo of a router deposit from raw call data: after the 4-byte selector, the 4th 32-byte word is the
    offset of the memo string, which starts with its length."""
    raw = raw[2:] if raw.startswith("0x") else raw
    if raw[:8] not in DEPOSIT_SELECTORS:
        return ""
    try:
        data = bytes.fromhex(raw[8:])
        offset = int.from_bytes(data[96:128], "big")
        length = int.from_bytes(data[offset:offset + 32], "big")
        return data[offset + 32:offset + 32 + length].decode("utf-8", "replace")
    except (ValueError, OverflowError):
        return ""


def text_memo(raw: str) -> str:
    """Input data of a plain transfer read as text, e.g. a memo sent with ETH straight to a vault; '' otherwise."""
    raw = raw[2:] if raw.startswith("0x") else raw
    try:
        text = bytes.fromhex(raw).decode("utf-8")
    except ValueError:
        return ""
    return text if text.isprintable() and ":" in text else ""


def memo_type(memo: str) -> str:
    """The type of a memo, the part before the first ':', in lower case; '' for no memo."""
    return memo.split(":")[0].strip().lower() if memo else ""


def parse_memo(memo: str) -> dict[str, str]:
    """Fields of a THORChain memo such as '=:BTC.BTC:<address>:0/10/0' (type:asset:destination:limit:...)."""
    parts = [part.strip() for part in memo.split(":")]
    parsed = {"memo_type": parts[0].lower(), "target_asset": "", "target_chain": "", "target_kind": "",
              "payout_address": "", "refund_address": ""}
    if parsed["memo_type"] not in SWAP_PREFIXES:
        return parsed
    parsed["memo_type"] = "swap"
    asset = parts[1] if len(parts) > 1 else ""
    asset = SHORT_ASSETS.get(asset.lower(), asset) if len(asset) == 1 else asset
    parsed["target_asset"] = asset
    match = ASSET.match(asset)
    if match:
        parsed["target_chain"], parsed["target_kind"] = match.group(1).upper(), ASSET_KIND[match.group(2)]
    destination = parts[2] if len(parts) > 2 else ""
    parsed["payout_address"], _, parsed["refund_address"] = destination.partition("/")
    return parsed


def ethereum_memos(rows: list[dict[str, str]]) -> tuple[dict[str, list[dict[str, str]]], int]:
    """The rows of a bridge_memos.csv whose destination is an Ethereum address: {address: [memo rows]}, plus the
    number of rows that name a 0x address under another asset code."""
    by_address, other = defaultdict(list), 0
    for memo in rows:
        asset, destination = memo["asset"].strip(), memo["destination"].split("/")[0].strip().lower()
        if not ETH_ADDRESS.fullmatch(destination):
            continue
        if asset.lower() == "e" or asset.upper().startswith("ETH."):
            by_address[destination].append(memo)
        else:
            other += 1
    return by_address, other
