"""Masterdata API group — discovery endpoints for catalog data."""

from __future__ import annotations

from smobilpay.http.transport import HttpTransport, as_list
from smobilpay.models import (
    Cashin,
    Cashout,
    Merchant,
    Product,
    Service,
    Topup,
    Voucher,
)


class MasterdataApi:
    """Operations grouped under the `Masterdata` tag in the partner spec."""

    def __init__(self, transport: HttpTransport) -> None:
        self._t = transport

    def merchants(self) -> list[Merchant]:
        return as_list(self._t.request("GET", "/v2/merchant", response_model=Merchant))

    def services(self) -> list[Service]:
        return as_list(self._t.request("GET", "/v2/service", response_model=Service))

    def products(self, service_id: int | None = None) -> list[Product]:
        query = {"serviceid": service_id} if service_id is not None else None
        return as_list(self._t.request("GET", "/v2/product", query=query, response_model=Product))

    def vouchers(self, service_id: int) -> list[Voucher]:
        return as_list(
            self._t.request(
                "GET", "/v2/voucher", query={"serviceid": service_id}, response_model=Voucher
            )
        )

    def topups(self, service_id: int) -> list[Topup]:
        return as_list(
            self._t.request(
                "GET", "/v2/topup", query={"serviceid": service_id}, response_model=Topup
            )
        )

    def cashins(self, service_id: int) -> list[Cashin]:
        return as_list(
            self._t.request(
                "GET", "/v2/cashin", query={"serviceid": service_id}, response_model=Cashin
            )
        )

    def cashouts(self, service_id: int) -> list[Cashout]:
        return as_list(
            self._t.request(
                "GET", "/v2/cashout", query={"serviceid": service_id}, response_model=Cashout
            )
        )
