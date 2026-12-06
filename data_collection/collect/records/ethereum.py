"""Records made from Blockscout's answers: the flags and labels of an address, one transfer as a flat row, and the
decoded parameters of a contract call. Used by the Blockscout client, the THORChain linker, the check of recoveries
and the summary of a start list on answers they have; no file is read or written and no request is sent here."""
from __future__ import annotations

from typing import Any


def meta_of(party: dict[str, Any]) -> dict[str, Any]:
    """Contract flag, name and public labels of an address object inside an API answer.
    A wallet that delegated its code with EIP-7702 counts as a plain wallet, not as a contract:
    Blockscout marks it is_contract with proxy_type "eip7702", and seed wallets of the Binance case are such wallets."""
    tags = [tag.get("name") for tag in ((party.get("metadata") or {}).get("tags") or []) if tag.get("name")]
    tags += [tag.get("display_name") for tag in (party.get("public_tags") or []) if tag.get("display_name")]
    delegated = party.get("proxy_type") == "eip7702"
    return {"is_contract": bool(party.get("is_contract")) and not delegated, "delegated": delegated,
            "name": party.get("name") or "", "tags": "|".join(dict.fromkeys(tags))}


def transfer_row(item: dict[str, Any], kind: str) -> dict[str, Any] | None:
    """One transfer as a flat dict; None for failed transfers and contract creations.
    kind is the list the item comes from: native (transactions), internal or token."""
    src, dst = item.get("from") or {}, item.get("to") or {}
    if not src.get("hash") or not dst.get("hash"):
        return None
    if kind == "token":
        token_info, total = item.get("token") or {}, item.get("total") or {}
        decimals = int(total.get("decimals") or token_info.get("decimals") or 18)
        amount = int(total.get("value") or 0) / 10 ** decimals
        token = (token_info.get("address_hash") or token_info.get("address") or "").lower()
        symbol, tx_hash, idx = token_info.get("symbol") or "?", item.get("transaction_hash"), item.get("log_index")
    else:
        if kind == "native" and item.get("status") != "ok":
            return None
        if kind == "internal" and item.get("success") is False:
            return None
        amount, token, symbol = int(item.get("value") or 0) / 1e18, "", "ETH"
        tx_hash = item.get("hash") if kind == "native" else item.get("transaction_hash")
        idx = "" if kind == "native" else item.get("index")
    vault = ""
    if kind == "native":                  # a THORChain router deposit names its vault in the call data
        for parameter in (item.get("decoded_input") or {}).get("parameters") or []:
            if parameter.get("name") == "vault" and parameter.get("value"):
                vault = str(parameter["value"]).lower()
    if amount <= 0 and not vault:         # a token deposit sends 0 ETH; its row is kept only for the vault
        return None
    row = {"tx_hash": tx_hash, "idx": idx, "kind": kind, "timestamp": item.get("timestamp") or "",
           "block": item.get("block_number") or item.get("block"), "src": src["hash"].lower(),
           "dst": dst["hash"].lower(), "token": token, "symbol": symbol, "amount": amount}
    if vault:
        row["vault"] = vault
    return row


def params_of(decoded: dict[str, Any] | None) -> dict[str, Any]:
    """{name: value} of the parameters of a decoded contract call (Blockscout's decoded_input or decoded)."""
    return {parameter.get("name"): parameter.get("value") for parameter in (decoded or {}).get("parameters") or []}
