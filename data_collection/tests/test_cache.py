"""The stores of downloads (collect/cache.py): the file each entry is kept in, its format, and what a damaged file
does when it is read: it stops the run with a message that names it, or, in a store whose entries are downloaded
again, it counts as missing and a printed line says so."""
from __future__ import annotations

import gzip
import json
import re
import zlib
from pathlib import Path

import pytest

from collect.cache import GzipJsonFiles, InMemory, JsonFiles, JsonMapping, copy_folder

ENTRY = {"key": [40, "2026-10-29T20:00:00.000000Z"], "complete": True, "rows": [{"amount": 0.1, "memo": "é"}]}
COMPRESSED = gzip.compress(json.dumps({"rows": list(range(300))}).encode(), mtime=0)
DAMAGED = {
    "cut short": (COMPRESSED[:len(COMPRESSED) // 2], EOFError),
    "not gzip": (b"<html>rate limited</html>", OSError),
    "empty": (b"", ValueError),
    "not json inside": (gzip.compress(b"{not json"), ValueError),
    "corrupt data": (COMPRESSED[:10] + bytes(byte ^ 0xFF for byte in COMPRESSED[10:30]) + COMPRESSED[30:], zlib.error),
}


def test_gzip_json_files_keep_one_compressed_json_file_per_entry(tmp_path: Path) -> None:
    store = GzipJsonFiles(tmp_path / "cache" / "tx")
    assert not store.contains("0xab") and store.get("0xab") is None
    store.set("0xab", ENTRY)
    path = tmp_path / "cache" / "tx" / "0xab.json.gz"
    assert gzip.decompress(path.read_bytes()) == json.dumps(ENTRY).encode()
    assert store.contains("0xab") and store.get("0xab") == ENTRY
    store.set("0xab", {"complete": False})
    assert store.get("0xab") == {"complete": False}


def test_gzip_json_files_list_their_keys_in_the_order_of_the_file_names(tmp_path: Path) -> None:
    store = GzipJsonFiles(tmp_path)
    for key in ("0xb_sent", "0xa_to", "0xa_sent"):
        store.set(key, {})
    JsonFiles(tmp_path).set("token_0xc", {})
    (tmp_path / "tx").mkdir()
    assert store.keys() == ["0xa_sent", "0xa_to", "0xb_sent"]


@pytest.mark.parametrize("damage", DAMAGED)
def test_a_damaged_gzip_file_stops_the_run_with_a_message_that_names_it(tmp_path: Path, damage: str) -> None:
    content, error = DAMAGED[damage]
    path = tmp_path / "e.json.gz"
    path.write_bytes(content)
    with pytest.raises(SystemExit, match=f"^stored file {re.escape(str(path))} cannot be read") as stopped:
        GzipJsonFiles(tmp_path).get("e")
    assert isinstance(stopped.value.__cause__, error)
    assert GzipJsonFiles(tmp_path).contains("e")


@pytest.mark.parametrize("damage", DAMAGED)
def test_a_store_whose_entries_are_downloaded_again_counts_a_damaged_file_as_missing_and_says_so(
        tmp_path: Path, damage: str, capsys: pytest.CaptureFixture[str]) -> None:
    (tmp_path / "e.json.gz").write_bytes(DAMAGED[damage][0])
    store = GzipJsonFiles(tmp_path, damaged_is_missing=True)
    assert store.get("e") is None
    assert f"{tmp_path / 'e.json.gz'} cannot be read" in capsys.readouterr().out
    store.set("e", ENTRY)
    assert store.get("e") == ENTRY and capsys.readouterr().out == ""


def test_json_files_keep_one_plain_json_file_per_entry(tmp_path: Path) -> None:
    store = JsonFiles(tmp_path / "contract_details")
    store.set("collector_TQ", ENTRY)
    path = tmp_path / "contract_details" / "collector_TQ.json"
    assert path.read_text() == json.dumps(ENTRY)
    assert store.contains("collector_TQ") and store.get("collector_TQ") == ENTRY
    assert not store.contains("TQ") and store.get("TQ") is None
    path.write_text('{"cut')
    with pytest.raises(SystemExit, match=re.escape(str(path))):
        store.get("collector_TQ")


def test_a_json_mapping_is_one_file_written_again_after_each_entry(tmp_path: Path) -> None:
    path = tmp_path / "cache" / "activity.json"
    store = JsonMapping(path)
    assert not path.exists() and not store.contains("0xa")
    store.set("0xb", [5, 0])
    store.set("0xa", [12, 3])
    assert path.read_text() == '{"0xb": [5, 0], "0xa": [12, 3]}'
    again = JsonMapping(path)
    assert again.contains("0xa") and again.get("0xa") == [12, 3] and again.get("0xc") is None
    again.set("0xc", [0, 0])
    assert list(json.loads(path.read_text())) == ["0xb", "0xa", "0xc"]
    path.write_text('{"0xa": [1')
    with pytest.raises(SystemExit, match=re.escape(str(path))):
        JsonMapping(path)


def test_a_json_mapping_is_written_to_a_temporary_file_and_renamed(tmp_path: Path) -> None:
    """The file is replaced whole, never rewritten in place: a reader that opened it before an entry is stored still
    reads the earlier mapping, and no other file is left in the folder."""
    path = tmp_path / "activity.json"
    store = JsonMapping(path)
    store.set("0xa", [1, 2])
    with path.open() as before:
        store.set("0xb", [3, 4])
        assert json.load(before) == {"0xa": [1, 2]}
    assert json.loads(path.read_text()) == {"0xa": [1, 2], "0xb": [3, 4]}
    assert [file.name for file in tmp_path.iterdir()] == ["activity.json"]


def test_in_memory_entries_come_back_as_copies() -> None:
    store = InMemory({"0xb": {"rows": []}})
    store.set("0xa", ENTRY)
    first = store.get("0xa")
    first["rows"].clear()
    assert store.get("0xa") == ENTRY and store.get("0xc") is None
    assert store.contains("0xb") and store.keys() == ["0xa", "0xb"]


def test_copy_folder_copies_every_file(tmp_path: Path) -> None:
    GzipJsonFiles(tmp_path / "a" / "cache" / "tx").set("0xab", ENTRY)
    JsonMapping(tmp_path / "a" / "cache" / "activity.json").set("0xa", [1, 2])
    copy_folder(tmp_path / "a" / "cache", tmp_path / "b" / "cache")
    assert GzipJsonFiles(tmp_path / "b" / "cache" / "tx").get("0xab") == ENTRY
    assert JsonMapping(tmp_path / "b" / "cache" / "activity.json").get("0xa") == [1, 2]
