"""Initiate API group — bills, subscriptions, quote."""

from __future__ import annotations

from smobilpay.exceptions import SmobilpayError
from smobilpay.http.transport import HttpTransport, as_list
from smobilpay.models import Bill, QuoteRequest, QuoteResponse, Subscription


class InitiateApi:
    """Operations grouped under the `Initiate` tag in the partner spec."""

    def __init__(self, transport: HttpTransport) -> None:
        self._t = transport

    def bills(self, merchant: str, service_id: int, service_number: str) -> list[Bill]:
        return as_list(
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
            raise ValueError("subscriptions() requires either service_number or customer_number")
        return as_list(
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
        result = self._t.request("POST", "/v2/quotestd", body=request, response_model=QuoteResponse)
        if not isinstance(result, QuoteResponse):
            raise SmobilpayError(
                f"POST /v2/quotestd returned unexpected type: {type(result).__name__}"
            )
        return result
