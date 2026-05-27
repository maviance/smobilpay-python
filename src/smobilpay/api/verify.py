"""Verify API group — /v2/ping, /v2/account, /v2/historystd, /v2/verifytx."""
from __future__ import annotations

from smobilpay.exceptions import SmobilpayError
from smobilpay.http.transport import HttpTransport
from smobilpay.models import Account, PaymentStatus, Ping


class VerifyApi:
    """Operations grouped under the `Verify` tag in the partner spec."""

    def __init__(self, transport: HttpTransport) -> None:
        self._t = transport

    def ping(self) -> Ping:
        result = self._t.request("GET", "/v2/ping", response_model=Ping)
        if not isinstance(result, Ping):
            raise SmobilpayError(
                f"GET /v2/ping returned unexpected type: {type(result).__name__}"
            )
        return result

    def account(self) -> Account:
        result = self._t.request("GET", "/v2/account", response_model=Account)
        if not isinstance(result, Account):
            raise SmobilpayError(
                f"GET /v2/account returned unexpected type: {type(result).__name__}"
            )
        return result

    def history_by_date_range(self, date_from: str, date_to: str) -> list[PaymentStatus]:
        return self._fetch_history({"timestamp_from": date_from, "timestamp_to": date_to})

    def history_by_ptn(self, ptn: str) -> list[PaymentStatus]:
        return self._fetch_history({"ptn": ptn})

    def history_by_trid(self, trid: str) -> list[PaymentStatus]:
        return self._fetch_history({"trid": trid})

    def verify_transaction(self, ptn: str) -> PaymentStatus:
        result = self._t.request(
            "GET", "/v2/verifytx", query={"ptn": ptn}, response_model=PaymentStatus
        )
        if not isinstance(result, PaymentStatus):
            raise SmobilpayError(
                f"GET /v2/verifytx returned unexpected type: {type(result).__name__}"
            )
        return result

    def _fetch_history(self, query: dict[str, str]) -> list[PaymentStatus]:
        result = self._t.request(
            "GET", "/v2/historystd", query=query, response_model=PaymentStatus
        )
        # HttpTransport returns list[T] when the body is a JSON array.
        return result if isinstance(result, list) else []
