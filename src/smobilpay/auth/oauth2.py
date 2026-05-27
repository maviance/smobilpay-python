"""OAuth2 client_credentials token manager for the Smobilpay partner API.

Mints, caches, and refreshes tokens via POST /oauth/token. Mirrors the
Java client's OAuth2TokenManager so smoke-test scenarios behave
identically across languages.
"""
from __future__ import annotations

from datetime import datetime

from pydantic import AwareDatetime, BaseModel, ConfigDict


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


# OAuth2TokenManager is added in Task 8.
