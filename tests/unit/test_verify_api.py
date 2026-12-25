"""Unit tests for VerifyApi — /v2/ping, /v2/account, /v2/historystd, /v2/verifytx."""

from __future__ import annotations

import httpx
import pytest
import respx

from smobilpay.api.verify import VerifyApi
from smobilpay.auth.oauth2 import OAuth2TokenManager
from smobilpay.config import SmobilpayConfig
from smobilpay.exceptions import SmobilpayError
from smobilpay.http.transport import HttpTransport
from smobilpay.models import PaymentStatus, PaymentStatusType, Ping


@pytest.fixture
def api():
    cfg = SmobilpayConfig(
        base_url="https://api.example.invalid",
        public_key="pub",
        secret_key="sec",
    )
    client = httpx.Client()
    return VerifyApi(HttpTransport(cfg, client, OAuth2TokenManager(cfg, client)))


def _ok_token() -> httpx.Response:
    return httpx.Response(
        200, json={"access_token": "BEARER", "token_type": "Bearer", "expires_in": 3600}
    )


@pytest.mark.unit
class TestPing:
    def test_calls_get_v2_ping(self, api, load_fixture):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            route = mock.get("/v2/ping").mock(
                return_value=httpx.Response(200, json=load_fixture("ping_response"))
            )
            pong = api.ping()
            assert isinstance(pong, Ping)
            assert route.called


@pytest.mark.unit
class TestAccount:
    def test_calls_get_v2_account(self, api, load_fixture):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            mock.get("/v2/account").mock(
                return_value=httpx.Response(200, json=load_fixture("account_response"))
            )
            acct = api.account()
            assert acct.agent_id == "AG-001"


@pytest.mark.unit
class TestHistory:
    def test_history_by_date_range(self, api, load_fixture):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            route = mock.get("/v2/historystd").mock(
                return_value=httpx.Response(200, json=load_fixture("history_response"))
            )
            rows = api.history_by_date_range("2026-05-20", "2026-05-27")
            assert len(rows) == 1
            assert rows[0].status is PaymentStatusType.SUCCESS
            params = route.calls.last.request.url.params
            assert params["timestamp_from"] == "2026-05-20"
            assert params["timestamp_to"] == "2026-05-27"

    def test_history_by_ptn(self, api, load_fixture):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            route = mock.get("/v2/historystd").mock(
                return_value=httpx.Response(200, json=load_fixture("history_response"))
            )
            api.history_by_ptn("PTN-0001")
            assert route.calls.last.request.url.params["ptn"] == "PTN-0001"

    def test_history_by_trid(self, api, load_fixture):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            route = mock.get("/v2/historystd").mock(
                return_value=httpx.Response(200, json=load_fixture("history_response"))
            )
            api.history_by_trid("client-tx-1")
            assert route.calls.last.request.url.params["trid"] == "client-tx-1"


@pytest.mark.unit
class TestNonListResponse:
    @pytest.mark.parametrize("method", ["history_by_ptn", "history_by_trid", "verify_transaction"])
    def test_single_object_raises(self, api, load_fixture, method):
        with respx.mock(base_url="https://api.example.invalid", assert_all_called=False) as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            response = httpx.Response(200, json=load_fixture("payment_status"))
            mock.get("/v2/historystd").mock(return_value=response)
            mock.get("/v2/verifytx").mock(return_value=response)
            with pytest.raises(SmobilpayError):
                getattr(api, method)("X-1")


@pytest.mark.unit
class TestVerifyTransaction:
    @pytest.mark.parametrize(
        "path,method",
        [("/v2/verifytx", "verify_transaction"), ("/v2/historystd", "history_by_trid")],
    )
    def test_numeric_serviceid_is_accepted(self, api, load_fixture, path, method):
        row = {**load_fixture("payment_status"), "serviceid": 20053}
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            mock.get(path).mock(return_value=httpx.Response(200, json=[row]))
            rows = getattr(api, method)(trid="client-tx-1")
            assert rows[0].serviceid == "20053"

    def test_calls_get_v2_verifytx_with_ptn(self, api, load_fixture):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            route = mock.get("/v2/verifytx").mock(
                return_value=httpx.Response(200, json=[load_fixture("payment_status")])
            )
            rows = api.verify_transaction("PTN-0001")
            assert len(rows) == 1
            assert isinstance(rows[0], PaymentStatus)
            assert dict(route.calls.last.request.url.params) == {"ptn": "PTN-0001"}

    def test_calls_get_v2_verifytx_with_trid(self, api):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            route = mock.get("/v2/verifytx").mock(return_value=httpx.Response(200, json=[]))
            assert api.verify_transaction(trid="client-tx-1") == []
            assert dict(route.calls.last.request.url.params) == {"trid": "client-tx-1"}

    @pytest.mark.parametrize("kwargs", [{}, {"ptn": ""}, {"ptn": None, "trid": ""}])
    def test_at_least_one_identifier_required(self, api, kwargs):
        with pytest.raises(ValueError):
            api.verify_transaction(**kwargs)
