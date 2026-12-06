"""What the code reads arrives as arguments: no module rebinds a global or sets a value of collect/config.py, only
collect/folders.py knows where the code lies (every other module of the package gets the folders it reads from its
caller), the API clients get their settings when they are made, the tracers, the linker and the finder get their
stores from the caller, and no class of the package changes another by extending it."""
from __future__ import annotations

import ast
import inspect
from pathlib import Path

import pytest

import workspace as ws
from collect.api.bitcoin import BitcoinApis
from collect.api.trongrid import TronGrid
from collect.checks.recoveries import Finder
from collect.thorchain.linker import Linker
from collect.trace.bitcoin import BitcoinTracer
from collect.trace.ethereum import Tracer
from collect.trace.tron import TronTracer


def modules() -> list[Path]:
    return sorted(ws.CODE.glob("*.py")) + sorted((ws.CODE / "collect").rglob("*.py"))


def test_no_module_rebinds_a_global() -> None:
    for path in modules():
        found = [n.lineno for n in ast.walk(ast.parse(path.read_text())) if isinstance(n, (ast.Global, ast.Nonlocal))]
        assert not found, f"{path.name}: global or nonlocal statement in line {found[0]}"


def test_no_module_sets_a_value_of_the_settings() -> None:
    for path in modules():
        tree = ast.parse(path.read_text())
        targets = [target for n in ast.walk(tree) if isinstance(n, (ast.Assign, ast.AugAssign, ast.AnnAssign))
                   for target in (n.targets if isinstance(n, ast.Assign) else [n.target])]
        found = [target.lineno for target in targets
                 if isinstance(target, ast.Attribute) and isinstance(target.value,
                                                                     ast.Name) and target.value.id == "config"]
        found += [n.lineno for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
                  and n.func.id == "setattr" and n.args and isinstance(n.args[0], ast.Name) and n.args[0].id == "config"]
        assert not found, f"{path.name}: a value of config is set in line {found[0]}"


def test_no_class_of_the_package_extends_another() -> None:
    """Only the store protocols of collect/cache.py have bases: typing.Protocol and another protocol."""
    for path in sorted((ws.CODE / "collect").rglob("*.py")):
        for n in ast.walk(ast.parse(path.read_text())):
            if isinstance(n, ast.ClassDef) and n.bases:
                names = [base.id for base in n.bases if isinstance(base, ast.Name)]
                assert "Protocol" in names, f"{path.name}: class {n.name} extends {', '.join(names)}"


def test_only_the_folders_module_knows_where_the_code_lies() -> None:
    package = sorted((ws.CODE / "collect").rglob("*.py"))
    naming = [str(path.relative_to(ws.CODE)) for path in package if "__file__" in path.read_text()]
    assert naming == ["collect/folders.py"]


@pytest.mark.parametrize("reader", [Tracer, TronTracer, BitcoinTracer, Linker, Finder],
                         ids=lambda reader: reader.__name__)
def test_stores_come_from_the_caller(reader: type) -> None:
    caches = inspect.signature(reader).parameters["caches"]
    assert caches.default is inspect.Parameter.empty


def test_clients_keep_the_settings_they_were_made_with() -> None:
    assert BitcoinApis(first="https://a.test", fallback="https://b.test").apis == ["https://a.test", "https://b.test"]
    trongrid = TronGrid(base="https://t.test", max_pages=2)
    assert (trongrid.base, trongrid.max_pages) == ("https://t.test", 2)
