"""Account validation API group — /v2/verify, /v2/validate.

`/v2/verify` answers with a bare JSON boolean; a 404 also means invalid.
`/v2/validate` is the restricted endpoint that returns a CustomerAccount.
"""

from __future__ import annotations

from typing import Literal

from pydantic import ConfigDict, RootModel, StrictBool

from smobilpay.exceptions import SmobilpayApiError, SmobilpayError
from smobilpay.http.transport import HttpTransport
from smobilpay.models import CustomerAccount


class _Verified(RootModel[StrictBool | Literal["true", "false"]]):
    """Body of /v2/verify."""

    model_config = ConfigDict(hide_input_in_errors=True)


class AccountValidationApi:
    """Operations grouped under the `Account Validation` tag in the partner spec."""

    def __init__(self, transport: HttpTransport) -> None:
        self._t = transport

    def verify_service_number(
        self,
        merchant: str,
        service_id: int,
        service_number: str,
    ) -> bool:
        """True when the merchant accepts the service number; False when not, or on 404."""
        try:
            result = self._t.request(
                "GET",
                "/v2/verify",
                query={
                    "merchant": merchant,
                    "serviceid": service_id,
                    "serviceNumber": service_number,
                },
                response_model=_Verified,
            )
        except SmobilpayApiError as exc:
            if exc.http_status == 404:
                return False
            raise
        if not isinstance(result, _Verified):
            raise SmobilpayError(
                f"GET /v2/verify returned unexpected type: {type(result).__name__}"
            )
        return result.root in (True, "true")

    def validate_account(self, destination: str, service_id: int) -> CustomerAccount:
        result = self._t.request(
            "GET",
            "/v2/validate",
            query={"destination": destination, "serviceId": service_id},  # camelCase!
            response_model=CustomerAccount,
        )
        if not isinstance(result, CustomerAccount):
            raise SmobilpayError(
                f"GET /v2/validate returned unexpected type: {type(result).__name__}"
            )
        return result
