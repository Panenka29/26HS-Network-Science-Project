"""The reference data of the replay tests: a folder laid out like data/, named by the environment variable
REFERENCE_DATA (tests/conftest.py, fixture reference_data). Without it the replay tests are skipped."""
from __future__ import annotations

from pathlib import Path

import workspace as ws


def test_the_reference_data_is_named_by_the_variable_reference_data(tmp_path: Path) -> None:
    assert ws.reference_data_folder({"REFERENCE_DATA": str(tmp_path)}) == tmp_path
    assert ws.reference_data_folder({"REFERENCE_DATA": ""}) is None
    assert ws.reference_data_folder({}) is None
