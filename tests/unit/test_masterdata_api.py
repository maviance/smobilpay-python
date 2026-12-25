"""Unit tests for MasterdataApi — /v2/merchant, /v2/service, /v2/product, etc."""

from __future__ import annotations

import httpx
import pytest
import respx

from smobilpay.api.masterdata import MasterdataApi
from smobilpay.auth.oauth2 import OAuth2TokenManager
from smobilpay.config import SmobilpayConfig
from smobilpay.exceptions import SmobilpayError
from smobilpay.http.transport import HttpTransport
from smobilpay.models import (
    Cashin,
    Cashout,
    Merchant,
    Product,
    Service,
    Topup,
    Voucher,
)


@pytest.fixture
def api():
    cfg = SmobilpayConfig(
        base_url="https://api.example.invalid",
        public_key="pub",
        secret_key="sec",
    )
    client = httpx.Client()
    return MasterdataApi(HttpTransport(cfg, client, OAuth2TokenManager(cfg, client)))


def _ok_token() -> httpx.Response:
    return httpx.Response(
        200, json={"access_token": "BEARER", "token_type": "Bearer", "expires_in": 3600}
    )


@pytest.mark.unit
class TestMerchants:
    def test_calls_get_v2_merchant(self, api, load_fixture):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            mock.get("/v2/merchant").mock(
                return_value=httpx.Response(200, json=[load_fixture("merchant_response")])
            )
            rows = api.merchants()
            assert len(rows) == 1
            assert isinstance(rows[0], Merchant)


@pytest.mark.unit
class TestServices:
    def test_calls_get_v2_service(self, api, load_fixture):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            mock.get("/v2/service").mock(
                return_value=httpx.Response(200, json=[load_fixture("service_response")])
            )
            rows = api.services()
            assert len(rows) == 1
            assert isinstance(rows[0], Service)


@pytest.mark.unit
class TestPerTypeProductLists:
    @pytest.mark.parametrize(
        "method,path,cls",
        [
            ("products", "/v2/product", Product),
            ("vouchers", "/v2/voucher", Voucher),
            ("topups", "/v2/topup", Topup),
            ("cashins", "/v2/cashin", Cashin),
            ("cashouts", "/v2/cashout", Cashout),
        ],
    )
    def test_calls_correct_endpoint_with_serviceid(self, api, load_fixture, method, path, cls):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            route = mock.get(path).mock(
                return_value=httpx.Response(200, json=[load_fixture("cashout_response")])
            )
            rows = getattr(api, method)(20053)
            assert len(rows) == 1
            assert isinstance(rows[0], cls)
            assert route.calls.last.request.url.params["serviceid"] == "20053"

    @pytest.mark.parametrize("method", ["products", "vouchers", "topups", "cashins", "cashouts"])
    def test_single_object_raises(self, api, load_fixture, method):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            mock.get(path__startswith="/v2/").mock(
                return_value=httpx.Response(200, json=load_fixture("cashout_response"))
            )
            with pytest.raises(SmobilpayError):
                getattr(api, method)(20053)

    def test_products_serviceid_optional(self, api, load_fixture):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            route = mock.get("/v2/product").mock(
                return_value=httpx.Response(200, json=[load_fixture("cashout_response")])
            )
            api.products()  # no serviceId
            assert "serviceid" not in route.calls.last.request.url.params
