import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import httpx
import pytest
import respx

from smobilpay.auth.oauth2 import OAuth2TokenManager
from smobilpay.config import SmobilpayConfig
from smobilpay.exceptions import SmobilpayAuthError


@pytest.fixture
def cfg():
    return SmobilpayConfig(
        base_url="https://api.example.invalid",
        public_key="pub",
        secret_key="sec",
        token_refresh_skew_seconds=30.0,
    )


@pytest.fixture
def client():
    return httpx.Client()


def _mint_response(access_token: str = "abc.def.ghi", expires_in: int = 3600) -> httpx.Response:
    return httpx.Response(
        200,
        json={"access_token": access_token, "token_type": "Bearer", "expires_in": expires_in},
    )


@pytest.mark.unit
class TestMint:
    def test_mints_token_with_basic_auth_and_form_body(self, cfg, client):
        mgr = OAuth2TokenManager(cfg, client)
        with respx.mock(base_url="https://api.example.invalid") as mock:
            route = mock.post("/oauth/token").mock(return_value=_mint_response())
            token = mgr.access_token()
            assert token == "abc.def.ghi"
            req = route.calls.last.request
            assert req.headers["Authorization"].startswith("Basic ")
            assert req.headers["Content-Type"] == "application/x-www-form-urlencoded"
            assert req.read() == b"grant_type=client_credentials"

    def test_caches_token_for_subsequent_calls(self, cfg, client):
        mgr = OAuth2TokenManager(cfg, client)
        with respx.mock(base_url="https://api.example.invalid") as mock:
            route = mock.post("/oauth/token").mock(return_value=_mint_response())
            mgr.access_token()
            mgr.access_token()
            assert route.call_count == 1

    def test_refresh_forces_new_mint(self, cfg, client):
        mgr = OAuth2TokenManager(cfg, client)
        with respx.mock(base_url="https://api.example.invalid") as mock:
            route = mock.post("/oauth/token").mock(
                side_effect=[_mint_response("first", 3600), _mint_response("second", 3600)]
            )
            assert mgr.access_token() == "first"
            assert mgr.refresh() == "second"
            assert mgr.access_token() == "second"
            assert route.call_count == 2

    def test_re_mints_when_token_within_skew_window(self, cfg, client):
        # Manager uses an injectable now(). Token expires in 10s, skew is 30s ->
        # the cached token is treated as already expired and a fresh mint happens.
        times = iter(
            [
                datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
                datetime(2026, 1, 1, 12, 0, 5, tzinfo=timezone.utc),
            ]
        )
        mgr = OAuth2TokenManager(cfg, client, now=lambda: next(times))
        with respx.mock(base_url="https://api.example.invalid") as mock:
            route = mock.post("/oauth/token").mock(
                side_effect=[_mint_response("first", 10), _mint_response("second", 3600)]
            )
            assert mgr.access_token() == "first"
            assert mgr.access_token() == "second"
            assert route.call_count == 2


@pytest.mark.unit
class TestErrorHandling:
    def test_401_invalid_client_raises_auth_error(self, cfg, client):
        mgr = OAuth2TokenManager(cfg, client)
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(
                return_value=httpx.Response(401, json={"error": "invalid_client"})
            )
            with pytest.raises(SmobilpayAuthError) as exc:
                mgr.access_token()
            assert exc.value.http_status == 401
            assert exc.value.oauth_error == "invalid_client"

    def test_400_unsupported_grant_type_raises_auth_error(self, cfg, client):
        mgr = OAuth2TokenManager(cfg, client)
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(
                return_value=httpx.Response(400, json={"error": "unsupported_grant_type"})
            )
            with pytest.raises(SmobilpayAuthError) as exc:
                mgr.access_token()
            assert exc.value.oauth_error == "unsupported_grant_type"

    def test_network_error_raises_auth_error_with_status_zero(self, cfg, client):
        mgr = OAuth2TokenManager(cfg, client)
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(side_effect=httpx.ConnectError("nope"))
            with pytest.raises(SmobilpayAuthError) as exc:
                mgr.access_token()
            assert exc.value.http_status == 0
            assert exc.value.oauth_error is None

    def test_malformed_json_raises_auth_error(self, cfg, client):
        mgr = OAuth2TokenManager(cfg, client)
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=httpx.Response(200, content=b"not json"))
            with pytest.raises(SmobilpayAuthError):
                mgr.access_token()

    def test_missing_access_token_field_raises(self, cfg, client):
        mgr = OAuth2TokenManager(cfg, client)
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(
                return_value=httpx.Response(200, json={"token_type": "Bearer", "expires_in": 3600})
            )
            with pytest.raises(SmobilpayAuthError):
                mgr.access_token()

    def test_zero_expires_in_raises(self, cfg, client):
        mgr = OAuth2TokenManager(cfg, client)
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(
                return_value=httpx.Response(
                    200, json={"access_token": "tok", "token_type": "Bearer", "expires_in": 0}
                )
            )
            with pytest.raises(SmobilpayAuthError):
                mgr.access_token()

    def test_negative_expires_in_raises(self, cfg, client):
        mgr = OAuth2TokenManager(cfg, client)
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(
                return_value=httpx.Response(
                    200, json={"access_token": "tok", "token_type": "Bearer", "expires_in": -1}
                )
            )
            with pytest.raises(SmobilpayAuthError):
                mgr.access_token()

    def test_missing_expires_in_field_raises(self, cfg, client):
        mgr = OAuth2TokenManager(cfg, client)
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(
                return_value=httpx.Response(
                    200, json={"access_token": "tok", "token_type": "Bearer"}
                )
            )
            with pytest.raises(SmobilpayAuthError):
                mgr.access_token()

    @pytest.mark.parametrize("expires_in", [3600, 3600.5, "3600", "3600.0"])
    def test_numeric_expires_in_accepted(self, cfg, client, expires_in):
        mgr = OAuth2TokenManager(cfg, client)
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_mint_response("tok", expires_in))
            assert mgr.access_token() == "tok"
            assert mgr.cached_token is not None
            lifetime = mgr.cached_token.expires_at - datetime.now(timezone.utc)
            assert 3590 < lifetime.total_seconds() <= 3601

    @pytest.mark.parametrize(
        "body",
        [
            b"",
            b"null",
            b"[]",
            b'"SECRET"',
            *(
                b'{"access_token": "SECRET", "expires_in": ' + value + b"}"
                for value in (
                    b"true",
                    b"null",
                    b'"soon"',
                    b'""',
                    b'"0"',
                    b'"-5"',
                    b"[3600]",
                    b"NaN",
                    b"Infinity",
                    b'"inf"',
                    b"1e300",
                    b"9" * 400,
                )
            ),
            b'{"access_token": "SECRET", "expires_in": 3600, "token_type": null}',
            b'{"access_token": "SECRET", "expires_in": 3600, "token_type": ["SECRET"]}',
            b'{"access_token": "", "expires_in": 3600}',
            b'{"access_token": ["SECRET"], "expires_in": 3600}',
            b'{"access_token": "SECRET\\r\\nX-Injected: 1", "expires_in": 3600}',
            b'{"access_token": "SECRET\xc3\xa9", "expires_in": 3600}',
        ],
    )
    def test_malformed_payload_raises_auth_error_without_echoing_it(self, cfg, client, body):
        mgr = OAuth2TokenManager(cfg, client)
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=httpx.Response(200, content=body))
            with pytest.raises(SmobilpayAuthError) as exc:
                mgr.access_token()
            assert "SECRET" not in str(exc.value)
            assert mgr.cached_token is None

    def test_error_body_stays_out_of_the_message(self, cfg, client):
        mgr = OAuth2TokenManager(cfg, client)
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(
                return_value=httpx.Response(502, content=b"Authorization: Basic SECRET")
            )
            with pytest.raises(SmobilpayAuthError) as exc:
                mgr.access_token()
            assert "HTTP 502" in str(exc.value)
            assert "SECRET" not in str(exc.value)


@pytest.mark.unit
class TestInvalidate:
    def test_invalidate_drops_cached_token(self, cfg, client):
        mgr = OAuth2TokenManager(cfg, client)
        with respx.mock(base_url="https://api.example.invalid") as mock:
            route = mock.post("/oauth/token").mock(
                side_effect=[_mint_response("first"), _mint_response("second")]
            )
            mgr.access_token()
            mgr.invalidate()
            mgr.access_token()
            assert route.call_count == 2

    def test_invalidate_with_rejected_token_only_drops_that_one(self, cfg, client):
        mgr = OAuth2TokenManager(cfg, client)
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(side_effect=[_mint_response("a"), _mint_response("b")])
            assert mgr.access_token() == "a"
            mgr.invalidate("older")
            assert mgr.access_token() == "a"
            mgr.invalidate("a")
            assert mgr.access_token() == "b"


@pytest.mark.unit
class TestConcurrentMints:
    """Calls that overlap a mint wait for it and share its outcome."""

    @staticmethod
    def _run(cfg, respond, *names):
        """Call the named manager methods in parallel; return (outcomes, mint count).

        `respond(n)` answers the n-th mint, after the other callers had time to queue up.
        """
        mints: list[int] = []

        def handler(request: httpx.Request) -> httpx.Response:
            mints.append(1)
            count = len(mints)
            time.sleep(0.3)
            return respond(count)

        mgr = OAuth2TokenManager(cfg, httpx.Client(transport=httpx.MockTransport(handler)))

        def call(name: str) -> object:
            try:
                return getattr(mgr, name)()
            except BaseException as exc:
                return exc

        with ThreadPoolExecutor(len(names)) as pool:
            return list(pool.map(call, names)), len(mints)

    def test_first_mint_and_refresh_share_one_request(self, cfg):
        outcomes, mints = self._run(
            cfg, lambda n: _mint_response(f"T{n}"), "access_token", "refresh", "refresh"
        )
        assert outcomes == ["T1", "T1", "T1"]
        assert mints == 1

    def test_failure_is_shared(self, cfg):
        outcomes, mints = self._run(cfg, lambda n: httpx.Response(503), *["access_token"] * 4)
        assert [type(o) for o in outcomes] == [SmobilpayAuthError] * 4
        assert mints == 1

    def test_one_caller_takes_over_from_an_interrupted_one(self, cfg):
        def respond(n: int) -> httpx.Response:
            if n == 1:
                raise KeyboardInterrupt
            return httpx.Response(503)

        outcomes, mints = self._run(cfg, respond, *["access_token"] * 4)
        names = sorted(type(o).__name__ for o in outcomes)
        assert names == ["KeyboardInterrupt", *["SmobilpayAuthError"] * 3]
        assert mints == 2  # the interrupted request and one that the other three share
