"""Blocks the network in every Python process that has this folder on its PYTHONPATH: Python imports sitecustomize
when it starts. final_run.py starts each step as a process of its own, so a run of it gets this folder on the
PYTHONPATH it hands down, and offline.block_network() then holds in the run and in every step."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import offline  # noqa: E402  (tests/offline.py, found through the line above)

del sys.path[0]
offline.block_network()
