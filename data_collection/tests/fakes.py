"""Hand-made API answers for the clients' HTTP sessions, so that the code that reads an API runs without a network.

Answers is a transport adapter for requests: mounted on a requests.Session (Answers.session()), it answers every
request from a table instead of the network. The table is keyed by method, URL without query, query parameters and
json body. A request that the table does not hold raises Unanswered, which (like offline.NetworkBlocked) derives from
BaseException, so that no retry loop of the clients catches it.
"""
from __future__ import annotations

import json
from typing import Any
from urllib.parse import parse_qsl, urlsplit

import requests
from requests.adapters import BaseAdapter

Key = tuple[str, str, tuple[tuple[str, str], ...], str | None]
Answer = tuple[int, Any, dict[str, str]] | BaseException


class Unanswered(BaseException):
    """A request that the test did not prepare an answer for."""


def key_of(method: str, url: str, params: dict[str, Any] | None = None, body: Any = None) -> Key:
    parts = urlsplit(url)
    query = dict(parse_qsl(parts.query, keep_blank_values=True))
    query.update({name: str(value) for name, value in (params or {}).items()})
    return (method.upper(), f"{parts.scheme}://{parts.netloc}{parts.path}", tuple(sorted(query.items())),
            json.dumps(body, sort_keys=True) if body is not None else None)


class Answers(BaseAdapter):
    def __init__(self) -> None:
        super().__init__()
        self.table: dict[Key, list[Answer]] = {}
        self.asked: list[Key] = []
        self.timeouts: list[Any] = []
        self.user_agents: list[str | None] = []

    def session(self) -> requests.Session:
        """A session whose https requests this table answers."""
        session = requests.Session()
        session.mount("https://", self)
        return session

    def on(self, method: str, url: str, payload: Any = None, *, params: dict[str, Any] | None = None,
           body: Any = None, status: int = 200, headers: dict[str, str] | None = None) -> None:
        """Answer `method url?params` (with this json body) with `payload` as json and this status."""
        self.table[key_of(method, url, params, body)] = [(status, payload, headers or {})]

    def in_turn(self, method: str, url: str, answers: list[Answer], *, params: dict[str, Any] | None = None,
                body: Any = None) -> None:
        """Answer the same request with these answers one after the other; the last one stays. An answer is
        (status, json payload, headers), or an exception that the request raises."""
        self.table[key_of(method, url, params, body)] = list(answers)

    def get(self, url: str, payload: Any = None, **kwargs: Any) -> None:
        self.on("GET", url, payload, **kwargs)

    def post(self, url: str, body: Any, payload: Any = None, **kwargs: Any) -> None:
        self.on("POST", url, payload, body=body, **kwargs)

    def send(self, request: requests.PreparedRequest, **kwargs: Any) -> requests.Response:
        body = json.loads(request.body) if request.body else None
        key = key_of(request.method or "GET", request.url or "", body=body)
        self.asked.append(key)
        self.timeouts.append(kwargs.get("timeout"))
        self.user_agents.append(request.headers.get("User-Agent"))
        if key not in self.table:
            raise Unanswered(f"no answer prepared for {key}")
        queue = self.table[key]
        answer = queue.pop(0) if len(queue) > 1 else queue[0]
        if isinstance(answer, BaseException):
            raise answer
        status, payload, headers = answer
        response = requests.Response()
        response.status_code = status
        response._content = b"" if payload is None else json.dumps(payload).encode()
        response.headers.update(headers)
        response.encoding = "utf-8"
        response.url = request.url or ""
        response.request = request
        return response

    def close(self) -> None:
        pass

    def count(self, url_start: str) -> int:
        """How many requests went to URLs that start with url_start."""
        return sum(1 for _, url, _, _ in self.asked if url.startswith(url_start))
