"""Confirm API group — /v2/collectstd (executes a payment against a quote)."""
from __future__ import annotations

from smobilpay.http.transport import HttpTransport
from smobilpay.models import CollectionRequest, CollectionResponse


class ConfirmApi:
    """Operations grouped under the `Confirm` tag in the partner spec."""

    def __init__(self, transport: HttpTransport) -> None:
        self._t = transport

    def collect(self, request: CollectionRequest) -> CollectionResponse:
        result = self._t.request(
            "POST", "/v2/collectstd", body=request, response_model=CollectionResponse
        )
        assert isinstance(result, CollectionResponse)
        return result
