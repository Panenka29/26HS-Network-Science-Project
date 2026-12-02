"""Step 1 (step1_seeds_and_labels.py): the seed files of a case merged into data/<case>/seeds.csv, every Ethereum
seed checked on-chain (contract or not, activity, public labels, the exchange list, its evidence transaction), and the
freeze lookup of collect/seeds/freezes.py.

Reads the seed files of the case (config.CASES[case]["seed_files"]) and Dune's list of exchange wallets; writes
data/<case>/seeds.csv and data/<case>/freezes.csv (or the file of --freezes-out). Nothing is cached: every run asks
Blockscout again. step1_seeds_and_labels.py calls run(args, blockscout, folders).
"""
from __future__ import annotations

import argparse
from pathlib import Path

from collect import config, fields
from collect.api.blockscout import Blockscout
from collect.csv_files import read_csv, write_csv
from collect.folders import Folders
from collect.labels import load_exchanges
from collect.seeds.freezes import freezes


def merge_seed_files(code: Path, case: str) -> dict[str, dict[str, str]]:
    """The seed files of the case in the code folder, merged: {address: row}."""
    seeds = {}
    for relative in config.CASES[case]["seed_files"]:
        path = code / relative
        if not path.exists():
            print(f"  (skipped, not there yet: {relative})")
            continue
        rows = read_csv(path)
        print(f"  {relative}: {len(rows)} rows")
        for row in rows:
            address = row["address"].strip()
            address = address.lower() if address.startswith("0x") else address
            if address in seeds:                       # same address in two files: keep both sources
                first = seeds[address]
                first["source"] = ";".join(dict.fromkeys(first["source"].split(";") + row["source"].split(";")))
                first["evidence_tx"] = first["evidence_tx"] or row.get("evidence_tx", "")
                if first["role"] != row["role"]:
                    print(f"  ! {address}: role '{first['role']}' in one file, '{row['role']}' in another; "
                          f"keeping '{first['role']}'")
            else:
                seeds[address] = {**row, "address": address}
    return seeds


def evidence_ok(blockscout: Blockscout, address: str, tx_hash: str) -> bool:
    """True if the transaction was sent by, sent to, moved funds of, or carries an EIP-7702
    authorisation involving `address`."""
    transaction = blockscout.get(f"transactions/{tx_hash}")
    if not transaction:
        return False
    involved = {(transaction.get("from") or {}).get("hash", "").lower(),
                (transaction.get("to") or {}).get("hash", "").lower()}
    for authorisation in transaction.get("authorization_list") or []:
        involved |= {str(authorisation.get("authority", "")).lower(),
                     str(authorisation.get("address_hash") or authorisation.get("address", "")).lower()}
    rows, _ = blockscout.transfers_in_transaction(tx_hash)
    for row in rows:
        involved |= {row["src"], row["dst"]}
    return address in involved


def run(args: argparse.Namespace, blockscout: Blockscout, folders: Folders) -> None:
    """step1_seeds_and_labels.py with its parsed options: the seeds and the freeze lookup, or the freeze lookup alone
    (--freezes-only)."""
    out_dir = folders.case(args.case)

    if args.freezes_only:
        print("stablecoin freezes in the window (Etherscan-style endpoint, may wait for its rate limit):")
        found = freezes(blockscout, args.case, args.days)
        write_csv(out_dir / args.freezes_out, found, fields.FREEZES)
        print(f"wrote {out_dir / args.freezes_out}: {len(found)} freezes")
        print(f"API calls: {blockscout.calls} (retries {blockscout.retries})")
        return

    print("seed files:")
    seeds = merge_seed_files(folders.code, args.case)
    exchanges = load_exchanges(folders.labels)
    print(f"exchange list: {len(exchanges)} addresses of "
          f"{len({label[0] for label in exchanges.values()})} exchanges")

    ethereum = [seed for seed in seeds.values() if seed["chain"] == "ethereum"]
    print(f"checking {len(ethereum)} Ethereum seeds on-chain (other chains are kept as they are)")
    for i, seed in enumerate(ethereum, 1):
        info = blockscout.address_info(seed["address"])
        seed.update({field: info[field] for field in ("is_contract", "delegated", "name", "tags", "n_transactions",
                                                      "n_token_transfers", "active")})
        seed["exchange_label"] = ": ".join(exchanges.get(seed["address"], ()))
        if seed.get("evidence_tx"):
            seed["evidence_ok"] = evidence_ok(blockscout, seed["address"], seed["evidence_tx"])
        if i % 25 == 0 or i == len(ethereum):
            print(f"  {i}/{len(ethereum)}  ({blockscout.calls} API calls)", flush=True)

    for seed in ethereum:
        if seed["role"] != "attacker":
            continue
        why = ("is a contract (not a wallet)" if seed["is_contract"] else "shows no activity" if not seed["active"]
               else f"is on the exchange list ({seed['exchange_label']})" if seed["exchange_label"]
               else "its evidence transaction does not involve it" if seed.get("evidence_ok") is False else "")
        if why:
            print(f"  ! check {seed['address']}: {why}")
    delegated = sum(1 for seed in ethereum if seed.get("delegated"))
    print(f"  {delegated} seeds are wallets with EIP-7702 delegated code; they are treated as wallets")

    rows = sorted(seeds.values(), key=lambda seed: (seed["chain"], seed["role"], seed["address"]))
    write_csv(out_dir / "seeds.csv", rows, fields.SEEDS)
    confirmed = sum(1 for seed in ethereum if seed.get("evidence_ok") is True)
    with_evidence = sum(1 for seed in ethereum if seed.get("evidence_tx"))
    print(f"wrote {out_dir / 'seeds.csv'}: {len(rows)} addresses; evidence confirmed for {confirmed} of "
          f"{with_evidence} with a transaction")

    if not args.no_freezes:
        print("stablecoin freezes in the window (Etherscan-style endpoint, may wait for its rate limit):")
        found = freezes(blockscout, args.case, args.days)
        write_csv(out_dir / args.freezes_out, found, fields.FREEZES)
        print(f"wrote {out_dir / args.freezes_out}: {len(found)} freezes")
    print(f"API calls: {blockscout.calls} (retries {blockscout.retries})")
