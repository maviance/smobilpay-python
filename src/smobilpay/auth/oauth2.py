"""OAuth2 client_credentials token manager for the Smobilpay partner API.

Mints, caches, and refreshes tokens via POST /oauth/token. Mirrors the
Java client's OAuth2TokenManager so smoke-test scenarios behave
identically across languages.
"""
from __future__ import annotations

import base64
import threading
from datetime import datetime, timedelta, timezone
from typing import Callable

import httpx
from pydantic import AwareDatetime, BaseModel, ConfigDict

from smobilpay.config import SmobilpayConfig
from smobilpay.exceptions import SmobilpayAuthError


class OAuth2Token(BaseModel):
    """Cached OAuth2 access token. Immutable value object."""

    model_config = ConfigDict(frozen=True)

    access_token: str
    token_type: str
    expires_at: AwareDatetime

    def is_expired(self, now: datetime, skew_seconds: float) -> bool:
        """True when `now + skew >= expires_at`.

        Note: `skew_seconds` is expected to be non-negative. A negative value
        effectively narrows the validity window — callers should supply >= 0.
        """
        return (self.expires_at - now).total_seconds() <= skew_seconds

    def __repr__(self) -> str:
        masked = self.access_token[:8] + "..." if len(self.access_token) > 8 else "***"
        return (
            f"OAuth2Token(access_token={masked!r}, "
            f"token_type={self.token_type!r}, expires_at={self.expires_at!r})"
        )


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class OAuth2TokenManager:
    """Mints, caches, and refreshes OAuth2 access tokens.

    - `access_token()` returns a cached token, minting if absent or within
      `config.token_refresh_skew_seconds` of expiry.
    - `refresh()` unconditionally mints a fresh token (used by the smoke-test
      "token refresh" scenario).
    - `invalidate()` drops the cached token (used by HttpTransport when a /v2/*
      call returns 401 — the next access_token() call mints fresh).

    Thread-safe via an internal Lock. The token cache is shared across the
    process; concurrent callers observe a single in-flight mint.
    """

    _TOKEN_PATH = "/oauth/token"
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

    @property
    def cached_token(self) -> OAuth2Token | None:
        with self._lock:
            return self._cached

    def access_token(self) -> str:
        # Sample `now` exactly once per public call so injected clocks remain
        # deterministic across the fast-path check, the locked re-check, and
        # the mint's issued-at calculation.
        now = self._now()
        snapshot = self._cached
        if snapshot is not None and not snapshot.is_expired(
            now, self._config.token_refresh_skew_seconds
        ):
            return snapshot.access_token
        return self._mint_and_cache(now)

    def refresh(self) -> str:
        now = self._now()
        with self._lock:
            minted = self._mint(now)
            self._cached = minted
            return minted.access_token

    def invalidate(self) -> None:
        with self._lock:
            self._cached = None

    # --- internals --------------------------------------------------------

    def _mint_and_cache(self, now: datetime) -> str:
        with self._lock:
            snapshot = self._cached
            if snapshot is not None and not snapshot.is_expired(
                now, self._config.token_refresh_skew_seconds
            ):
                return snapshot.access_token
            minted = self._mint(now)
            self._cached = minted
            return minted.access_token

    def _mint(self, issued_at: datetime) -> OAuth2Token:
        url = f"{self._config.base_url}{self._TOKEN_PATH}"
        creds = f"{self._config.public_key}:{self._config.secret_key}".encode()
        basic = base64.b64encode(creds).decode("ascii")
        headers = {
            "Authorization": f"Basic {basic}",
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json",
        }
        try:
            resp = self._client.post(
                url,
                headers=headers,
                content=self._GRANT_BODY,
                timeout=self._config.request_timeout_seconds,
            )
        except httpx.HTTPError as exc:
            raise SmobilpayAuthError(0, None, f"failed to call /oauth/token: {exc}") from exc

        if not 200 <= resp.status_code < 300:
            oauth_error = self._try_read_oauth_error(resp)
            detail = ""
            if resp.text:
                truncated = resp.text if len(resp.text) <= 200 else resp.text[:200] + "..."
                detail = f": {truncated}"
            raise SmobilpayAuthError(
                resp.status_code,
                oauth_error,
                f"OAuth token mint failed (HTTP {resp.status_code})"
                + (f", error={oauth_error}" if oauth_error else "")
                + detail,
            )

        try:
            payload = resp.json()
        except ValueError as exc:
            raise SmobilpayAuthError(
                resp.status_code, None, f"OAuth token response was not JSON: {exc}"
            ) from exc

        access_token = payload.get("access_token")
        expires_in = payload.get("expires_in")
        if not isinstance(access_token, str) or not access_token:
            raise SmobilpayAuthError(
                resp.status_code, None, "OAuth token response missing 'access_token'"
            )
        if not isinstance(expires_in, int) or expires_in <= 0:
            raise SmobilpayAuthError(
                resp.status_code, None, "OAuth token response missing or invalid 'expires_in'"
            )

        token_type = payload.get("token_type", "Bearer")
        expires_at = issued_at + timedelta(seconds=expires_in)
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
