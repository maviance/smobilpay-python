"""Verify API group — /v2/ping, /v2/account, /v2/historystd, /v2/verifytx."""
from __future__ import annotations

from smobilpay.http.transport import HttpTransport
from smobilpay.models import Account, PaymentStatus, Ping


class VerifyApi:
    """Operations grouped under the `Verify` tag in the partner spec."""

    def __init__(self, transport: HttpTransport) -> None:
        self._t = transport

    def ping(self) -> Ping:
        result = self._t.request("GET", "/v2/ping", response_model=Ping)
        assert isinstance(result, Ping)
        return result

    def account(self) -> Account:
        result = self._t.request("GET", "/v2/account", response_model=Account)
        assert isinstance(result, Account)
        return result

    def history_by_date_range(self, date_from: str, date_to: str) -> list[PaymentStatus]:
        return self._fetch_history({"dateFrom": date_from, "dateTo": date_to})

    def history_by_ptn(self, ptn: str) -> list[PaymentStatus]:
        return self._fetch_history({"ptn": ptn})

    def history_by_trid(self, trid: str) -> list[PaymentStatus]:
        return self._fetch_history({"trid": trid})

    def verify_transaction(self, ptn: str) -> PaymentStatus:
        result = self._t.request(
            "GET", "/v2/verifytx", query={"ptn": ptn}, response_model=PaymentStatus
        )
        assert isinstance(result, PaymentStatus)
        return result

    def _fetch_history(self, query: dict[str, str]) -> list[PaymentStatus]:
        result = self._t.request(
            "GET", "/v2/historystd", query=query, response_model=PaymentStatus
        )
        # HttpTransport returns list[T] when the body is a JSON array.
        return result if isinstance(result, list) else []
