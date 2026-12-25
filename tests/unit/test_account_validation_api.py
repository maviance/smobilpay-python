"""Unit tests for AccountValidationApi — /v2/verify, /v2/validate."""

from __future__ import annotations

import httpx
import pytest
import respx

from smobilpay.api.account_validation import AccountValidationApi
from smobilpay.auth.oauth2 import OAuth2TokenManager
from smobilpay.config import SmobilpayConfig
from smobilpay.exceptions import SmobilpayApiError, SmobilpayError
from smobilpay.http.transport import HttpTransport
from smobilpay.models import AccountStatus


@pytest.fixture
def api():
    cfg = SmobilpayConfig(
        base_url="https://api.example.invalid",
        public_key="pub",
        secret_key="sec",
    )
    client = httpx.Client()
    return AccountValidationApi(HttpTransport(cfg, client, OAuth2TokenManager(cfg, client)))


def _ok_token() -> httpx.Response:
    return httpx.Response(
        200, json={"access_token": "BEARER", "token_type": "Bearer", "expires_in": 3600}
    )


@pytest.mark.unit
class TestVerifyServiceNumber:
    @pytest.mark.parametrize(
        "body,expected",
        [(b"true", True), (b"false", False), (b'"true"', True), (b'"false"', False)],
    )
    def test_returns_the_boolean_from_the_body(self, api, body, expected):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            route = mock.get("/v2/verify").mock(return_value=httpx.Response(200, content=body))
            ok = api.verify_service_number(
                merchant="ENEO", service_id=10039, service_number="203157530"
            )
            assert ok is expected
            params = route.calls.last.request.url.params
            assert params["merchant"] == "ENEO"
            assert params["serviceid"] == "10039"
            assert params["serviceNumber"] == "203157530"

    @pytest.mark.parametrize(
        "body", [b"", b"null", b"1", b"0", b'"yes"', b'""', b"[true]", b"[]", b'{"valid": true}']
    )
    def test_anything_but_a_boolean_raises(self, api, body):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            mock.get("/v2/verify").mock(return_value=httpx.Response(200, content=body))
            with pytest.raises(SmobilpayError):
                api.verify_service_number("ENEO", 10039, "203157530")

    def test_returns_false_on_404(self, api):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            mock.get("/v2/verify").mock(
                return_value=httpx.Response(404, json={"respCode": 40404, "devMsg": "not found"})
            )
            assert api.verify_service_number("ENEO", 10039, "999") is False

    def test_non_404_4xx_propagates_api_error(self, api):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            mock.get("/v2/verify").mock(
                return_value=httpx.Response(
                    400, json={"respCode": 40408, "devMsg": "not supported"}
                )
            )
            with pytest.raises(SmobilpayApiError):
                api.verify_service_number("ENEO", 10039, "x")


@pytest.mark.unit
class TestValidateAccount:
    def test_calls_get_v2_validate(self, api, load_fixture):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            route = mock.get("/v2/validate").mock(
                return_value=httpx.Response(200, json=load_fixture("customer_account"))
            )
            acct = api.validate_account(destination="237677389120", service_id=20053)
            assert acct.status is AccountStatus.VERIFIED
            params = route.calls.last.request.url.params
            assert params["destination"] == "237677389120"
            assert params["serviceId"] == "20053"  # camelCase!
