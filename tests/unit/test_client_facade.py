import httpx
import pytest
import respx

from smobilpay import SmobilpayClient, SmobilpayConfig
from smobilpay.api.account_validation import AccountValidationApi
from smobilpay.api.confirm import ConfirmApi
from smobilpay.api.initiate import InitiateApi
from smobilpay.api.masterdata import MasterdataApi
from smobilpay.api.verify import VerifyApi
from smobilpay.auth.oauth2 import OAuth2TokenManager


@pytest.fixture
def cfg():
    return SmobilpayConfig(
        base_url="https://api.example.invalid",
        public_key="pub",
        secret_key="sec",
    )


@pytest.mark.unit
class TestFacadeWiring:
    def test_exposes_all_api_groups(self, cfg):
        with SmobilpayClient(cfg) as client:
            assert isinstance(client.verify, VerifyApi)
            assert isinstance(client.masterdata, MasterdataApi)
            assert isinstance(client.account_validation, AccountValidationApi)
            assert isinstance(client.initiate, InitiateApi)
            assert isinstance(client.confirm, ConfirmApi)
            assert isinstance(client.tokens, OAuth2TokenManager)

    def test_config_accessor(self, cfg):
        with SmobilpayClient(cfg) as client:
            assert client.config is cfg

    def test_context_manager_closes_httpx_client(self, cfg):
        client = SmobilpayClient(cfg)
        assert not client._http.is_closed
        client.close()
        assert client._http.is_closed

    def test_works_with_injected_httpx_client(self, cfg):
        injected = httpx.Client()
        with SmobilpayClient(cfg, http_client=injected) as client:
            assert client._http is injected


@pytest.mark.unit
class TestFacadeEndToEnd:
    def test_ping_through_facade(self, cfg, load_fixture):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(
                return_value=httpx.Response(
                    200,
                    json={"access_token": "B", "token_type": "Bearer", "expires_in": 3600},
                )
            )
            mock.get("/v2/ping").mock(
                return_value=httpx.Response(200, json=load_fixture("ping_response"))
            )
            with SmobilpayClient(cfg) as client:
                pong = client.verify.ping()
                assert pong.version == "3.2.0"
