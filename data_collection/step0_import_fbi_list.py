"""Step 0 (manual, once): turn the FBI's Binance alert into a seed file.

The FBI page blocks scripts (HTTP 403), so one person saves it from a normal browser:
  1. Open https://www.fbi.gov/investigate/cyber/alerts/2026/north-korea-responsible-for-6-billion-binance-attack
  2. Save it: File > Save Page As... ("Web Page, HTML only"), or select all text and paste it into a .txt file.
  3. Run:  python step0_import_fbi_list.py path/to/saved_page.html

Reads the saved page (.html, or a .txt file with its text) and finds the Ethereum, Bitcoin and Solana addresses in it.
Writes seeds/binance_fbi_2026-10-31.csv. Commit that file, so nobody has to repeat this.
The alert is reported to list 628 addresses: 608 Ethereum, 19 Bitcoin, 1 Solana.
"""
import argparse
import csv
import html
import re
from collections.abc import Sequence
from pathlib import Path

from collect import fields
from collect.binance import FBI_ALERT, FBI_LIST, FBI_LIST_DATE, FBI_LIST_SIZE

SEED_FILE = Path(__file__).parent / "seeds" / FBI_LIST

ETHEREUM_ADDRESS = re.compile(r"\b0x[0-9a-fA-F]{40}\b")
BITCOIN_ADDRESS = re.compile(r"\b(?:bc1[02-9ac-hj-np-z]{11,71}|[13][1-9A-HJ-NP-Za-km-z]{25,34})\b")
SOLANA_ADDRESS = re.compile(r"\b[1-9A-HJ-NP-Za-km-z]{32,44}\b")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("page", help="the saved FBI page: .html, or a .txt file with its text")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    page = Path(args.page).read_text(encoding="utf-8", errors="ignore")
    text = html.unescape(re.sub(r"<[^>]+>", " ", page))      # strip HTML tags, if it is a saved page
    found = {"ethereum": [], "bitcoin": [], "solana": []}
    for address in ETHEREUM_ADDRESS.findall(text):
        found["ethereum"].append(address.lower())
    for address in BITCOIN_ADDRESS.findall(text):
        found["bitcoin"].append(address)
    bitcoin = set(found["bitcoin"])
    for address in SOLANA_ADDRESS.findall(text):
        # Solana addresses are base58 like Bitcoin's addresses that start with 1 or 3; keep strings that are not Bitcoin
        # and mix digits with both letter cases (plain words never do).
        if address not in bitcoin and re.search(r"\d", address) and re.search(r"[a-z]", address) \
                and re.search(r"[A-Z]", address):
            found["solana"].append(address)
    with open(SEED_FILE, "w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(fields.SEED_FILE)
        for chain, addresses in found.items():
            for address in dict.fromkeys(addresses):                    # unique, in page order
                writer.writerow([address, chain, "attacker", f"fbi_alert_{FBI_LIST_DATE}", "", FBI_ALERT])
    print(f"wrote {SEED_FILE}")
    for chain, addresses in found.items():
        count = len(set(addresses))
        flag = "ok" if count == FBI_LIST_SIZE[chain] else f"CHECK: expected {FBI_LIST_SIZE[chain]}"
        print(f"  {chain:9} {count:4d}  {flag}")
    print("Look at the file once by eye. The Solana rule in particular can pick up a stray word.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
