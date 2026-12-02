"""Downloads stored on disk: a run asks an API once for each request, and a run that stopped continues where it was.

A store keeps entries (json values) by key, and it only stores and loads them. Whether a stored entry can still be used
(its window, a version number, when it was downloaded) and when an entry is stored are decided by the code that uses
the store. The stores, and the files they read and write:

  GzipJsonFiles  one gzip-compressed json file per entry, <folder>/<key>.json.gz (most downloads)
  JsonFiles      one json file per entry, <folder>/<key>.json
  JsonMapping    all entries in one json file, a mapping from key to entry, written again whole after each entry stored:
                 to a temporary file <name>.tmp in the same folder, then renamed, so that a run stopped while writing
                 leaves the earlier file whole
  InMemory       no file: the entries live as long as the store (for tests)

A file store makes its folder when it stores its first entry, if the folder does not exist yet.

A damaged file is one whose reading raises one of DAMAGED: not a gzip file or a failed check of it (OSError), cut
short (EOFError), not json (ValueError), compressed data that does not decompress (zlib.error). It stops the run with
a message that names the file (read_stored). Only a GzipJsonFiles store made with `damaged_is_missing`, for downloads
that its user asks for again when they are missing, counts a damaged file as missing instead, and prints a line that
names the file. A stored file read as data, with no download behind it, therefore always stops the run when it is
damaged.

Each step builds the stores of its snapshot in its run (the records named *Caches next to the code that reads them)
and passes them in; tests pass InMemory stores.
"""
from __future__ import annotations

import gzip
import json
import os
import shutil
import zlib
from collections.abc import Callable
from pathlib import Path
from typing import Any, Protocol

DAMAGED: tuple[type[Exception], ...] = (OSError, EOFError, ValueError, zlib.error)


def error_text(error: Exception) -> str:
    """The type of an error with its module, unless it is a built-in one, and its message: "zlib.error: ..."."""
    kind = type(error)
    name = kind.__qualname__ if kind.__module__ == "builtins" else f"{kind.__module__}.{kind.__qualname__}"
    return f"{name}: {error}"


def read_stored(path: Path, load: Callable[[Path], Any], damaged_is_missing: bool = False) -> Any:
    """load(path), the content of a stored file. A damaged file stops the run with a message that names it; with
    `damaged_is_missing` it counts as missing instead: a printed line names it, and the result is None."""
    try:
        return load(path)
    except DAMAGED as error:
        damage = f"stored file {path} cannot be read ({error_text(error)})"
        if not damaged_is_missing:
            raise SystemExit(damage) from error
        print(f"  ! {damage}: counted as missing, downloaded again", flush=True)
        return None


class Cache(Protocol):
    """Entries by key. get() returns None for a key without an entry."""

    def contains(self, key: str) -> bool:
        """Whether the store holds an entry for `key`."""
        ...

    def get(self, key: str) -> Any:
        """The entry of `key` (a json value), or None if there is none."""
        ...

    def set(self, key: str, value: Any) -> None:
        """Stores `value` as the entry of `key`, in place of an earlier one."""
        ...


class ListedCache(Cache, Protocol):
    """A store that also lists the keys of its entries."""

    def keys(self) -> list[str]:
        """The keys of all entries, in sorted order."""
        ...


class GzipJsonFiles:
    """One gzip-compressed json file per entry: <folder>/<key>.json.gz."""

    SUFFIX = ".json.gz"

    def __init__(self, folder: Path, damaged_is_missing: bool = False) -> None:
        self.folder = folder
        self.damaged_is_missing = damaged_is_missing    # True only where the user downloads a missing entry again

    def path(self, key: str) -> Path:
        return self.folder / f"{key}{self.SUFFIX}"

    def contains(self, key: str) -> bool:
        return self.path(key).exists()

    def get(self, key: str) -> Any:
        path = self.path(key)
        if not path.exists():
            return None
        return read_stored(path, lambda stored: json.loads(gzip.decompress(stored.read_bytes())),
                           self.damaged_is_missing)

    def set(self, key: str, value: Any) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        self.path(key).write_bytes(gzip.compress(json.dumps(value).encode()))

    def keys(self) -> list[str]:
        """The keys of all entries, in the order of their file names."""
        names = sorted(path.name for path in self.folder.glob(f"*{self.SUFFIX}"))
        return [name.removesuffix(self.SUFFIX) for name in names]


class JsonFiles:
    """One json file per entry: <folder>/<key>.json."""

    SUFFIX = ".json"

    def __init__(self, folder: Path) -> None:
        self.folder = folder

    def path(self, key: str) -> Path:
        return self.folder / f"{key}{self.SUFFIX}"

    def contains(self, key: str) -> bool:
        return self.path(key).exists()

    def get(self, key: str) -> Any:
        path = self.path(key)
        return read_stored(path, lambda stored: json.loads(stored.read_text())) if path.exists() else None

    def set(self, key: str, value: Any) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        self.path(key).write_text(json.dumps(value))


class JsonMapping:
    """All entries in one json file, a mapping from key to entry. The file is read when the store is made and written
    again whole after each entry it stores (replace_whole)."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.entries: dict[str, Any] = (read_stored(path, lambda stored: json.loads(stored.read_text()))
                                        if path.exists() else {})

    def contains(self, key: str) -> bool:
        return key in self.entries

    def get(self, key: str) -> Any:
        return self.entries.get(key)

    def set(self, key: str, value: Any) -> None:
        self.entries[key] = value
        self.path.parent.mkdir(parents=True, exist_ok=True)
        replace_whole(self.path, json.dumps(self.entries))


def replace_whole(path: Path, text: str) -> None:
    """Writes `text` to the temporary file <path>.tmp in the same folder and renames it to `path`. The rename replaces
    the file in one step, so `path` holds either the text it held before or `text`, whole, whenever a run stops."""
    temporary = path.with_name(f"{path.name}.tmp")
    with temporary.open("w") as file:
        file.write(text)
        file.flush()
        os.fsync(file.fileno())
    os.replace(temporary, path)


class InMemory:
    """Entries kept as json text in memory: each get() returns a copy of its own, as a file store does."""

    def __init__(self, entries: dict[str, Any] | None = None) -> None:
        self.texts = {key: json.dumps(value) for key, value in (entries or {}).items()}

    def contains(self, key: str) -> bool:
        return key in self.texts

    def get(self, key: str) -> Any:
        return json.loads(self.texts[key]) if key in self.texts else None

    def set(self, key: str, value: Any) -> None:
        self.texts[key] = json.dumps(value)

    def keys(self) -> list[str]:
        return sorted(self.texts)


def copy_folder(source: Path, target: Path) -> None:
    """Copies a cache folder with everything in it, so that a snapshot starts with the downloads of another."""
    shutil.copytree(source, target)
