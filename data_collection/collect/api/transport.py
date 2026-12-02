"""How every request to an API is sent: a pause between calls, retries, and counters.

Each API client (Blockscout, the Bitcoin APIs, TronGrid) sends its requests through its own Transport: one HTTP
session with the project's User-Agent, at most one call every `delay` seconds, and counters of calls and retries. A
call that fails, or an answer that refuses (rate limit 429, server error 5xx), is tried again after a wait. How often
and how long is the client's rule (Retries): the APIs need different rules, and a rule decides which answers end up
missing, so each client keeps its own.

No file is read or written here. Each client module of this folder makes its Transport.
"""
from __future__ import annotations

import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

import requests

USER_AGENT = "network-science-student-project (University of Zurich)"
RequestError = requests.RequestException    # raised by a request that fails, or when an answer is not json
HTTPError = requests.HTTPError              # raised for an answer with an error status (4xx, 5xx)
Response = requests.Response


def refused(response: Response) -> bool:
    """A rate limit (429) or a server error (5xx): the API did not answer this time."""
    return response.status_code == 429 or response.status_code >= 500


@dataclass(frozen=True, slots=True)
class Retries:
    """How a client tries a request again.

    attempts  rounds of calls before it gives up; a round asks each URL of the request once
    wait      seconds to wait after a round without an answer, from the number of the round (0, 1, ...) and the
              refusing answers of that round (none if every call of the round failed)
    errors    the exceptions of a call that count as a failed call; any other exception stops the run
    message   printed before a wait longer than 30 s, with {wait} filled in; '' prints nothing
    """
    attempts: int
    wait: Callable[[int, list[Response]], float]
    errors: tuple[type[Exception], ...] = (requests.RequestException,)
    message: str = ""


class Transport:
    """The HTTP session of one API client, its pause between calls and its counters."""

    def __init__(self, delay: float, session: requests.Session | None = None,
                 sleep: Callable[[float], None] = time.sleep, clock: Callable[[], float] = time.time) -> None:
        self.delay = delay              # seconds from the start of one call to the start of the next, at least
        self.session = session or requests.Session()
        self.session.headers["User-Agent"] = USER_AGENT
        self.sleep, self.clock = sleep, clock
        self.calls = 0                  # every call sent, the ones that failed or were refused included
        self.retries = 0                # calls that failed or were refused
        self.last_call = 0.0

    def answer(self, method: str, url: str, retries: Retries, **options: Any) -> Response | None:
        """The first answer from `url` that does not refuse, or None if none came in `retries.attempts` calls.
        `options` are those of requests (params, json, timeout)."""
        found = self.first_answer(method, [url], retries, **options)
        return found[1] if found else None

    def first_answer(self, method: str, urls: Sequence[str], retries: Retries,
                     **options: Any) -> tuple[str, Response] | None:
        """Asks the URLs in their order, round after round, until one gives an answer that does not refuse; returns
        that URL and its answer. After a round without such an answer it waits; None after `retries.attempts`
        rounds."""
        for attempt in range(retries.attempts):
            refusals = []
            for url in urls:
                response = self.call(method, url, retries.errors, **options)
                if response is not None and not refused(response):
                    return url, response
                self.retries += 1
                if response is not None:
                    refusals.append(response)
            wait = retries.wait(attempt, refusals)
            if wait > 30 and retries.message:
                print(retries.message.format(wait=wait), flush=True)
            self.sleep(wait)
        return None

    def call(self, method: str, url: str, errors: tuple[type[Exception], ...], **options: Any) -> Response | None:
        """One call, sent after the pause since the previous one; None if it failed with one of `errors`."""
        pause = self.delay - (self.clock() - self.last_call)
        if pause > 0:
            self.sleep(pause)
        self.last_call = self.clock()
        self.calls += 1
        try:
            return self.session.request(method, url, **options)
        except errors:
            return None
