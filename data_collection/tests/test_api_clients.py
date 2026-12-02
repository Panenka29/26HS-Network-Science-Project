"""The rules by which the API clients send their requests: the pause between calls, the time-out, the User-Agent, how
often and after which waits a request is tried again, the order of the two Bitcoin APIs, and what is counted. These
rules decide which answers end up missing in a download. Answers are hand-made; waits are recorded, not slept.
Also: the one call that downloads a label list, and the personal Blockscout key, which no message shows."""
from __future__ import annotations

from pathlib import Path

import pytest
import requests

from collect import config
from collect.api import label_lists
from collect.api import transport as transport_module
from collect.api.bitcoin import BitcoinApis
from collect.api.blockscout import Blockscout
from collect.api.transport import Retries, Transport
from collect.api.trongrid import TronGrid
from collect.cache import InMemory, JsonMapping
from collect.domain import unix
from collect.holdings import tron as tron_holdings
from collect.snapshots import Seeds, window
from collect.trace.tron import TronCaches, TronInputs, TronTracer

import fakes

V2 = "https://eth.blockscout.com/api/v2"
MEMPOOL, BLOCKSTREAM = config.BITCOIN_API, config.BITCOIN_API_FALLBACK
TRONGRID = config.TRON_API
DOWN = requests.ConnectionError("connection refused")
USER_AGENT = "network-science-student-project (University of Zurich)"


def refused(status: int = 429, **headers: str) -> tuple[int, None, dict[str, str]]:
    return status, None, headers


# ---------- the transport ----------

def test_calls_are_paced_by_the_clock() -> None:
    """A call waits until `delay` seconds have passed since the start of the previous one."""
    import fakes
    answers, now, slept = fakes.Answers(), [1000.0], []
    answers.get("https://api.test/x", {"ok": True})

    def sleep(seconds: float) -> None:
        slept.append(seconds)
        now[0] += seconds

    transport = Transport(0.4, answers.session(), sleep=sleep, clock=lambda: now[0])
    once = Retries(1, lambda attempt, refusals: 0)
    for _ in range(3):
        transport.answer("GET", "https://api.test/x", once)
        now[0] += 0.1                                        # the answer takes 0.1 s
    assert slept == [pytest.approx(0.3), pytest.approx(0.3)]
    assert (transport.calls, transport.retries) == (3, 0)


def test_every_session_sends_the_projects_user_agent(answers: fakes.Answers, blockscout: Blockscout,
                                                     bitcoin: BitcoinApis, trongrid: TronGrid) -> None:
    answers.get(f"{V2}/addresses/0xa", {})
    answers.get(f"{MEMPOOL}/tx/t", {})
    answers.post(f"{TRONGRID}/wallet/getcontract", {"value": "TA", "visible": True}, {})
    blockscout.get("addresses/0xa")
    bitcoin.get("tx/t")
    trongrid.contract("TA")
    assert answers.user_agents == [USER_AGENT] * 3
    assert transport_module.USER_AGENT == USER_AGENT


def test_each_client_keeps_its_pause_between_calls_and_time_out(answers: fakes.Answers, blockscout: Blockscout,
                                                                bitcoin: BitcoinApis, trongrid: TronGrid) -> None:
    assert (Blockscout().transport.delay, BitcoinApis().transport.delay, TronGrid().transport.delay) == (0.4, 0.5, 1.2)
    for client in (Blockscout(), BitcoinApis(), TronGrid()):
        assert client.transport.session.headers["User-Agent"] == USER_AGENT
    answers.get(f"{V2}/addresses/0xa", {})
    answers.get(f"{MEMPOOL}/tx/t", {})
    answers.post(f"{TRONGRID}/wallet/gettransactionbyid", {"value": "h"}, {})
    answers.get(f"{TRONGRID}/v1/accounts/TA", {"data": []})
    blockscout.get("addresses/0xa")
    bitcoin.get("tx/t")
    trongrid.transaction("h")
    trongrid.pages("accounts/TA", {})
    assert answers.timeouts == [120, 30, 30, 30]


# ---------- Blockscout ----------

def test_blockscout_waits_for_its_rate_limit_to_reset(answers: fakes.Answers, blockscout: Blockscout,
                                                      waits: list[float], capsys: pytest.CaptureFixture[str]) -> None:
    answers.in_turn("GET", f"{V2}/addresses/0xa", [refused(429, **{"x-ratelimit-reset": "45000"}),
                                                   refused(503, **{"x-ratelimit-reset": "2000000"}),
                                                   DOWN, (200, {"hash": "0xa"}, {})])
    assert blockscout.get("addresses/0xa") == {"hash": "0xa"}
    assert waits == [45.0, 960, 15]
    assert capsys.readouterr().out == ("    rate limit reached, waiting 45 s\n"
                                       "    rate limit reached, waiting 960 s\n")
    assert (blockscout.calls, blockscout.retries) == (4, 3)


def test_blockscout_gives_up_after_five_attempts(answers: fakes.Answers, blockscout: Blockscout,
                                                 waits: list[float]) -> None:
    answers.in_turn("GET", f"{V2}/addresses/0xa", [DOWN, refused(500)], params={"full": "true"})
    with pytest.raises(RuntimeError, match=r"^no answer after 5 attempts: https://eth.blockscout.com/api/v2/"
                                           r"addresses/0xa \{'full': 'true'\}$"):
        blockscout.get("addresses/0xa", {"full": True})
    assert waits == [5, 10, 15, 20, 25]
    assert (blockscout.calls, blockscout.retries) == (5, 5)


def test_blockscout_lets_other_errors_through(answers: fakes.Answers, blockscout: Blockscout) -> None:
    answers.get(f"{V2}/addresses/0xbad", status=400)
    answers.in_turn("GET", f"{V2}/addresses/0xodd", [ValueError("not a request error")])
    with pytest.raises(requests.HTTPError):
        blockscout.get("addresses/0xbad")
    with pytest.raises(ValueError, match="not a request error"):
        blockscout.get("addresses/0xodd")
    assert blockscout.retries == 0


def test_blockscout_sends_a_personal_key(answers: fakes.Answers, blockscout: Blockscout) -> None:
    keyed = Blockscout(blockscout.transport, api_key="k1")
    answers.get(f"{V2}/addresses/0xa", {"ok": 1}, params={"filter": "to", "apikey": "k1"})
    assert keyed.get("addresses/0xa", {"filter": "to"}) == {"ok": 1}


def test_the_key_comes_from_the_environment_unless_given(answers: fakes.Answers, blockscout: Blockscout,
                                                         monkeypatch: pytest.MonkeyPatch) -> None:
    """Without api_key the client takes BLOCKSCOUT_API_KEY when it is made; an empty key sends none."""
    monkeypatch.setenv("BLOCKSCOUT_API_KEY", "k2")
    assert Blockscout(blockscout.transport).api_key == "k2"
    answers.get(f"{V2}/addresses/0xa", {"ok": 1}, params={"filter": "to"})
    assert Blockscout(blockscout.transport, api_key="").get("addresses/0xa", {"filter": "to"}) == {"ok": 1}
    monkeypatch.delenv("BLOCKSCOUT_API_KEY")
    assert Blockscout(blockscout.transport).api_key is None


def test_no_message_or_error_shows_the_personal_key(answers: fakes.Answers, blockscout: Blockscout,
                                                    capsys: pytest.CaptureFixture[str]) -> None:
    """The key goes with every request; the errors and the printed messages show *** in its place."""
    key = "personal-key-0123"
    keyed = Blockscout(blockscout.transport, api_key=key)
    answers.in_turn("GET", f"{V2}/addresses/0xa", [DOWN], params={"apikey": key})
    answers.get(f"{V2}/addresses/0xbad", status=400, params={"apikey": key})
    with pytest.raises(RuntimeError) as no_answer:
        keyed.get("addresses/0xa")
    with pytest.raises(requests.HTTPError) as error_status:
        keyed.get("addresses/0xbad")
    assert str(no_answer.value) == f"no answer after 5 attempts: {V2}/addresses/0xa {{'apikey': '***'}}"
    assert str(error_status.value).endswith(f"{V2}/addresses/0xbad?apikey=***")
    assert error_status.value.response.status_code == 400

    start, end = "2026-10-29T20:00:00.000000Z", "2026-11-12T20:00:00.000000Z"
    answers.get(f"{V2}/addresses/0xa/transactions", {"items": []}, params={"filter": "from", "apikey": key})
    answers.get(f"{V2}/addresses/0xa/token-transfers", {"items": []},
                params={"filter": "from", "type": "ERC-20", "apikey": key})
    answers.in_turn("GET", f"{V2}/addresses/0xa/internal-transactions", [DOWN], params={"filter": "from", "apikey": key})
    answers.in_turn("GET", "https://eth.blockscout.com/api", [DOWN], params={
        "module": "block", "action": "getblocknobytime", "timestamp": unix(start), "closest": "after", "apikey": key})
    assert keyed.transfers("0xa", "from", start, end, 1) == ([], {}, False)
    printed = capsys.readouterr().out
    assert "    ! skipped internal-transactions of 0xa: no answer after 5 attempts: https://eth.blockscout.com/api " in printed
    assert key not in printed and "'apikey': '***'" in printed


# ---------- the label lists ----------

def test_a_label_list_is_downloaded_in_one_call_with_the_projects_user_agent(answers: fakes.Answers) -> None:
    """One call, no retry: the text of any answer is returned as it came, and a failed call raises."""
    url = config.EXCHANGE_LIST_URL
    answers.in_turn("GET", url, [(200, "rows", {}), (503, "busy", {}), DOWN])
    transport = Transport(0, answers.session())
    assert label_lists.download(url, transport) == '"rows"'
    assert label_lists.download(url, transport) == '"busy"'
    with pytest.raises(requests.ConnectionError):
        label_lists.download(url, transport)
    assert answers.user_agents == [USER_AGENT] * 3 and answers.timeouts == [60] * 3
    assert (transport.calls, transport.retries) == (3, 0)


# ---------- the Bitcoin APIs ----------

def test_bitcoin_asks_the_fallback_in_the_same_round(answers: fakes.Answers, bitcoin: BitcoinApis, waits: list[float],
                                                     capsys: pytest.CaptureFixture[str]) -> None:
    answers.in_turn("GET", f"{MEMPOOL}/tx/t", [refused(429, **{"retry-after": "40"}), DOWN])
    answers.in_turn("GET", f"{BLOCKSTREAM}/tx/t", [refused(429, **{"retry-after": "20"}), (200, {"txid": "t"}, {})])
    assert bitcoin.get("tx/t") == {"txid": "t"}
    assert [url for _, url, _, _ in answers.asked] == [f"{MEMPOOL}/tx/t", f"{BLOCKSTREAM}/tx/t"] * 2
    assert waits == [40]
    assert capsys.readouterr().out == "    no Bitcoin API answered, waiting 40 s\n"
    assert (bitcoin.calls, bitcoin.retries, bitcoin.answers_by_api) == (4, 3, {BLOCKSTREAM: 1})


def test_bitcoin_gives_up_after_ten_rounds(answers: fakes.Answers, bitcoin: BitcoinApis, waits: list[float]) -> None:
    answers.get(f"{MEMPOOL}/tx/t", status=500)
    answers.in_turn("GET", f"{BLOCKSTREAM}/tx/t", [DOWN])
    with pytest.raises(RuntimeError, match=r"^no answer after 10 rounds: tx/t$"):
        bitcoin.get("tx/t")
    assert waits == [15, 30, 60, 120, 240, 480, 600, 600, 600, 600]
    assert (bitcoin.calls, bitcoin.retries, bitcoin.answers_by_api) == (20, 20, {})


def test_bitcoin_without_a_fallback(answers: fakes.Answers, bitcoin: BitcoinApis, waits: list[float]) -> None:
    alone = BitcoinApis(bitcoin.transport, fallback="")
    answers.in_turn("GET", f"{MEMPOOL}/tx/t", [refused(503), (200, {"txid": "t"}, {})])
    assert alone.get("tx/t") == {"txid": "t"}
    assert answers.count(BLOCKSTREAM) == 0 and waits == [15]
    assert BitcoinApis(bitcoin.transport, fallback=MEMPOOL).apis == [MEMPOOL]


def test_bitcoin_extra_pause(bitcoin: BitcoinApis, waits: list[float]) -> None:
    bitcoin.pause(0.5)
    assert waits == [0.5]


# ---------- TronGrid ----------

def test_trongrid_transaction_waits_retry_after(answers: fakes.Answers, trongrid: TronGrid, waits: list[float],
                                                capsys: pytest.CaptureFixture[str]) -> None:
    url = f"{TRONGRID}/wallet/gettransactionbyid"
    answers.in_turn("POST", url, [refused(429, **{"retry-after": "45"}), refused(500), DOWN, (200, {}, {})],
                    body={"value": "h"})
    assert trongrid.transaction("h") == {}
    assert waits == [45, 20, 15]
    assert capsys.readouterr().out == "    TronGrid refused, waiting 45 s\n"
    answers.in_turn("POST", url, [ValueError("not a request error")], body={"value": "v"})
    with pytest.raises(ValueError):
        trongrid.transaction("v")


def test_trongrid_transaction_gives_up_after_six_attempts(answers: fakes.Answers, trongrid: TronGrid,
                                                          waits: list[float],
                                                          capsys: pytest.CaptureFixture[str]) -> None:
    answers.on("POST", f"{TRONGRID}/wallet/gettransactionbyid", body={"value": "h"}, status=429)
    with pytest.raises(RuntimeError, match=r"^TronGrid did not answer for h$"):
        trongrid.transaction("h")
    assert waits == [10, 20, 40, 80, 160, 320]
    assert capsys.readouterr().out == "".join(f"    TronGrid refused, waiting {seconds} s\n" for seconds in (40, 80,
                                                                                                             160, 320))
    assert (trongrid.calls, trongrid.retries) == (6, 6)


def test_trongrid_pages_count_any_error_as_a_failed_call(answers: fakes.Answers, trongrid: TronGrid, waits: list[float],
                                                         capsys: pytest.CaptureFixture[str]) -> None:
    url = f"{TRONGRID}/v1/accounts/TA/transactions"
    answers.in_turn("GET", url, [ValueError("broken answer"), refused(429, **{"retry-after": "50"}),
                                 (200, {"data": [1]}, {})])
    assert trongrid.pages("accounts/TA/transactions", {}) == ([1], True)
    assert waits == [5, 50] and capsys.readouterr().out == ""
    answers.on("GET", url, status=502)
    with pytest.raises(RuntimeError, match=f"^TronGrid did not answer: {url}$"):
        trongrid.pages("accounts/TA/transactions", {})


def test_trongrid_contract_calls_double_their_wait(answers: fakes.Answers, trongrid: TronGrid, waits: list[float],
                                                   capsys: pytest.CaptureFixture[str]) -> None:
    body = {"value": "TC", "visible": True}
    answers.in_turn("POST", f"{TRONGRID}/wallet/getcontract", [refused(429, **{"retry-after": "99"}),
                                                              ValueError("broken"), refused(502),
                                                              (200, {"bytecode": "60"}, {})], body=body)
    assert trongrid.contract("TC") == {"bytecode": "60"}
    assert waits == [10, 10, 40] and capsys.readouterr().out == ""
    answers.on("POST", f"{TRONGRID}/wallet/getcontract", body=body, status=500)
    with pytest.raises(RuntimeError, match="^TronGrid did not answer: getcontract TC$"):
        trongrid.contract("TC")


def test_a_contract_check_without_answer_counts_as_a_plain_wallet(answers: fakes.Answers, trongrid: TronGrid,
                                                                  tmp_path: Path) -> None:
    """The Tron tracer follows an address that TronGrid never answers about as a plain wallet."""
    answers.on("POST", f"{TRONGRID}/wallet/getcontract", body={"value": "TQ", "visible": True}, status=503)
    start, end = window("binance", 14)
    contracts = JsonMapping(tmp_path / "contracts.json")
    tracer = TronTracer(start, end, tmp_path / "tron_until_x", trongrid, TronCaches(InMemory(), contracts),
                        TronInputs(Seeds({}, {}), set(), {}))
    assert tracer.contract("TQ") == [False, ""]
    assert contracts.path.read_text() == '{"TQ": [false, ""]}'
    assert trongrid.calls == 6


def test_usdt_blacklist_without_answer_is_none(answers: fakes.Answers, trongrid: TronGrid) -> None:
    from collect.domain import TRON_USDT, tron_hex20
    address = TRON_USDT
    body = {"owner_address": address, "contract_address": TRON_USDT, "function_selector": "isBlackListed(address)",
            "parameter": tron_hex20(address).rjust(64, "0"), "visible": True}
    answers.on("POST", f"{TRONGRID}/wallet/triggerconstantcontract", body=body, status=500)
    assert tron_holdings.usdt_blacklisted(trongrid, address) is None
    assert trongrid.calls == 6
