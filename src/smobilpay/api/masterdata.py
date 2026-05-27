"""Masterdata API group — discovery endpoints for catalog data."""
from __future__ import annotations

from typing import TypeVar

from pydantic import BaseModel

from smobilpay.http.transport import HttpTransport
from smobilpay.models import (
    Cashin,
    Cashout,
    Merchant,
    Product,
    Service,
    Topup,
    Voucher,
)

_M = TypeVar("_M", bound=BaseModel)


def _as_list(result: _M | list[_M] | None) -> list[_M]:
    return result if isinstance(result, list) else []


class MasterdataApi:
    """Operations grouped under the `Masterdata` tag in the partner spec."""

    def __init__(self, transport: HttpTransport) -> None:
        self._t = transport

    def merchants(self) -> list[Merchant]:
        return _as_list(self._t.request("GET", "/v2/merchant", response_model=Merchant))

    def services(self) -> list[Service]:
        return _as_list(self._t.request("GET", "/v2/service", response_model=Service))

    def products(self, service_id: int | None = None) -> list[Product]:
        query = {"serviceid": service_id} if service_id is not None else None
        return _as_list(
            self._t.request("GET", "/v2/product", query=query, response_model=Product)
        )

    def vouchers(self, service_id: int) -> list[Voucher]:
        return _as_list(
            self._t.request(
                "GET", "/v2/voucher", query={"serviceid": service_id}, response_model=Voucher
            )
        )

    def topups(self, service_id: int) -> list[Topup]:
        return _as_list(
            self._t.request(
                "GET", "/v2/topup", query={"serviceid": service_id}, response_model=Topup
            )
        )

    def cashins(self, service_id: int) -> list[Cashin]:
        return _as_list(
            self._t.request(
                "GET", "/v2/cashin", query={"serviceid": service_id}, response_model=Cashin
            )
        )

    def cashouts(self, service_id: int) -> list[Cashout]:
        return _as_list(
            self._t.request(
                "GET", "/v2/cashout", query={"serviceid": service_id}, response_model=Cashout
            )
        )
