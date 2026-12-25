"""Immutable configuration for the Smobilpay client."""

from __future__ import annotations

from typing import Any

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    TypeAdapter,
    ValidationError,
    field_validator,
    model_validator,
)
from pydantic.functional_validators import ModelWrapValidatorHandler

# Module-level adapter so we validate strict http/https URLs without paying the
# construction cost on every call.
_HTTP_URL_ADAPTER: TypeAdapter[HttpUrl] = TypeAdapter(HttpUrl)
_LOOPBACK_HOSTS = ("localhost", "127.0.0.1", "[::1]")


class SmobilpayConfig(BaseModel):
    """Holds the partner base URL, OAuth2 credentials, and timing knobs.

    `base_url`, `public_key`, and `secret_key` are issued during partner
    onboarding by Maviance support. `api_version` defaults to "3.0.0" -- the
    value mandated by the partner v3.2.0 spec for new integrations.

    `base_url` must be an absolute https URL without user info, query, or
    fragment. http is accepted only for localhost, 127.0.0.1, and ::1.
    `request_timeout_seconds` limits each HTTP exchange as a whole.
    `secret_key` is left out of `repr()`, `str()`, and `model_dump()`.

    `base_url` is stored as `str` (not `HttpUrl`) so the trailing-slash
    normalisation actually sticks. Pydantic v2's `HttpUrl` always appends a
    trailing slash to bare-host URLs at construction, so a validator that
    returns a re-built `HttpUrl` cannot remove it. We still validate strictly
    as http/https via a module-level `TypeAdapter[HttpUrl]`, then store the
    canonical string form with the trailing slash removed.
    """

    model_config = ConfigDict(frozen=True, extra="forbid", hide_input_in_errors=True)

    base_url: str = Field(min_length=1)
    public_key: str = Field(min_length=1)
    secret_key: str = Field(min_length=1, repr=False, exclude=True)
    api_version: str = Field(default="3.0.0", min_length=1)
    request_timeout_seconds: float = Field(default=30.0, gt=0.0)
    token_refresh_skew_seconds: float = Field(default=30.0, ge=0.0)

    @model_validator(mode="wrap")
    @classmethod
    def _drop_input_from_errors(
        cls, value: Any, handler: ModelWrapValidatorHandler[SmobilpayConfig]
    ) -> SmobilpayConfig:
        # `hide_input_in_errors` covers only str(): errors() and json() still carry the
        # input, and that contains the secret key.
        try:
            return handler(value)
        except ValidationError as exc:
            raise ValidationError.from_exception_data(
                exc.title,
                [
                    {"type": e["type"], "loc": e["loc"], "input": None, "ctx": e.get("ctx", {})}
                    for e in exc.errors()
                ],
                hide_input=True,
            ) from None

    @field_validator("base_url", mode="before")
    @classmethod
    def _validate_and_strip(cls, value: object) -> str:
        # Run the input through HttpUrl so non-http(s) schemes, missing host,
        # etc. fail loudly. Then drop the trailing slash so downstream path
        # joins like f"{base_url}/oauth/token" never produce "//".
        validated = _HTTP_URL_ADAPTER.validate_python(value)
        if validated.scheme != "https" and validated.host not in _LOOPBACK_HOSTS:
            raise ValueError("must use https (http only for localhost, 127.0.0.1, and ::1)")
        if any(
            part is not None
            for part in (
                validated.username,
                validated.password,
                validated.query,
                validated.fragment,
            )
        ):
            raise ValueError("must not contain user info, a query, or a fragment")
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
