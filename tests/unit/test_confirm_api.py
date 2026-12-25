import json

import httpx
import pytest
import respx

from smobilpay.api.confirm import ConfirmApi
from smobilpay.auth.oauth2 import OAuth2TokenManager
from smobilpay.config import SmobilpayConfig
from smobilpay.exceptions import SmobilpayApiError, SmobilpayAuthError, SmobilpayError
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


REQUEST = CollectionRequest(
    quote_id="Q1",
    customer_phonenumber="237699999999",
    customer_emailaddress="c@example.invalid",
    trid="my-tx-1",
)
HINT = "payment may have been executed"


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

    def test_string_prices_and_unknown_status_accepted(self, api, load_fixture):
        payload = load_fixture("collection_response")
        payload.update(priceLocalCur="510.00", priceSystemCur="0.83", status="BRANDNEW", tag=None)
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            mock.post("/v2/collectstd").mock(return_value=httpx.Response(200, json=payload))
            resp = api.collect(REQUEST)
            assert resp.ptn == "PTN-0001"
            assert resp.price_local_cur == 510.0
            assert resp.status is PaymentStatusType.UNKNOWN

    @pytest.mark.parametrize("ptn", [None, "", " "])
    def test_response_without_ptn_raises(self, api, load_fixture, ptn):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            mock.post("/v2/collectstd").mock(
                return_value=httpx.Response(
                    200, json={**load_fixture("collection_response"), "ptn": ptn, "pin": "4711"}
                )
            )
            with pytest.raises(SmobilpayError) as exc:
                api.collect(REQUEST)
            assert "4711" not in str(exc.value)
            assert HINT in str(exc.value)

    def test_non_ascii_content_type_is_accepted(self, api, load_fixture):
        headers = [(b"Content-Type", b"application/json; x=\xe9")]
        response = httpx.Response(
            200, headers=headers, content=json.dumps(load_fixture("collection_response"))
        )
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            mock.post("/v2/collectstd").mock(return_value=response)
            assert api.collect(REQUEST).ptn == "PTN-0001"

    @pytest.mark.parametrize("body", [b"", b"null", b"[]", b"{}"])
    def test_empty_response_raises(self, api, body):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            mock.post("/v2/collectstd").mock(return_value=httpx.Response(200, content=body))
            with pytest.raises(SmobilpayError) as exc:
                api.collect(REQUEST)
            assert HINT in str(exc.value)

    @pytest.mark.parametrize(
        "failure",
        [
            httpx.ReadTimeout("timed out"),
            httpx.ReadError("connection reset"),
            httpx.RemoteProtocolError("peer closed connection without sending complete body"),
            httpx.ConnectError("connection refused"),
        ],
    )
    def test_lost_answer_says_the_payment_may_have_been_executed(self, api, failure):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            mock.post("/v2/collectstd").mock(side_effect=failure)
            with pytest.raises(SmobilpayError) as exc:
                api.collect(REQUEST)
        assert type(exc.value) is SmobilpayError
        assert exc.value.__cause__ is failure
        assert str(failure) in str(exc.value)
        assert HINT in str(exc.value)

    @pytest.mark.parametrize("collect_was_rejected", [False, True])
    def test_failed_token_call_has_no_hint(self, api, collect_was_rejected):
        first = [_ok_token()] if collect_was_rejected else []
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(side_effect=[*first, httpx.ReadTimeout("timed out")])
            if collect_was_rejected:
                mock.post("/v2/collectstd").mock(return_value=httpx.Response(401))
            with pytest.raises(SmobilpayAuthError) as exc:
                api.collect(REQUEST)
        assert HINT not in str(exc.value)


@pytest.mark.unit
class TestCollectApiErrors:
    """After a 408 or 5xx the outcome of the payment is unknown, after other 4xx it is not."""

    @staticmethod
    def _error(api, response: httpx.Response) -> SmobilpayApiError:
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            mock.post("/v2/collectstd").mock(return_value=response)
            with pytest.raises(SmobilpayApiError) as exc:
                api.collect(REQUEST)
        return exc.value

    @pytest.mark.parametrize("status", [408, 504])
    def test_gateway_error_says_the_payment_may_have_been_executed(self, api, status):
        html = "<html>Gateway Time-out</html>"
        err = self._error(api, httpx.Response(status, text=html))
        assert err.http_status == status
        assert err.error is None
        assert err.body == html
        assert f"HTTP {status}" in str(err)
        assert HINT in str(err)
        assert "/v2/verifytx" in str(err)
        assert "trid" in str(err)

    def test_server_error_keeps_the_envelope(self, api, load_fixture):
        err = self._error(api, httpx.Response(500, json=load_fixture("api_error")))
        assert err.http_status == 500
        assert err.error is not None
        assert err.error.resp_code == 40408
        assert "respCode=40408" in str(err)
        assert HINT in str(err)

    def test_non_ascii_content_type_keeps_the_hint(self, api):
        headers = [(b"Content-Type", b"text/html; x=\xe9")]
        err = self._error(api, httpx.Response(502, headers=headers, content=b"Bad Gateway"))
        assert err.http_status == 502
        assert err.body == "Bad Gateway"
        assert HINT in str(err)

    @pytest.mark.parametrize("status", [400, 401, 404, 409, 422, 429])
    def test_other_4xx_is_a_definite_rejection(self, api, load_fixture, status):
        err = self._error(api, httpx.Response(status, json=load_fixture("api_error")))
        assert err.http_status == status
        assert HINT not in str(err)

    @pytest.mark.parametrize("status,hint", [(400, False), (504, True)])
    def test_status_decides_when_the_body_is_cut_off(self, api, status, hint):
        class CutOffBody(httpx.SyncByteStream):
            def __iter__(self):
                yield b'{"respCode": 40'
                raise httpx.RemoteProtocolError("peer closed connection")

        err = self._error(api, httpx.Response(status, stream=CutOffBody()))
        assert err.http_status == status
        assert (HINT in str(err)) is hint
