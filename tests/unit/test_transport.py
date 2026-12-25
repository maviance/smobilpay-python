import httpx
import pytest
import respx
from pydantic import BaseModel, ConfigDict, Field

from smobilpay.auth.oauth2 import OAuth2TokenManager
from smobilpay.config import SmobilpayConfig
from smobilpay.exceptions import SmobilpayApiError, SmobilpayAuthError, SmobilpayError
from smobilpay.http.transport import HttpTransport


class _Ping(BaseModel):
    model_config = ConfigDict(frozen=True, populate_by_name=True, extra="ignore")

    time: str
    version: str
    nonce: str
    key: str


@pytest.fixture
def cfg():
    return SmobilpayConfig(
        base_url="https://api.example.invalid",
        public_key="pub",
        secret_key="sec",
    )


@pytest.fixture
def transport(cfg):
    client = httpx.Client()
    mgr = OAuth2TokenManager(cfg, client)
    return HttpTransport(cfg, client, mgr)


def _ok_token() -> httpx.Response:
    return httpx.Response(
        200, json={"access_token": "BEARER", "token_type": "Bearer", "expires_in": 3600}
    )


@pytest.mark.unit
class TestHeaders:
    def test_attaches_bearer_and_x_api_version(self, transport, load_fixture):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            ping_route = mock.get("/v2/ping").mock(
                return_value=httpx.Response(200, json=load_fixture("ping_response"))
            )
            pong = transport.request("GET", "/v2/ping", response_model=_Ping)
            assert pong is not None and pong.version == "3.2.0"
            req = ping_route.calls.last.request
            assert req.headers["Authorization"] == "Bearer BEARER"
            assert req.headers["x-api-version"] == "3.0.0"
            assert req.headers["Accept"] == "application/json"

    def test_content_type_only_set_when_body_present(self, transport, load_fixture):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            route = mock.get("/v2/ping").mock(
                return_value=httpx.Response(200, json=load_fixture("ping_response"))
            )
            transport.request("GET", "/v2/ping", response_model=_Ping)
            assert "Content-Type" not in route.calls.last.request.headers

    def test_post_with_body_sets_json_content_type(self, transport):
        class _Body(BaseModel):
            amount: int
            pay_item_id: str = Field(alias="payItemId")

        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            route = mock.post("/v2/quotestd").mock(
                return_value=httpx.Response(200, json={"quoteId": "Q1"})
            )
            transport.request("POST", "/v2/quotestd", body=_Body(amount=500, payItemId="P1"))
            assert route.calls.last.request.headers["Content-Type"] == "application/json"
            assert b'"payItemId":"P1"' in route.calls.last.request.read().replace(b" ", b"")

    def test_post_with_dict_body_sets_json_content_type(self, transport):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            route = mock.post("/v2/quotestd").mock(
                return_value=httpx.Response(200, json={"quoteId": "Q1"})
            )
            transport.request("POST", "/v2/quotestd", body={"amount": 500, "payItemId": "P1"})
            req = route.calls.last.request
            assert req.headers["Content-Type"] == "application/json"
            body = req.read().replace(b" ", b"")
            assert b'"amount":500' in body
            assert b'"payItemId":"P1"' in body


@pytest.mark.unit
class TestQueryParams:
    def test_query_params_attached(self, transport):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            route = mock.get("/v2/product").mock(return_value=httpx.Response(200, json=[]))
            transport.request("GET", "/v2/product", query={"serviceid": 90006})
            assert route.calls.last.request.url.params["serviceid"] == "90006"

    def test_none_query_values_are_dropped(self, transport):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            route = mock.get("/v2/subscription").mock(return_value=httpx.Response(200, json=[]))
            transport.request(
                "GET",
                "/v2/subscription",
                query={
                    "merchant": "X",
                    "serviceid": 1,
                    "serviceNumber": None,
                    "customerNumber": "C",
                },
            )
            params = route.calls.last.request.url.params
            assert "serviceNumber" not in params
            assert params["customerNumber"] == "C"


@pytest.mark.unit
class TestRetryOn401:
    def test_401_invalidates_token_and_retries_once(self, transport, load_fixture):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(
                side_effect=[
                    _ok_token(),
                    httpx.Response(
                        200,
                        json={
                            "access_token": "BEARER2",
                            "token_type": "Bearer",
                            "expires_in": 3600,
                        },
                    ),
                ]
            )
            ping = mock.get("/v2/ping").mock(
                side_effect=[
                    httpx.Response(401, json={"respCode": 40101, "devMsg": "expired"}),
                    httpx.Response(200, json=load_fixture("ping_response")),
                ]
            )
            pong = transport.request("GET", "/v2/ping", response_model=_Ping)
            assert pong is not None
            assert ping.call_count == 2
            assert ping.calls[1].request.headers["Authorization"] == "Bearer BEARER2"

    def test_persistent_401_raises_auth_error(self, transport):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            mock.get("/v2/ping").mock(
                return_value=httpx.Response(401, json={"error": "invalid_token"})
            )
            with pytest.raises(SmobilpayAuthError) as exc:
                transport.request("GET", "/v2/ping", response_model=_Ping)
            assert exc.value.http_status == 401
            assert exc.value.oauth_error == "invalid_token"


@pytest.mark.unit
class TestErrorEnvelope:
    def test_4xx_parses_error_envelope(self, transport):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            mock.get("/v2/voucher").mock(
                return_value=httpx.Response(
                    400,
                    json={"respCode": 41004, "devMsg": "Service is not a VOUCHER", "usrMsg": "n/a"},
                )
            )
            with pytest.raises(SmobilpayApiError) as exc:
                transport.request("GET", "/v2/voucher", query={"serviceid": 99})
            assert exc.value.http_status == 400
            assert exc.value.error is not None
            assert exc.value.error.resp_code == 41004

    def test_4xx_with_unparseable_body_carries_raw(self, transport):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            mock.get("/v2/ping").mock(return_value=httpx.Response(500, content=b"<html>500</html>"))
            with pytest.raises(SmobilpayApiError) as exc:
                transport.request("GET", "/v2/ping", response_model=_Ping)
            assert exc.value.error is None
            assert exc.value.body == "<html>500</html>"


@pytest.mark.unit
class TestResponseParsing:
    def test_2xx_with_model_returns_parsed(self, transport, load_fixture):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            mock.get("/v2/ping").mock(
                return_value=httpx.Response(200, json=load_fixture("ping_response"))
            )
            pong = transport.request("GET", "/v2/ping", response_model=_Ping)
            assert pong is not None
            assert pong.nonce == "abc-123"

    def test_2xx_without_model_returns_none(self, transport):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            mock.get("/v2/ping").mock(return_value=httpx.Response(204))
            assert transport.request("GET", "/v2/ping") is None

    def test_invalid_json_raises_smobilpay_error(self, transport):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            mock.get("/v2/ping").mock(return_value=httpx.Response(200, content=b"not json"))
            with pytest.raises(SmobilpayError):
                transport.request("GET", "/v2/ping", response_model=_Ping)
