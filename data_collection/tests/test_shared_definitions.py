"""The definitions the steps share (collect/domain.py, collect/fields.py, collect/thorchain/memos.py), that each
definition exists in one module only, and that the steps write only the documented roles and exit types."""
from __future__ import annotations

import ast
import re
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from collect import config, domain, fields
from collect.thorchain import memos

import workspace as ws


# ---------- time ----------

def test_iso_writes_utc_with_a_fixed_fraction() -> None:
    zurich = timezone(timedelta(hours=1))
    assert domain.iso(datetime(2026, 10, 29, 21, 0, 5, 999999, tzinfo=zurich)) == "2026-10-29T20:00:05.000000Z"
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.000000Z", domain.now_iso())


def test_seconds_and_milliseconds_both_ways() -> None:
    start = "2026-10-29T20:00:00.000000Z"
    assert domain.iso_of(1_793_304_000) == start and domain.unix(start) == 1_793_304_000
    assert domain.unix("2026-10-29T20:00:00Z") == 1_793_304_000
    assert domain.iso_ms(1_793_304_000_999) == start and domain.unix_ms(start) == 1_793_304_000_000
    assert [domain.ms_to_iso(ms) for ms in (0, None, 1_793_304_000_000)] == ["", "", start]


def test_seconds_format_of_run_records() -> None:
    assert datetime(2026, 11, 12, 20, tzinfo=timezone.utc).strftime(domain.SECONDS_FORMAT) == "2026-11-12T20:00:00Z"


# ---------- addresses ----------

def test_short_cuts_addresses_for_printing() -> None:
    assert [domain.short(address) for address in ("0x5227f603c1ee34ce3c06", "T123", "", None)] == ["0x5227f603",
                                                                                                   "T123", "", ""]


def test_bitcoin_address_pattern() -> None:
    assert domain.BTC_ADDRESS.match("bc1qxrxujwxfnvz040jw76d26zhjdg5jura7hs968s")
    assert domain.BTC_ADDRESS.match("1BoatSLRHtKNngkdXEeobR76b53LETtpyT")
    assert not domain.BTC_ADDRESS.match("bc1qpayout")          # 'o' is no bech32 character
    assert not domain.BTC_ADDRESS.match("thorname")


# ---------- memos ----------

def test_swap_memos_and_deposit_memos() -> None:
    """A Tron trace records swap memos; a Bitcoin trace counts any memo that moves coins into THORChain."""
    for memo in ("=:e:0xabc", "SWAP:BTC.BTC:bc1q", "s :b:bc1q"):
        assert memos.SWAP_MEMO.match(memo) and memos.DEPOSIT_MEMO.match(memo)
    for memo in ("+:BTC.BTC", "a:BTC.BTC", "loan+:BTC.BTC:0x1", "TRADE+:0x1", "secure+:0x1"):
        assert memos.DEPOSIT_MEMO.match(memo) and not memos.SWAP_MEMO.match(memo)
    for memo in ("OUT:" + "ab" * 32, "REFUND:" + "ab" * 32, "", "=e:0x1"):
        assert not memos.DEPOSIT_MEMO.match(memo)
    assert memos.OUT_MEMO.match("OUT:" + "AB" * 32).group(1) == "AB" * 32
    assert not memos.OUT_MEMO.match("OUT:" + "ab" * 31)


# ---------- columns ----------

def test_column_lists_have_no_repeated_column() -> None:
    lists = {name: value for name, value in vars(fields).items() if name.isupper()}
    assert len(lists) == 29
    for name, columns in lists.items():
        assert len(columns) == len(set(columns)), name


def test_tron_and_bitcoin_files_extend_the_ethereum_files() -> None:
    assert fields.TRON_TRANSFERS[:len(fields.TRANSFERS)] == fields.TRANSFERS
    assert fields.BITCOIN_TRANSFERS[:len(fields.TRANSFERS)] == fields.TRANSFERS
    assert fields.BITCOIN_ADDRESSES[:len(fields.ADDRESSES)] == fields.ADDRESSES


# ---------- each definition once ----------

def modules() -> list[Path]:
    return sorted(ws.CODE.glob("*.py")) + sorted((ws.CODE / "collect").rglob("*.py"))


def shared_value(node: ast.expr) -> str | None:
    """A value that two modules must not both define: a list, tuple, set or dict of two or more items, a string of at
    least 20 characters, or a compiled pattern. None for anything else (numbers, short strings, expressions)."""
    if isinstance(node, ast.Call) and ast.unparse(node.func) == "re.compile":
        return ast.dump(node)
    try:
        value = ast.literal_eval(node)
    except ValueError:
        return None
    if isinstance(value, (list, tuple, set, dict)) and len(value) >= 2 or isinstance(value, str) and len(value) >= 20:
        return ast.dump(node)
    return None


def function_body(node: ast.FunctionDef) -> str:
    """The function without its name and docstring."""
    body = node.body[1:] if ast.get_docstring(node) is not None else node.body
    return ast.dump(ast.Module(body=body, type_ignores=[])) + ast.dump(node.args)


# Definitions that two modules still hold in common (none). Any other definition in two modules fails the test, and
# so does a group listed here that the modules do not hold.
HELD_IN_COMMON: list[list[str]] = []


def test_each_definition_exists_once() -> None:
    where = defaultdict(list)
    for path in modules():
        name = str(path.relative_to(ws.CODE))
        for node in ast.parse(path.read_text()).body:
            if isinstance(node, ast.Assign) and (key := shared_value(node.value)):
                where[key].append(f"{name}: {ast.unparse(node.targets[0])}")
            elif isinstance(node, ast.FunctionDef) and node.name not in ("main", "build_parser"):
                where[function_body(node)].append(f"{name}: def {node.name}")
    twice = sorted(places for places in where.values() if len(places) > 1)
    assert twice == HELD_IN_COMMON, ("defined in more than one module: "
                                     + "; ".join(", ".join(places) for places in twice))


# ---------- roles and exit types ----------

FIELDS_OF_ROLES = ("role", "exit_type")
# The functions whose results the steps write into these fields: (module, function) -> the field of each position of
# the tuples the function makes, or of the one value it returns
RESULTS_WRITTEN = {
    ("collect/rules.py", "classify"): ("role", "exit_type", None),                     # (role, exit_type, label)
    ("collect/rules.py", "bitcoin_exit_type"): ("exit_type",),                         # an exit type
    ("collect/holdings/ethereum_bitcoin.py", "watched"): (None, None, "role"),         # (chain, address, role)
}


def string_values(node: ast.expr) -> list[str]:
    """The strings that an expression can give as written: a constant, either branch of `a if c else b`, the operands
    of `or`, and the default of a lookup `.get(key, default)`."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return [node.value]
    if isinstance(node, ast.IfExp):
        return string_values(node.body) + string_values(node.orelse)
    if isinstance(node, ast.BoolOp):
        return [value for operand in node.values for value in string_values(operand)]
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "get" \
            and len(node.args) == 2:
        return string_values(node.args[1])
    return []


def fields_of_target(target: ast.expr) -> list[str | None] | None:
    """The field that an assignment target names: a variable, a key or a pandas column called role or exit_type
    (frame.loc[rows, "role"]); for a list of columns (frame.loc[rows, ["role", ...]]) one field per column."""
    if isinstance(target, ast.Name):
        return [target.id if target.id in FIELDS_OF_ROLES else None]
    if isinstance(target, ast.Subscript):
        key = target.slice.elts[-1] if isinstance(target.slice, ast.Tuple) and target.slice.elts else target.slice
        if isinstance(key, ast.List):
            return [column.value if isinstance(column, ast.Constant) and column.value in FIELDS_OF_ROLES else None
                    for column in key.elts]
        return [key.value if isinstance(key, ast.Constant) and key.value in FIELDS_OF_ROLES else None]
    return None


def assigned(target: ast.expr, value: ast.expr) -> list[tuple[str, str]]:
    """(field, string) for each string that an assignment writes into a role or exit-type field."""
    if isinstance(target, (ast.Tuple, ast.List)) and isinstance(value, (ast.Tuple, ast.List)) \
            and len(target.elts) == len(value.elts):
        return [pair for part, part_value in zip(target.elts, value.elts) for pair in assigned(part, part_value)]
    fields = fields_of_target(target)
    if not fields:
        return []
    values = value.elts if len(fields) > 1 and isinstance(value, (ast.Tuple, ast.List)) else [value]
    return [(field, text) for field, part_value in zip(fields, values) if field for text in string_values(part_value)]


def results_written(function: ast.FunctionDef, positions: tuple[str | None, ...]) -> list[tuple[str, str]]:
    """(field, string) for the results of a function of RESULTS_WRITTEN."""
    if len(positions) == 1:
        return [(positions[0], text) for node in ast.walk(function) if isinstance(node, ast.Return) and node.value
                for text in string_values(node.value)]
    tuples = [node for node in ast.walk(function) if isinstance(node, ast.Tuple) and len(node.elts) == len(positions)]
    return [(field, text) for node in tuples for field, element in zip(positions, node.elts) if field
            for text in string_values(element)]


def written_into_fields_of_roles() -> dict[str, set[str]]:
    """Every string that the code writes into a role or an exit-type field: by assignment, as a dict entry, as a
    keyword argument (.update(role=...)), or as a result of a function of RESULTS_WRITTEN."""
    written = {field: set() for field in FIELDS_OF_ROLES}
    for path in modules():
        name = str(path.relative_to(ws.CODE))
        for node in ast.walk(ast.parse(path.read_text())):
            pairs = []
            if isinstance(node, ast.Assign):
                pairs = [pair for target in node.targets for pair in assigned(target, node.value)]
            elif isinstance(node, ast.Dict):
                pairs = [(key.value, text) for key, entry in zip(node.keys, node.values)
                         if isinstance(key, ast.Constant) and key.value in FIELDS_OF_ROLES
                         for text in string_values(entry)]
            elif isinstance(node, ast.Call):
                pairs = [(key.arg, text) for key in node.keywords if key.arg in FIELDS_OF_ROLES
                         for text in string_values(key.value)]
            elif isinstance(node, ast.FunctionDef) and (name, node.name) in RESULTS_WRITTEN:
                pairs = results_written(node, RESULTS_WRITTEN[(name, node.name)])
            for field, value in pairs:
                written[field].add(value)
    return written


def test_the_steps_write_the_documented_roles_and_exit_types_and_no_other() -> None:
    """The roles also come from the seed files (domain.ROLE_OF_SEED), the exit types also from the kinds of service
    in config.SERVICE_WORDS. An empty role is only the default of a lookup for an address without a row: step 2 writes
    a row with a role for every address it stores a transfer of."""
    written = written_into_fields_of_roles()
    assert written["role"] - {""} | set(domain.ROLE_OF_SEED.values()) == set(domain.ROLES)
    assert written["exit_type"] | {kind for kind, _ in config.SERVICE_WORDS} == set(domain.EXIT_TYPES)
