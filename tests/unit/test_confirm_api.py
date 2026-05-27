import httpx
import pytest
import respx

from smobilpay.api.confirm import ConfirmApi
from smobilpay.auth.oauth2 import OAuth2TokenManager
from smobilpay.config import SmobilpayConfig
from smobilpay.http.transport import HttpTransport
from smobilpay.models import CollectionRequest, CollectionResponse, PaymentStatusType


@pytest.fixture
def api():
    cfg = SmobilpayConfig(
        base_url="https://api.example.invalid",
        public_key="pub",
        secret_key="sec",
    )
    client = httpx.Client()
    return ConfirmApi(HttpTransport(cfg, client, OAuth2TokenManager(cfg, client)))


def _ok_token() -> httpx.Response:
    return httpx.Response(
        200, json={"access_token": "BEARER", "token_type": "Bearer", "expires_in": 3600}
    )


@pytest.mark.unit
class TestCollect:
    def test_posts_v2_collectstd(self, api, load_fixture):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            route = mock.post("/v2/collectstd").mock(
                return_value=httpx.Response(200, json=load_fixture("collection_response"))
            )
            resp = api.collect(
                CollectionRequest(
                    quote_id="Q1",
                    customer_phonenumber="237699999999",
                    customer_emailaddress="c@example.invalid",
                    trid="my-tx-1",
                )
            )
            assert isinstance(resp, CollectionResponse)
            assert resp.status is PaymentStatusType.PENDING
            body = route.calls.last.request.read().replace(b" ", b"")
            assert b'"quoteId":"Q1"' in body
            assert b'"customerPhonenumber":"237699999999"' in body
            assert b'"trid":"my-tx-1"' in body
