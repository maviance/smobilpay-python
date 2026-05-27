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

- **Python 3.9 or newer** at runtime and at build time.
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
    quote = client.initiate.quote(
        QuoteRequest(amount=500, pay_item_id=bills[0].pay_item_id)
    )
    print("quoteId:", quote.quote_id)

    # client.confirm.collect(...) actually moves money. Wire it up only
    # after end-to-end review with your Maviance integration manager.
```

## Authentication

The Smobilpay partner API uses **OAuth 2.0 `client_credentials`** exclusively.
Legacy HMAC request signing is **not** supported.

The client handles token issuance for you:

- On first authenticated request, the client POSTs the partner credentials
  to `/oauth/token` and caches the returned bearer.
- Subsequent requests reuse the cached bearer until it is within
  `token_refresh_skew_seconds` of expiry (default 30s).
- A 401 from `/v2/*` invalidates the cache and retries the request once
  with a freshly minted bearer.

The OAuth manager is exposed for diagnostics:

```python
client.tokens.access_token()  # current valid bearer (mints if needed)
client.tokens.refresh()       # force a fresh mint
client.tokens.cached_token    # diagnostic view (OAuth2Token | None)
```

## API groups

| Attribute | Operations | Spec tag |
| --- | --- | --- |
| `client.verify` | `ping()`, `account()`, `history_by_date_range(from, to)`, `history_by_ptn(ptn)`, `history_by_trid(trid)`, `verify_transaction(ptn)` | Verify |
| `client.masterdata` | `merchants()`, `services()`, `products(service_id=None)`, `vouchers(id)`, `topups(id)`, `cashins(id)`, `cashouts(id)` | Masterdata |
| `client.account_validation` | `verify_service_number(merchant, id, number)`, `validate_account(destination, id)` | Account Validation |
| `client.initiate` | `bills(merchant, id, number)`, `subscriptions(merchant, id, service_number=, customer_number=)`, `quote(QuoteRequest)` | Initiate |
| `client.confirm` | `collect(CollectionRequest)` | Confirm |

Detailed per-operation docs live in [docs/api/](docs/api/) and cross-reference
the OpenAPI spec at
[docs/partner-spec/s3p_3.2.0_openapi_specs_partner.yml](docs/partner-spec/s3p_3.2.0_openapi_specs_partner.yml).

## Error handling

Three exception classes, all subclasses of `SmobilpayError`:

- `SmobilpayAuthError(http_status, oauth_error, message)` — `/oauth/token`
  failures and unrecoverable bearer rejections.
- `SmobilpayApiError(http_status, error, body)` — non-auth 4xx/5xx from
  `/v2/*`. `error` is the parsed `{respCode, devMsg, usrMsg, link}`
  envelope when the server returned one; `None` when the body was not a
  recognised envelope.
- `SmobilpayError` — everything unexpected (network, JSON parse, schema
  validation, transport bug).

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

## Running the smoke test

The repository ships a smoke-test harness that exercises 15 partner scenarios
in the same order and with the same labels as the Java client's harness.

The harness is **quote-only by default** and never calls `/v2/collectstd` —
except for the cash-in scenario, which opts into a real `POST /v2/collectstd`
when `cashin.collect: true` is set. That **moves money** on the configured
environment; leave `collect: false` (or omit it) to stay quote-only.

1. Copy the example config and fill in your acceptance-environment values:

   ```bash
   cp smoke-test.example.json smoke-test.json
   $EDITOR smoke-test.json
   ```

2. Run the harness:

   ```bash
   make smoke-test
   ```

3. To diff the Python output against the Java client side-by-side, with the
   `s3p-clients` mono-repo checked out and the Java client at `../java`:

   ```bash
   make smoke-test-vs-java
   ```

Output format and exit codes (0 all-pass, 1 any-fail, 2 config error) match
the Java client byte-for-byte modulo timestamps, identifiers, and bearer
prefixes.

## Comparing to other language clients

This client is one of several partner-facing clients under
`s3p-clients/{python,java,go,php,dart,nodejs}`. The Python and Java clients
are kept in lockstep — same API surface, same `smoke-test.json` shape, same
scenario order and labels — so a partner moving between them needs no mental
translation.

## Tests

```bash
make test         # full suite (unit + integration)
make lint         # ruff
make type-check   # mypy --strict
make security     # bandit
```

The project enforces ≥85 % coverage. Current coverage is ~97 %.
