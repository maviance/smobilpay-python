# Account Validation API group

`client.account_validation` — pre-payment account checks.

| Method | Operation | HTTP | Path |
| --- | --- | --- | --- |
| `verify_service_number(merchant, service_id, service_number)` | `verify-service-number` | GET | `/v2/verify?merchant=&serviceid=&serviceNumber=` |
| `validate_account(destination, service_id)` | `validate-account` | GET | `/v2/validate?destination=&serviceId=` |

## `verify_service_number(...) -> bool`

Returns the boolean from the response body: True when the merchant accepts
the service number, False when not. HTTP 404 also returns False. Any other
4xx/5xx propagates as `SmobilpayApiError`, and a body that is not a boolean
raises `SmobilpayError`.

**Common error code**: `respCode 40408` when the service does not support
pre-payment verification — the smoke test treats this as SKIP.

## `validate_account(destination, service_id) -> CustomerAccount`

Restricted endpoint — many partners receive HTTP 401 here until a
compliance review with Maviance enables the endpoint for them. The smoke
test treats 401 as SKIP for this scenario.

`CustomerAccount.status` is one of `UNKNOWN`, `VALIDATED` (syntax only), or
`VERIFIED` (cross-checked with the service provider).
