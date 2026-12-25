import httpx
import pytest
import respx

from smobilpay.api.initiate import InitiateApi
from smobilpay.auth.oauth2 import OAuth2TokenManager
from smobilpay.config import SmobilpayConfig
from smobilpay.exceptions import SmobilpayError
from smobilpay.http.transport import HttpTransport
from smobilpay.models import Bill, QuoteRequest, QuoteResponse, Subscription


@pytest.fixture
def api():
    cfg = SmobilpayConfig(
        base_url="https://api.example.invalid",
        public_key="pub",
        secret_key="sec",
    )
    client = httpx.Client()
    return InitiateApi(HttpTransport(cfg, client, OAuth2TokenManager(cfg, client)))


def _ok_token() -> httpx.Response:
    return httpx.Response(
        200, json={"access_token": "BEARER", "token_type": "Bearer", "expires_in": 3600}
    )


@pytest.mark.unit
class TestBills:
    def test_calls_get_v2_bill(self, api, load_fixture):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            route = mock.get("/v2/bill").mock(
                return_value=httpx.Response(200, json=[load_fixture("bill_response")])
            )
            rows = api.bills(merchant="ENEO", service_id=10039, service_number="203157530")
            assert len(rows) == 1
            assert isinstance(rows[0], Bill)
            params = route.calls.last.request.url.params
            assert params["merchant"] == "ENEO"
            assert params["serviceid"] == "10039"
            assert params["serviceNumber"] == "203157530"

    def test_single_object_raises(self, api, load_fixture):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            mock.get("/v2/bill").mock(
                return_value=httpx.Response(200, json=load_fixture("bill_response"))
            )
            with pytest.raises(SmobilpayError):
                api.bills(merchant="ENEO", service_id=10039, service_number="203157530")


@pytest.mark.unit
class TestSubscriptions:
    def test_calls_get_v2_subscription_with_service_number(self, api, load_fixture):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            route = mock.get("/v2/subscription").mock(
                return_value=httpx.Response(200, json=[load_fixture("subscription_response")])
            )
            rows = api.subscriptions(
                merchant="CMSABC", service_id=5000, service_number="0000000101"
            )
            assert len(rows) == 1
            assert isinstance(rows[0], Subscription)
            params = route.calls.last.request.url.params
            assert params["serviceNumber"] == "0000000101"
            assert "customerNumber" not in params

    def test_calls_get_v2_subscription_with_customer_number(self, api, load_fixture):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            route = mock.get("/v2/subscription").mock(
                return_value=httpx.Response(200, json=[load_fixture("subscription_response")])
            )
            api.subscriptions(merchant="CMSABC", service_id=5000, customer_number="C-1")
            params = route.calls.last.request.url.params
            assert params["customerNumber"] == "C-1"
            assert "serviceNumber" not in params

    def test_at_least_one_identifier_required(self, api):
        with pytest.raises(ValueError):
            api.subscriptions(merchant="X", service_id=1)


@pytest.mark.unit
class TestQuote:
    def test_posts_v2_quotestd(self, api, load_fixture):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            route = mock.post("/v2/quotestd").mock(
                return_value=httpx.Response(200, json=load_fixture("quote_response"))
            )
            quote = api.quote(QuoteRequest(amount=500, pay_item_id="PI-1"))
            assert isinstance(quote, QuoteResponse)
            assert quote.quote_id == "11111111-2222-3333-4444-555555555555"
            body = route.calls.last.request.read().replace(b" ", b"")
            assert b'"payItemId":"PI-1"' in body
            assert b'"amount":500' in body

    @pytest.mark.parametrize("quote_id", [None, "", " "])
    def test_response_without_quote_id_raises(self, api, load_fixture, quote_id):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            mock.post("/v2/quotestd").mock(
                return_value=httpx.Response(
                    200, json={**load_fixture("quote_response"), "quoteId": quote_id}
                )
            )
            with pytest.raises(SmobilpayError):
                api.quote(QuoteRequest(amount=500, pay_item_id="PI-1"))

    def test_empty_response_raises(self, api):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            mock.post("/v2/quotestd").mock(return_value=httpx.Response(200))
            with pytest.raises(SmobilpayError):
                api.quote(QuoteRequest(amount=500, pay_item_id="PI-1"))
