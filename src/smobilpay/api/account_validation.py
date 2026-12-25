"""Account validation API group — /v2/verify, /v2/validate.

`/v2/verify` is a "boolean" probe: 2xx means valid, 404 means invalid.
`/v2/validate` is the restricted endpoint that returns a CustomerAccount.
"""

from __future__ import annotations

from smobilpay.exceptions import SmobilpayApiError, SmobilpayError
from smobilpay.http.transport import HttpTransport
from smobilpay.models import CustomerAccount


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
        """True when the merchant accepts the service number; False on 404."""
        try:
            self._t.request(
                "GET",
                "/v2/verify",
                query={
                    "merchant": merchant,
                    "serviceid": service_id,
                    "serviceNumber": service_number,
                },
            )
            return True
        except SmobilpayApiError as exc:
            if exc.http_status == 404:
                return False
            raise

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
