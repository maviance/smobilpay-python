"""Exception hierarchy for the Smobilpay client.

Mirrors the Java client's exception family one-to-one so cross-language
smoke-test comparisons behave identically.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    # Forward reference: smobilpay.models.common.ApiError is defined in Task 6.
    # The ignore is removed once that module lands with a py.typed marker.
    from smobilpay.models.common import ApiError  # type: ignore[import-untyped]


class SmobilpayError(Exception):
    """Base for everything raised by this client.

    Raised directly for unexpected conditions: network failure, JSON parse
    failure, schema validation failure, transport bugs.
    """


class SmobilpayAuthError(SmobilpayError):
    """OAuth2 mint failure or unrecoverable bearer rejection.

    `http_status` is 0 when the failure was a network/parse error before a
    response could be observed. `oauth_error` is the standard OAuth2 error
    code (e.g. "invalid_client") parsed from the response body when
    present.
    """

    def __init__(self, http_status: int, oauth_error: str | None, message: str) -> None:
        super().__init__(message)
        self.http_status = http_status
        self.oauth_error = oauth_error


class SmobilpayApiError(SmobilpayError):
    """Non-auth 4xx/5xx from `/v2/*` operations.

    `error` carries the parsed `{respCode, devMsg, usrMsg, link}` envelope
    when the server returned one; `None` when the body was unparseable.
    `body` is the raw response body, always retained for diagnostics.
    """

    def __init__(
        self,
        http_status: int,
        error: ApiError | None,
        body: str | None,
    ) -> None:
        parts = [f"S3P API error (HTTP {http_status})"]
        if error is not None:
            # getattr: constructor must not raise even when error is not a real ApiError instance
            resp_code = getattr(error, "resp_code", "?")
            parts.append(f"respCode={resp_code}")
            dev_msg = getattr(error, "dev_msg", None)
            if dev_msg:
                parts.append(f"devMsg={dev_msg}")
        super().__init__(" ".join(parts))
        self.http_status = http_status
        self.error = error
        self.body = body
