"""Records made from TronGrid's answers: the rows of the Tron tracer's transfers (TRX, USDT and TRX paid inside
contract calls), the THORChain vaults on Tron that the stored deposits name, and the summary of one Tron deposit.
Used by the Tron tracer, the walk back on Tron and the linker of the payouts into Ethereum on answers they have; no
file is read or written and no request is sent here."""
from __future__ import annotations

from typing import TYPE_CHECKING

from collect.cache import Cache
from collect.domain import TRON_USDT, iso_ms, tron_address

if TYPE_CHECKING:
    import pandas as pd


def trx_transfer(item: dict) -> dict | None:
    """An item of TronGrid's transaction list (accounts/<address>/transactions) as a row of the Tron tracer: a TRX
    transfer (kind trx) or TRX sent with a contract call (trx_call), with the note of the transaction as its memo if it
    is printable; None for a failed transaction and for any other kind."""
    raw_data = item.get("raw_data") or {}
    contract = (raw_data.get("contract") or [{}])[0]
    value = (contract.get("parameter") or {}).get("value") or {}
    if ((item.get("ret") or [{}])[0]).get("contractRet") != "SUCCESS":
        return None
    if contract.get("type") == "TransferContract" and value.get("to_address"):
        to, amount, kind = value["to_address"], value.get("amount", 0), "trx"
    elif contract.get("type") == "TriggerSmartContract" and value.get("call_value") and value.get("contract_address"):
        to, amount, kind = value["contract_address"], value["call_value"], "trx_call"
    else:
        return None
    note = bytes.fromhex(raw_data["data"]).decode("utf-8", "replace") if raw_data.get("data") else ""
    return {"tx_hash": item["txID"], "idx": 0, "kind": kind, "ms": item.get("block_timestamp") or 0,
            "block": item.get("blockNumber", ""), "src": tron_address(value["owner_address"]),
            "dst": tron_address(to), "token": "", "symbol": "TRX",
            "amount": amount / 1e6, "memo": note if note.isprintable() else ""}


def usdt_transfer(n: int, item: dict) -> dict | None:
    """Item n of TronGrid's USDT list (accounts/<address>/transactions/trc20) as a row of the Tron tracer (kind
    trc20, idx n); None for the other events of the list (approvals)."""
    if item.get("type") != "Transfer":
        return None
    decimals = int((item.get("token_info") or {}).get("decimals") or 6)
    return {"tx_hash": item["transaction_id"], "idx": n, "kind": "trc20", "ms": item.get("block_timestamp") or 0,
            "block": "", "src": item.get("from") or "", "dst": item.get("to") or "", "token": TRON_USDT,
            "symbol": "USDT", "amount": int(item.get("value") or 0) / 10 ** decimals, "memo": ""}


def internal_trx_transfer(item: dict) -> dict | None:
    """An item of TronGrid's internal transactions (accounts/<address>/internal-transactions) as a row of the Tron
    tracer: TRX paid inside a contract call (kind trx_internal); None if it was rejected or moved no TRX."""
    data = item.get("data") or {}
    sun = int(((data.get("call_value") or {}).get("_")) or 0)
    if data.get("rejected") or sun <= 0 or not item.get("to_address") or not item.get("from_address"):
        return None
    return {"tx_hash": item.get("tx_id") or item.get("internal_tx_id"), "idx": item.get("internal_tx_id", ""),
            "kind": "trx_internal", "ms": item.get("block_timestamp") or 0, "block": "",
            "src": tron_address(item["from_address"]), "dst": tron_address(item["to_address"]), "token": "",
            "symbol": "TRX", "amount": sun / 1e6, "memo": ""}


def tron_vaults(deposits: Cache, payouts: pd.DataFrame) -> set[str]:
    """THORChain vaults on Tron: the receivers of the Tron deposits of the payouts (rows of a thorchain_into_eth.csv),
    read from `deposits` (the Tron transactions that link_thorchain_into_eth.py stored), and the Tron form (41 + the
    same 20 bytes) of the Ethereum vaults that paid them out."""
    vaults = set()
    for deposit_hash in payouts.deposit_hash:
        deposit = deposits.get(deposit_hash)
        if not deposit or not deposit.get("found"):
            continue
        contract = deposit["tx"]["raw_data"]["contract"][0]
        value = contract["parameter"]["value"]
        if contract["type"] == "TransferContract":
            vaults.add(tron_address(value["to_address"]))
        elif value.get("data", "")[:8] == "a9059cbb":
            vaults.add(tron_address("41" + value["data"][32:72]))
    vaults.update(tron_address("41" + str(vault)[2:]) for vault in payouts.vault.dropna().unique()
                  if str(vault).startswith("0x"))
    return vaults


def tron_summary(transaction: dict) -> tuple[str, float | int | str, str, str, str]:
    """(sender, amount, asset, memo, time) of a Tron deposit: a TRX transfer, or a TRC-20 transfer(to, amount)."""
    raw_data = transaction["raw_data"]
    contract = raw_data["contract"][0]
    value = contract["parameter"]["value"]
    memo = bytes.fromhex(raw_data["data"]).decode("utf-8", "replace") if raw_data.get("data") else ""
    when = iso_ms(raw_data.get("timestamp", 0))
    owner = tron_address(value["owner_address"])
    if contract["type"] == "TransferContract":
        return owner, value.get("amount", 0) / 1e6, "TRX", memo, when
    data, token = (value.get("data", ""),
                   tron_address(value["contract_address"]) if value.get("contract_address") else "")
    if data[:8] == "a9059cbb" and len(data) >= 136:
        amount = int(data[72:136], 16)
        return (owner, amount / 1e6, "USDT", memo, when) if token == TRON_USDT else (owner, amount, token, memo, when)
    return owner, "", f"{contract['type']} {token}".strip(), memo, when
