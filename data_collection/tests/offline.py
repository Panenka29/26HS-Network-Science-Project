"""Run one script of data_collection/ with every network connection refused.

    python tests/offline.py step2_trace.py binance --days 14 --hops 5 --tag fbi_theft_hops5

The script runs as `python <script> <arguments>` would run it, from the current folder. Resolving a host name or
opening a connection raises NetworkBlocked. It derives from BaseException, not from Exception: the scripts catch
request errors, wait and retry, so only an exception they do not catch makes a download stop the run at once.
"""
import runpy
import socket
import sys
from pathlib import Path


class NetworkBlocked(BaseException):
    """Raised when code tries to resolve a host name or to open a connection."""


def refuse(*args: object, **kwargs: object) -> None:
    raise NetworkBlocked("no network: every answer must come from the cache")


def block_network() -> None:
    """Replace the two socket functions that every connection goes through."""
    socket.socket.connect = refuse
    socket.getaddrinfo = refuse


def main() -> None:
    script = Path(sys.argv[1])
    sys.argv = sys.argv[1:]
    sys.path[0] = str(script.resolve().parent)
    block_network()
    runpy.run_path(str(script), run_name="__main__")


if __name__ == "__main__":
    main()
