"""Immutable configuration for the Smobilpay client."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, TypeAdapter, field_validator

# Module-level adapter so we validate strict http/https URLs without paying the
# construction cost on every call.
_HTTP_URL_ADAPTER: TypeAdapter[HttpUrl] = TypeAdapter(HttpUrl)


class SmobilpayConfig(BaseModel):
    """Holds the partner base URL, OAuth2 credentials, and timing knobs.

    `base_url`, `public_key`, and `secret_key` are issued during partner
    onboarding by Maviance support. `api_version` defaults to "3.0.0" -- the
    value mandated by the partner v3.2.0 spec for new integrations.

    `base_url` is stored as `str` (not `HttpUrl`) so the trailing-slash
    normalisation actually sticks. Pydantic v2's `HttpUrl` always appends a
    trailing slash to bare-host URLs at construction, so a validator that
    returns a re-built `HttpUrl` cannot remove it. We still validate strictly
    as http/https via a module-level `TypeAdapter[HttpUrl]`, then store the
    canonical string form with the trailing slash removed.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    base_url: str = Field(min_length=1)
    public_key: str = Field(min_length=1)
    secret_key: str = Field(min_length=1)
    api_version: str = Field(default="3.0.0", min_length=1)
    request_timeout_seconds: float = Field(default=30.0, gt=0.0)
    token_refresh_skew_seconds: float = Field(default=30.0, ge=0.0)

    @field_validator("base_url", mode="before")
    @classmethod
    def _validate_and_strip(cls, value: object) -> str:
        # Run the input through HttpUrl so non-http(s) schemes, missing host,
        # etc. fail loudly. Then drop the trailing slash so downstream path
        # joins like f"{base_url}/oauth/token" never produce "//".
        validated = _HTTP_URL_ADAPTER.validate_python(value)
        return str(validated).rstrip("/")

    @field_validator("public_key", "secret_key", mode="before")
    @classmethod
    def _reject_blank_credentials(cls, value: object) -> object:
        # `min_length=1` rejects empty strings but accepts whitespace-only
        # values like "   " or "\t\n", which are effectively unusable
        # credentials. Reject them explicitly.
        if isinstance(value, str) and not value.strip():
            raise ValueError("must not be blank or all-whitespace")
        return value

    def __repr__(self) -> str:
        masked = self.secret_key[:2] + "***" if len(self.secret_key) > 2 else "***"
        return (
            f"SmobilpayConfig(base_url={self.base_url!r}, "
            f"public_key={self.public_key!r}, secret_key={masked!r}, "
            f"api_version={self.api_version!r}, "
            f"request_timeout_seconds={self.request_timeout_seconds}, "
            f"token_refresh_skew_seconds={self.token_refresh_skew_seconds})"
        )
