# Smobilpay S3P Python Client

Python client library for the **Smobilpay partner API** (v3.2.0).

This is the curated, partner-facing client. It covers every endpoint a
partner integrator needs to move money in and out, sell value-added
services, and drive a payment UI from the static catalog.

## What this client does

- **Payment collections.** Take payment from a customer's mobile wallet via
  a quote-then-confirm flow. Works for cash-out (generic mobile-money
  collection), bill payment, top-up, voucher purchase, product purchase,
  and subscription top-up.
- **Disbursements.** Send funds out to a recipient's mobile wallet using
  the same quote-then-confirm flow against a `Cashin` item.
- **Account and service discovery.** Retrieve the static catalog of
  merchants, services, products, and payment items needed to drive a
  payment UI.
- **Status verification.** Look up the live status of a previously issued
  transaction by `ptn` or by your own custom `trid`, and search historical
  activity by date range.
- **Pre-payment account validation.** Check that a customer's service
  number is well-formed and accepted by the merchant before quoting.

## Requirements

- **Python 3.10 or newer** at runtime and at build time.
- Network access to the base URL issued by Maviance support.
- An OAuth 2.0 credential pair (`publicKey` / `secretKey`) issued during
  partner onboarding.

The library depends on `httpx` (sync HTTP) and `pydantic` v2 (model
validation). No HMAC dependency — see
[docs/migration-from-hmac.md](docs/migration-from-hmac.md) if you are
moving from the previous version.

## Installation

For local development from a clone:

```bash
pip install -e ".[dev]"
```

A PyPI package (`smobilpay-s3p-client`) is planned but not yet published.

## Quick start

The library exposes a single `SmobilpayClient` facade. Construct it once
per application with your partner credentials; it lazily mints and
caches the OAuth 2.0 bearer for the lifetime of the process.

```python
import os

from smobilpay import SmobilpayClient, SmobilpayConfig
from smobilpay.models import QuoteRequest

config = SmobilpayConfig(
    base_url="https://api.example.invalid",  # issued during onboarding
    public_key=os.environ["SMOBILPAY_PUBLIC_KEY"],
    secret_key=os.environ["SMOBILPAY_SECRET_KEY"],
)

with SmobilpayClient(config) as client:
    pong = client.verify.ping()
    print("server time:   ", pong.time)
    print("server version:", pong.version)

    # Discover a bill, then quote it (no money moves at this step).
    bills = client.initiate.bills(
        merchant="ENEO", service_id=10039, service_number="203157530"
    )
    if not bills:
        raise SystemExit("this customer has no open bill")
    quote = client.initiate.quote(
        QuoteRequest(amount=500, pay_item_id=bills[0].pay_item_id)
    )
    print("quoteId:", quote.quote_id)
```

The base URL must use `https`. Plain `http` is accepted only for
`localhost`, `127.0.0.1`, and `::1`. `request_timeout_seconds` (default 30)
limits each HTTP exchange as a whole, including the response body.

An `httpx.Client` of your own, passed as `SmobilpayClient(config, http_client=...)`,
must use a transport based on `httpcore` (such as `httpx.HTTPTransport`) and must
not replace the `trace` request extension, because the client uses it to stop a
request whose timeout was already reported.

### Collecting a payment

`client.confirm.collect(...)` actually moves money. Wire it up only after
end-to-end review with your Maviance integration manager. Inside the same
`with` block, using the quote from above:

```python
import uuid

from smobilpay.models import CollectionRequest

trid = str(uuid.uuid4())  # unique per payment
store_trid(trid)  # your own code: save it before sending the request

payment = client.confirm.collect(
    CollectionRequest(
        quote_id=quote.quote_id,
        customer_phonenumber="237699999999",
        customer_emailaddress="customer@example.com",
        service_number="203157530",
        trid=trid,
    )
)
print(payment.ptn, payment.status.value)
```

If the response is lost, the request times out, or the API answers with 408
or 5xx, the payment may still have been executed: look it up with
`client.verify.verify_transaction(trid=trid)` instead of paying again.

`PENDING`, `DEBITED`, `INPROCESS`, `UNDERINVESTIGATION`, and `UNKNOWN` are
not final: keep polling `verify_transaction`. `UNKNOWN` stands for a status
this version of the library does not know.

## Authentication

The Smobilpay partner API uses **OAuth 2.0 `client_credentials`** exclusively.
Legacy HMAC request signing is **not** supported.

The client handles token issuance for you:

- On first authenticated request, the client POSTs the partner credentials
  to `/oauth/token` and caches the returned bearer.
- Subsequent requests reuse the cached bearer until it is within
  `token_refresh_skew_seconds` of expiry (default 30s).
- A 401 from `/v2/*` invalidates the rejected bearer and retries the request
  once with a new one. A second 401 raises `SmobilpayApiError`.
- Threads that need a token at the same time share one `/oauth/token`
  request and its outcome.

The secret key and the bearer are left out of `str()`, `repr()`, and
`model_dump()` of the config and the token. Reading the attributes
`config.secret_key` and `token.access_token` works as usual.

The OAuth manager is exposed for diagnostics:

```python
client.tokens.access_token()  # current valid bearer (mints if needed)
client.tokens.refresh()       # force a fresh mint
client.tokens.cached_token    # diagnostic view (OAuth2Token | None)
```

## API groups

| Attribute | Operations | Spec tag |
| --- | --- | --- |
| `client.verify` | `ping()`, `account()`, `history_by_date_range(date_from, date_to)`, `history_by_ptn(ptn)`, `history_by_trid(trid)`, `verify_transaction(ptn=None, trid=None)` | Verify |
| `client.masterdata` | `merchants()`, `services()`, `products(service_id=None)`, `vouchers(service_id)`, `topups(service_id)`, `cashins(service_id)`, `cashouts(service_id)` | Masterdata |
| `client.account_validation` | `verify_service_number(merchant, service_id, service_number)`, `validate_account(destination, service_id)` | Account Validation |
| `client.initiate` | `bills(merchant, service_id, service_number)`, `subscriptions(merchant, service_id, service_number=None, customer_number=None)`, `quote(request)` | Initiate |
| `client.confirm` | `collect(request)` | Confirm |

Detailed per-operation docs live in [docs/api/](docs/api/) and cross-reference
the OpenAPI spec.

## Error handling

Three exception classes, all subclasses of `SmobilpayError`:

- `SmobilpayAuthError(http_status, oauth_error, message)`: `/oauth/token`
  failures.
- `SmobilpayApiError(http_status, error, body)`: every non-2xx answer
  from `/v2/*`, including a second 401 and redirects, which are never
  followed. For `collect`, the message of a 408 or 5xx says that the payment
  may have been executed. `error` is the parsed `{respCode, devMsg, usrMsg, link}`
  envelope when the server returned one; `None` when the body was not a
  recognised envelope.
- `SmobilpayError` — everything unexpected (network, JSON parse, schema
  validation, transport bug). For `collect`, the message says that the payment
  may have been executed.

Catch the specific class you care about and let the rest propagate:

```python
from smobilpay import SmobilpayApiError, SmobilpayAuthError, SmobilpayClient

try:
    client.confirm.collect(request)
except SmobilpayApiError as exc:
    if exc.error is not None and exc.error.resp_code == 40404:
        ...  # quote expired or unknown
    raise
except SmobilpayAuthError:
    ...  # rotate credentials
```

## Tests

```bash
make test         # full suite (unit + integration)
make lint         # ruff
make type-check   # mypy --strict
make security     # bandit
```
