"""What the modules import and which files they open: only the transport of the API clients (collect/api/transport.py)
imports requests, only the stores of collect/cache.py read and write cache files, and no module imports a script that
is run from the command line or a name that starts with an underscore."""
from __future__ import annotations

import ast
from pathlib import Path

import workspace as ws
from test_command_lines import ENTRY_POINTS


def modules() -> list[Path]:
    return sorted(ws.CODE.glob("*.py")) + sorted((ws.CODE / "collect").rglob("*.py"))


def imports_of(path: Path) -> list[tuple[str, list[str]]]:
    """(module, names) of every import statement in a file; names is empty for `import module`."""
    found = []
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            found += [(alias.name, []) for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            found.append((node.module or "", [alias.name for alias in node.names]))
    return found


def test_only_the_transport_imports_requests() -> None:
    importing = sorted(str(path.relative_to(ws.CODE)) for path in modules()
                       if any(module.split(".")[0] == "requests" for module, _ in imports_of(path)))
    assert importing == ["collect/api/transport.py"]


def docstrings(tree: ast.Module) -> set[int]:
    """The ids of the docstring nodes of a module, its classes and functions."""
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef)) and ast.get_docstring(node) is not None:
            found.add(id(node.body[0].value))
    return found


def json_file_names(tree: ast.Module) -> list[ast.Constant]:
    """The strings outside docstrings that end like the name of a json file, also the parts of f-strings."""
    skip = docstrings(tree)
    return [node for node in ast.walk(tree) if isinstance(node, ast.Constant) and isinstance(node.value, str)
            and node.value.endswith((".json", ".json.gz")) and id(node) not in skip]


def files_of_json_mappings(tree: ast.Module) -> set[int]:
    """The ids of the file names given to a JsonMapping store (as in JsonMapping(folder / "activity.json"))."""
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and ast.unparse(node.func) == "JsonMapping":
            found |= {id(n) for n in ast.walk(node.args[0]) if isinstance(n, ast.Constant)}
    return found


def test_only_the_stores_read_and_write_cache_files() -> None:
    """No module but collect/cache.py imports gzip, zlib or shutil or names a .json.gz file. A plain json file named
    elsewhere is a run record (..._info.json) or the file of a JsonMapping store."""
    for path in modules():
        name = str(path.relative_to(ws.CODE))
        if name == "collect/cache.py":
            continue
        tree = ast.parse(path.read_text())
        imported = {module.split(".")[0] for module, _ in imports_of(path)}
        assert not imported & {"gzip", "zlib", "shutil"}, f"{name} imports {imported & {'gzip', 'zlib', 'shutil'}}"
        mapping_files = files_of_json_mappings(tree)
        for node in json_file_names(tree):
            assert not node.value.endswith(".json.gz"), f"{name}:{node.lineno} names a gzip json file"
            assert node.value.endswith("info.json") or id(node) in mapping_files, \
                f"{name}:{node.lineno} names the json file {node.value!r}"


def test_no_module_imports_a_script_or_a_private_name() -> None:
    scripts = set(ENTRY_POINTS)
    for path in modules():
        for module, names in imports_of(path):
            assert module.split(".")[0] not in scripts, f"{path.name} imports the script {module}"
            assert not any(n.startswith("_") for n in names), f"{path.name} imports {names} from {module}"
