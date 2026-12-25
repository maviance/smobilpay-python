"""OAuth2 client_credentials token manager for the Smobilpay partner API.

Mints, caches, and refreshes tokens via POST /oauth/token.
"""

from __future__ import annotations

import base64
import re
import threading
from collections.abc import Callable
from concurrent.futures import CancelledError, Future
from concurrent.futures import TimeoutError as FutureTimeoutError
from datetime import datetime, timedelta, timezone

import httpx
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from smobilpay.config import SmobilpayConfig
from smobilpay.exceptions import SmobilpayAuthError
from smobilpay.http.exchange import send


class OAuth2Token(BaseModel):
    """Cached OAuth2 access token. Immutable value object.

    `access_token` is left out of `repr()`, `str()`, and `model_dump()`.
    """

    model_config = ConfigDict(frozen=True, hide_input_in_errors=True)

    access_token: str = Field(repr=False, exclude=True)
    token_type: str
    expires_at: AwareDatetime

    def is_expired(self, now: datetime, skew_seconds: float) -> bool:
        """True when `now + skew >= expires_at`.

        Note: `skew_seconds` is expected to be non-negative. A negative value
        effectively narrows the validity window — callers should supply >= 0.
        """
        return (self.expires_at - now).total_seconds() <= skew_seconds


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class OAuth2TokenManager:
    """Mints, caches, and refreshes OAuth2 access tokens.

    - `access_token()` returns a cached token, minting if absent or within
      `config.token_refresh_skew_seconds` of expiry.
    - `refresh()` unconditionally mints a fresh token (used by the smoke-test
      "token refresh" scenario).
    - `invalidate(rejected)` drops the cached token if it is still the rejected
      one (used by HttpTransport when a /v2/* call returns 401). A newer token
      that another caller already minted stays. Without an argument it always
      drops the cached token.

    Thread-safe via an internal Lock. The token cache is shared across the
    process; callers that overlap a mint wait for it and share its outcome,
    success or failure.
    """

    _MINT_PATH = "/oauth/token"
    _GRANT_BODY = "grant_type=client_credentials"

    def __init__(
        self,
        config: SmobilpayConfig,
        http_client: httpx.Client,
        *,
        now: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._config = config
        self._client = http_client
        self._now = now
        self._lock = threading.Lock()
        self._cached: OAuth2Token | None = None
        self._minting: Future[OAuth2Token] | None = None

    @property
    def cached_token(self) -> OAuth2Token | None:
        with self._lock:
            return self._cached

    def access_token(self) -> str:
        return self._obtain(use_cache=True)

    def refresh(self) -> str:
        return self._obtain(use_cache=False)

    def invalidate(self, rejected: str | None = None) -> None:
        with self._lock:
            if rejected is None or (
                self._cached is not None and self._cached.access_token == rejected
            ):
                self._cached = None

    # --- internals --------------------------------------------------------

    def _obtain(self, *, use_cache: bool) -> str:
        # Sample `now` once so injected clocks remain deterministic across the
        # expiry check and the mint's issued-at calculation.
        now = self._now()
        with self._lock:
            if (
                use_cache
                and self._cached is not None
                and not self._cached.is_expired(now, self._config.token_refresh_skew_seconds)
            ):
                return self._cached.access_token
            running = self._minting
            if running is None:
                mine = self._minting = Future()
        if running is not None:
            try:
                return running.result(self._config.request_timeout_seconds).access_token
            except CancelledError:
                return self._obtain(use_cache=use_cache)
            except FutureTimeoutError as exc:
                raise SmobilpayAuthError(
                    0, None, "timed out waiting for another caller's token request"
                ) from exc

        try:
            minted = self._mint(now)
            with self._lock:
                self._cached = minted
            mine.set_result(minted)
            return minted.access_token
        except SmobilpayAuthError as exc:
            mine.set_exception(exc)
            raise
        finally:
            with self._lock:
                self._minting = None
            # No effect once there is an outcome. Without one this caller was interrupted
            # (e.g. KeyboardInterrupt), and one of the waiting callers mints instead.
            mine.cancel()

    def _mint(self, issued_at: datetime) -> OAuth2Token:
        url = f"{self._config.base_url}{self._MINT_PATH}"
        creds = f"{self._config.public_key}:{self._config.secret_key}".encode()
        basic = base64.b64encode(creds).decode("ascii")
        headers = {
            "Authorization": f"Basic {basic}",
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json",
        }
        try:
            resp = send(
                self._client,
                "POST",
                url,
                headers=headers,
                content=self._GRANT_BODY,
                timeout=self._config.request_timeout_seconds,
            )
        except httpx.HTTPError as exc:
            raise SmobilpayAuthError(0, None, f"failed to call /oauth/token: {exc}") from exc

        if not 200 <= resp.status_code < 300:
            oauth_error = self._try_read_oauth_error(resp)
            raise SmobilpayAuthError(
                resp.status_code,
                oauth_error,
                f"OAuth token mint failed (HTTP {resp.status_code})"
                + (f", error={oauth_error}" if oauth_error else ""),
            )

        try:
            payload = resp.json()
        except ValueError as exc:
            raise SmobilpayAuthError(
                resp.status_code, None, f"OAuth token response was not JSON: {exc}"
            ) from exc

        if not isinstance(payload, dict):
            raise SmobilpayAuthError(
                resp.status_code, None, "OAuth token response was not a JSON object"
            )

        access_token = payload.get("access_token")
        # Visible ASCII only: anything else is not a valid header value, and the
        # HTTP library would quote the bearer in its error message.
        if not isinstance(access_token, str) or not re.fullmatch(r"[!-~]+", access_token):
            raise SmobilpayAuthError(
                resp.status_code, None, "OAuth token response missing or invalid 'access_token'"
            )
        token_type = payload.get("token_type", "Bearer")
        if not isinstance(token_type, str):
            raise SmobilpayAuthError(
                resp.status_code, None, "OAuth token response has an invalid 'token_type'"
            )
        try:
            expires_in = payload["expires_in"]
            if isinstance(expires_in, bool):
                raise ValueError("a boolean is not a lifetime")
            expires_at = issued_at + timedelta(seconds=float(expires_in))
            if expires_at <= issued_at:
                raise ValueError("the lifetime must be positive")
        except (KeyError, TypeError, ValueError, OverflowError):
            raise SmobilpayAuthError(
                resp.status_code, None, "OAuth token response missing or invalid 'expires_in'"
            ) from None

        return OAuth2Token(access_token=access_token, token_type=token_type, expires_at=expires_at)

    @staticmethod
    def _try_read_oauth_error(resp: httpx.Response) -> str | None:
        try:
            payload = resp.json()
        except ValueError:
            return None
        if isinstance(payload, dict):
            err = payload.get("error")
            if isinstance(err, str):
                return err
        return None
