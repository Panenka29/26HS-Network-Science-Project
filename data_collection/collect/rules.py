"""How a step judges an address that money reached: a seed or another role from the seed files, an exit that is
recorded and not followed (burn address, bridge, exchange, service), or a traced wallet that can be followed; when an
Ethereum address is busy; which traced wallets the Ethereum and the Tron walk follow in their next hop; and the
expansion policy of these walks. On Bitcoin: when an address is an exit (bridge, busy), when a transaction is a
CoinJoin, and which output is probably change.

The tracers in collect/trace/ call these rules on what they have read; no file is read or written and no request is
sent here. The settings come from collect/config.py.
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from collect import config
from collect.domain import ATTACKER_WORDS, BURN_ADDRESSES, SAFE_TAGS
from collect.labels import service_type
from collect.records.bitcoin import in_address, memo_of
from collect.thorchain.memos import DEPOSIT_MEMO


def classify(address: str, meta: dict[str, dict], exchanges: dict[str, tuple[str, str]], roles: dict[str, str],
             vaults: set[str] | frozenset[str] = frozenset()) -> tuple[str, str, str]:
    """Role of an address that money reached: (role, exit_type, label).
    role is one of seed, attacker_contract, victim, excluded, exit, traced (step 2 adds funder).
    `vaults` are THORChain vault addresses: plain addresses, but a bridge."""
    if address in roles:
        return roles[address], "", ""
    if address in BURN_ADDRESSES:
        return "exit", "burn", "burn address"
    if address in vaults:
        return "exit", "bridge", "THORChain vault"
    address_meta = meta.get(address, {})
    name, tags = address_meta.get("name", ""), address_meta.get("tags", "")
    if address in exchanges:
        exchange, wallet = exchanges[address]
        return "exit", "exchange", f"{exchange}: {wallet}"
    if not address_meta.get("is_contract") and "exchange" in tags.lower().split("|"):   # Blockscout's "Exchange" tag
        return "exit", "exchange", tags.split("|")[0]
    label_text = f"{name} {tags}".lower()
    if any(word in label_text for word in ATTACKER_WORDS):            # an explorer's tag of a hack: still traced
        return "traced", "", (tags or name)
    if address_meta.get("is_contract") and name in config.WALLET_CONTRACT_NAMES:
        entity_tags = [tag for tag in tags.split("|") if tag and tag.lower() not in SAFE_TAGS]
        if not entity_tags:                                           # an unlabelled Safe multisig: a wallet
            return "traced", "", name
    if address_meta.get("is_contract"):
        return "exit", service_type(name, tags) or "contract", name or tags
    if name or tags:                                                 # a named plain address: a service of some kind
        return "exit", service_type(name, tags) or "named", tags or name
    return "traced", "", ""


def is_busy(transactions: int, token_transfers: int) -> bool:
    """Whether an Ethereum address with this activity in its whole history is busy, a bot or a service: more than
    BUSY_TRANSACTIONS transactions or more than BUSY_TOKEN_TRANSFERS token transfers. A busy address is an exit and is
    not followed."""
    return transactions > config.BUSY_TRANSACTIONS or token_transfers > config.BUSY_TOKEN_TRANSFERS


def worth_following(received: dict[str, float], nodes: dict[str, dict], min_usd: float) -> list[str]:
    """The traced wallets that received at least `min_usd` in a hop, the largest amount first (ties by address): the
    candidates for the next hop, before its cap. `received` holds the USD each address received in the hop, `nodes`
    the tracer's addresses with their role."""
    return sorted((wallet for wallet, usd in received.items() if usd >= min_usd and nodes[wallet]["role"] == "traced"),
                  key=lambda wallet: (-received[wallet], wallet))


@dataclass(frozen=True, slots=True)
class ExpansionPolicy:
    """How far a walk goes from hop 0: `hops` hops. After each hop, the traced wallets that received at least `min_usd`
    in it are the candidates for the next one (worth_following), and the first `cap` of them that do not turn out to
    be exits are followed."""
    hops: int
    cap: int            # wallets followed per hop at most
    min_usd: float      # what a wallet must receive in one hop to be a candidate

    @classmethod
    def of_settings(cls, hops: int, cap: int | None = None) -> ExpansionPolicy:
        """The policy of collect/config.py for `hops` hops: MIN_USD_TO_EXPAND, and MAX_EXPAND_PER_HOP unless `cap` is
        given."""
        return cls(hops, cap or config.MAX_EXPAND_PER_HOP, config.MIN_USD_TO_EXPAND)


# ---------- Bitcoin ----------

def bitcoin_exit_type(address: str, transaction: dict[str, Any], roles: dict[str, str],
                      transaction_count: Callable[[str], int]) -> str:
    """Exit type of a Bitcoin address that received stolen coins in `transaction` ('' if it is followed): its role
    from the seed files (victim, excluded, attacker_contract), bridge if the transaction's memo is a THORChain deposit
    and the address is not one of its inputs, busy if it has more than BUSY_TRANSACTIONS transactions in its whole
    history. `transaction_count` gives that number; it is asked only when the rules before it do not decide."""
    role = roles.get(address)
    if role == "seed":
        return ""
    if role in ("victim", "excluded", "attacker_contract"):
        return role
    if DEPOSIT_MEMO.match(memo_of(transaction)) and address not in {in_address(tx_input)
                                                                    for tx_input in transaction["vin"]}:
        return "bridge"
    if transaction_count(address) > config.BUSY_TRANSACTIONS:
        return "busy"
    return ""


def is_coinjoin(transaction: dict[str, Any]) -> bool:
    """A CoinJoin-like transaction: at least BTC_COINJOIN_MIN_INPUTS inputs, and at least BTC_COINJOIN_EQUAL_OUTPUTS
    outputs (OP_RETURN aside) of exactly the same value."""
    counts = Counter(output["value"] for output in transaction["vout"]
                     if output.get("scriptpubkey_type") != "op_return")
    return (len(transaction["vin"]) >= config.BTC_COINJOIN_MIN_INPUTS
            and max(counts.values(), default=0) >= config.BTC_COINJOIN_EQUAL_OUTPUTS)


def change_flag(transaction: dict[str, Any], i: int, in_addresses: set[str]) -> str:
    """'same_address' if output i goes back to an input address; 'round_other' if the transaction has
    two outputs and only the other one is a round amount (a multiple of 0.01 BTC); else ''."""
    output = transaction["vout"][i]
    if output.get("scriptpubkey_address") in in_addresses:
        return "same_address"
    paid = [candidate for candidate in transaction["vout"] if candidate.get("scriptpubkey_type") != "op_return"]
    if len(paid) == 2 and output in paid:
        other = paid[1] if paid[0] is output else paid[0]
        if other["value"] % 1_000_000 == 0 and output["value"] % 1_000_000 != 0:
            return "round_other"
    return ""
