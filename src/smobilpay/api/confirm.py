"""Confirm API group — /v2/collectstd (executes a payment against a quote)."""

from __future__ import annotations

from smobilpay.exceptions import SmobilpayApiError, SmobilpayError
from smobilpay.http.transport import HttpTransport
from smobilpay.models import CollectionRequest, CollectionResponse


class ConfirmApi:
    """Operations grouped under the `Confirm` tag in the partner spec."""

    def __init__(self, transport: HttpTransport) -> None:
        self._t = transport

    def collect(self, request: CollectionRequest) -> CollectionResponse:
        try:
            result = self._t.request(
                "POST", "/v2/collectstd", body=request, response_model=CollectionResponse
            )
        except SmobilpayApiError as exc:
            # A gateway can time out after the core system executed the payment.
            if exc.http_status == 408 or exc.http_status >= 500:
                exc.args = (
                    f"{exc}. The payment may have been executed: check /v2/verifytx by trid"
                    " before paying again.",
                )
            raise
        if not isinstance(result, CollectionResponse):
            raise SmobilpayError(
                f"POST /v2/collectstd returned unexpected type: {type(result).__name__}"
            )
        return result
