"""Initiate API group — bills, subscriptions, quote."""
from __future__ import annotations

from typing import TypeVar

from pydantic import BaseModel

from smobilpay.exceptions import SmobilpayError
from smobilpay.http.transport import HttpTransport
from smobilpay.models import Bill, QuoteRequest, QuoteResponse, Subscription

_M = TypeVar("_M", bound=BaseModel)


def _as_list(result: _M | list[_M] | None) -> list[_M]:
    return result if isinstance(result, list) else []


class InitiateApi:
    """Operations grouped under the `Initiate` tag in the partner spec."""

    def __init__(self, transport: HttpTransport) -> None:
        self._t = transport

    def bills(self, merchant: str, service_id: int, service_number: str) -> list[Bill]:
        return _as_list(
            self._t.request(
                "GET",
                "/v2/bill",
                query={
                    "merchant": merchant,
                    "serviceid": service_id,
                    "serviceNumber": service_number,
                },
                response_model=Bill,
            )
        )

    def subscriptions(
        self,
        merchant: str,
        service_id: int,
        service_number: str | None = None,
        customer_number: str | None = None,
    ) -> list[Subscription]:
        if service_number is None and customer_number is None:
            raise ValueError(
                "subscriptions() requires either service_number or customer_number"
            )
        return _as_list(
            self._t.request(
                "GET",
                "/v2/subscription",
                query={
                    "merchant": merchant,
                    "serviceid": service_id,
                    "serviceNumber": service_number,
                    "customerNumber": customer_number,
                },
                response_model=Subscription,
            )
        )

    def quote(self, request: QuoteRequest) -> QuoteResponse:
        result = self._t.request(
            "POST", "/v2/quotestd", body=request, response_model=QuoteResponse
        )
        if not isinstance(result, QuoteResponse):
            raise SmobilpayError(
                f"POST /v2/quotestd returned unexpected type: {type(result).__name__}"
            )
        return result
