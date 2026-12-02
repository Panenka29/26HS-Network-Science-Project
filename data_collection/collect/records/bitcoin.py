"""Records made from the Bitcoin APIs' transactions (Esplora format): the time of a transaction, the address of an
input, and the memo of an OP_RETURN output. Used by the Bitcoin tracer, the rules and the THORChain linkers on
transactions they have; no file is read or written and no request is sent here."""
from __future__ import annotations

from typing import Any

from collect.domain import iso_of


def when(transaction: dict[str, Any]) -> str:
    """ISO time of a transaction's block, '' if unconfirmed."""
    status = transaction["status"]
    return iso_of(status["block_time"]) if status.get("confirmed") else ""


def in_address(spent: dict[str, Any]) -> str:
    """The address of an input of a transaction (vin), from the output it spends; '' if that has none."""
    return (spent.get("prevout") or {}).get("scriptpubkey_address") or ""


def memo_of(transaction: dict[str, Any]) -> str:
    """Text of the first readable OP_RETURN output, '' if there is none."""
    for output in transaction["vout"]:
        if output.get("scriptpubkey_type") == "op_return":
            data = "".join(part for part in output.get("scriptpubkey_asm", "").split() if not part.startswith("OP_"))
            try:
                text = bytes.fromhex(data).decode("utf-8")
            except ValueError:
                continue
            if text and text.isprintable():
                return text
    return ""
