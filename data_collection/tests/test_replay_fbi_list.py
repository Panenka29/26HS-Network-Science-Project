"""Replay of step 0: the saved FBI alert in raw_pages/ gives the FBI seed file in seeds/.

Step 0 writes CRLF line breaks (csv.writer); a copy of the seed file can have LF line breaks, depending on how it was
copied. The two files are compared with their line breaks made the same."""
from __future__ import annotations

from pathlib import Path

import workspace as ws

PAGE = "raw_pages/fbi_binance_alert_2026-10-31.html"
SEEDS = "seeds/binance_fbi_2026-10-31.csv"


def test_fbi_alert_gives_the_fbi_seed_file(code_copy: Path) -> None:
    (code_copy / SEEDS).unlink()

    printed = ws.run(code_copy, "step0_import_fbi_list.py", PAGE)

    written = (code_copy / SEEDS).read_bytes()
    assert written.endswith(b"\r\n")
    assert written.replace(b"\r\n", b"\n") == (ws.CODE / SEEDS).read_bytes().replace(b"\r\n", b"\n")
    assert "  ethereum   608  ok\n  bitcoin     19  ok\n  solana       1  ok\n" in printed
