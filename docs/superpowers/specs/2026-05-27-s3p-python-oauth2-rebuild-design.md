# Smobilpay S3P Python Client — OAuth2 Rebuild Design

**Date:** 2026-05-27
**Status:** Design — awaiting approval
**Owner:** MNO
**Target spec:** `s3p_3.2.0_openapi_specs_partner.yml` (v3.2.0-partner)
**Reference client:** `/root/s3p-clients/java` (org.maviance:smobilpay-java-client:3.2.0)
**Working dir:** `/root/s3p-clients/python`

## 1. Goal

Rebuild the Python S3P client from scratch so it is feature- and
behaviour-compliant with the partner-facing v3.2.0 spec and at parity
with the Java client. Drop HMAC entirely in favour of OAuth 2.0
`client_credentials`. Ship a real test suite, real docs aligned to the
partner spec, and a smoke-test harness that consumes the same
`smoke-test.json` shape the Java client does so the two clients can be
diffed against one live partner environment.

## 2. Non-goals (v1)

- HMAC request signing (removed; replaced by OAuth2 only).
- Async / `AsyncSmobilpayClient` (architecture leaves room, deferred).
- Webhooks / callback handling (separate concern; not in partner spec).
- Backward-compat shims for the old `services/*` and `models/*` paths
  (rebuild is intentional and total).
- Automated PyPI publishing pipeline (package will be ready to publish,
  but the actual `twine upload` step is out of scope).

## 3. Stack decisions

| Concern | Choice | Reason |
|---|---|---|
| Python floor | 3.9+ | Modern union syntax, still widely supported, matches the spirit of "Java 17+" on the Java client. |
| HTTP | `httpx` (sync) | Modern Python SDK default. Sync API now, async-ready later without restructuring. Per-request timeouts. |
| Models | `pydantic v2` | Validates real-money fields at the boundary, parses `respCode/devMsg/usrMsg/link` Error envelopes safely, alias-driven `snake_case` <-> `camelCase` mapping. |
| Tests | `pytest` + `respx` + `pytest-cov` + `pytest-randomly` | Standard modern Python testing stack. `respx` mocks httpx natively. |
| Lint / format | `ruff`, `black` | Per project rules. |
| Type-check | `mypy --strict` | Catches alias misuse, missing returns, optional handling. |
| Security scan | `bandit` | Per project rules. |
| Build | `pyproject.toml` (PEP 621) | Modern packaging; no `setup.py`. |

Explicitly **not** using `openapi-python-client` or any autogen tool —
the partner spec has 17 ops and ~15 schemas, hand-rolled wins on
ergonomics and test quality, and the previous developer's autogen-heavy
approach is what we are walking away from.

## 4. Package layout

```
/root/s3p-clients/python/
├── pyproject.toml              # PEP 621 metadata, deps, ruff/black/mypy/pytest config
├── README.md                   # Rewritten, aligned to partner OpenAPI spec
├── LICENSE                     # Kept
├── Makefile                    # smoke-test, smoke-test-vs-java, test, lint, type-check
├── Dockerfile                  # Refreshed: install via pip + run the smoke test
├── smoke-test.example.json     # Verbatim copy of Java client's example (Java<->Python parity)
├── .env.example                # OAuth2 vars only (no HMAC)
│
├── docs/
│   ├── api/                    # Per-API-group docs aligned to partner spec
│   │   ├── verify.md
│   │   ├── masterdata.md
│   │   ├── account_validation.md
│   │   ├── initiate.md
│   │   └── confirm.md
│   ├── migration-from-hmac.md  # Short note for old s3_api_auth users
│   ├── partner-spec/
│   │   └── s3p_3.2.0_openapi_specs_partner.yml   # Vendored copy from /root/php-smobilpay-s3p-api/apidocs/
│   └── superpowers/specs/
│       └── 2026-05-27-s3p-python-oauth2-rebuild-design.md   # This file
│
├── src/smobilpay/
│   ├── __init__.py             # Re-exports: SmobilpayClient, SmobilpayConfig, exceptions
│   ├── client.py               # SmobilpayClient facade
│   ├── config.py               # SmobilpayConfig (frozen pydantic model)
│   ├── exceptions.py           # SmobilpayError, SmobilpayAuthError, SmobilpayApiError
│   │
│   ├── auth/
│   │   ├── __init__.py
│   │   └── oauth2.py           # OAuth2TokenManager
│   │
│   ├── http/
│   │   ├── __init__.py
│   │   └── transport.py        # HttpTransport
│   │
│   ├── api/
│   │   ├── __init__.py
│   │   ├── verify.py           # ping, account, history_by_date_range, verify_transaction
│   │   ├── masterdata.py       # merchants, services, products, vouchers, topups, cashins, cashouts
│   │   ├── account_validation.py # verify_service_number, validate_account
│   │   ├── initiate.py         # bills, subscriptions, quote
│   │   └── confirm.py          # collect
│   │
│   └── models/
│       ├── __init__.py         # Re-exports all
│       ├── common.py           # I18nText, ApiError, CurrencyCode, CountryCode
│       ├── ping.py
│       ├── account.py
│       ├── merchant.py         # Merchant + MerchantStatus
│       ├── service.py          # Service + ServiceType + ServiceStatus
│       ├── payment_item.py     # PaymentItem protocol + Product, Voucher, Topup, Cashin, Cashout, Bill, Subscription
│       ├── quote.py            # QuoteRequest, QuoteResponse
│       ├── collection.py       # CollectionRequest, CollectionResponse
│       ├── payment_status.py   # PaymentStatus + PaymentStatusType
│       └── customer_account.py # CustomerAccount + AccountStatus + Commission
│
├── tests/
│   ├── __init__.py
│   ├── conftest.py             # respx fixtures, sample partner-spec JSON fixtures
│   ├── fixtures/
│   │   └── *.json              # Canned responses lifted from the OpenAPI examples block
│   ├── unit/
│   │   ├── test_config.py
│   │   ├── test_oauth2_token_manager.py
│   │   ├── test_transport.py
│   │   ├── test_models.py
│   │   ├── test_verify_api.py
│   │   ├── test_masterdata_api.py
│   │   ├── test_account_validation_api.py
│   │   ├── test_initiate_api.py
│   │   └── test_confirm_api.py
│   └── integration/
│       └── test_facade.py      # End-to-end against a respx-mocked partner, mirrors smoke scenarios offline
│
└── smoke_test/
    ├── __init__.py
    ├── __main__.py             # python -m smoke_test [path]
    ├── runner.py               # Scenarios mirroring Java SmokeTest.java
    └── config.py               # Pydantic model for smoke-test.json — same shape as Java
```

## 5. Public surface

```python
from smobilpay import SmobilpayClient, SmobilpayConfig
from smobilpay.exceptions import SmobilpayError, SmobilpayAuthError, SmobilpayApiError
from smobilpay.models import QuoteRequest, CollectionRequest

config = SmobilpayConfig(
    base_url="https://api.acceptance.example.invalid",
    public_key=os.environ["SMOBILPAY_PUBLIC_KEY"],
    secret_key=os.environ["SMOBILPAY_SECRET_KEY"],
)

with SmobilpayClient(config) as client:
    pong = client.verify.ping()
    merchants = client.masterdata.merchants()
    bills = client.initiate.bills(merchant="ENEO", service_id=10039, service_number="203157530")
    quote = client.initiate.quote(QuoteRequest(amount=500, pay_item_id=bills[0].pay_item_id))
    # client.confirm.collect(CollectionRequest(quote_id=quote.quote_id, customer_phonenumber=..., trid=...))
```

API groups are **attributes**, not callables (Pythonic, matches how
Stripe / Anthropic SDKs look). The facade itself is a context manager so
the underlying `httpx.Client` is closed cleanly.

## 6. Auth — `OAuth2TokenManager`

`smobilpay/auth/oauth2.py`. Direct port of the Java
`OAuth2TokenManager`.

- `POST {base_url}/oauth/token` with:
  - `Authorization: Basic base64(publicKey:secretKey)`
  - `Content-Type: application/x-www-form-urlencoded`
  - Body: `grant_type=client_credentials`
- Parses `{access_token, token_type, expires_in}`.
- Caches `(access_token, token_type, expires_at)` in memory.
- `access_token()` — returns the cached token, mints a fresh one if
  `now + skew >= expires_at`. Default skew 30s, configurable via
  `SmobilpayConfig.token_refresh_skew`.
- `refresh()` — forces a fresh mint regardless of cache state; returns
  the new bearer.
- `cached_token` — read-only view for diagnostics and the smoke test's
  "OAuth 2.0 token refresh" scenario.
- Thread-safe via a single `threading.Lock`. Concurrent callers see one
  in-flight mint; the loser observes the cached result.
- Errors:
  - Non-2xx → `SmobilpayAuthError(http_status, oauth_error, message)`.
    `oauth_error` is parsed from the standard OAuth2
    `{"error": "invalid_client", ...}` body when present.
  - Network / parse failure → `SmobilpayAuthError(0, None, message)`.

## 7. HTTP transport — `HttpTransport`

`smobilpay/http/transport.py`. Single thin layer all five API groups go
through.

- Constructor owns one `httpx.Client(timeout=config.request_timeout)`.
- One method:
  ```python
  def request(
      self,
      method: str,
      path: str,
      *,
      query: dict | None = None,
      body: BaseModel | dict | None = None,
      response_model: type[T] | None = None,
  ) -> T | None
  ```
- Always attaches:
  - `Authorization: Bearer {token_manager.access_token()}`
  - `x-api-version: {config.api_version}`  (defaults to `3.0.0`)
  - `Accept: application/json`
  - `Content-Type: application/json` (only when body present)
- 2xx with `response_model` → `response_model.model_validate_json(body)`.
- 2xx without model → returns `None`.
- 401 from a `/v2/*` op → invalidates the token, retries once, raises
  `SmobilpayAuthError` if still 401.
- Other 4xx / 5xx → parses the `{respCode, devMsg, usrMsg, link}`
  envelope into `ApiError` and raises `SmobilpayApiError(http_status,
  error, body)`. If the body is not a recognised error envelope,
  raises with `error=None` and the raw body retained.
- JSON parse or pydantic validation failure → `SmobilpayError`.

The transport is the single place network behaviour is defined; every
API method is a one-line call into it.

## 8. Models

All `pydantic.BaseModel` subclasses under `smobilpay/models/` with:

```python
model_config = ConfigDict(
    frozen=True,                # immutability (matches common/coding-style.md)
    populate_by_name=True,      # accept both wire name and snake_case
    extra="ignore",             # forward-compatible with new wire fields
    use_enum_values=False,
)
```

Wire names → Python names via pydantic field aliases:

```python
class Account(BaseModel):
    balance: float
    currency: CurrencyCode
    agent_name: str = Field(alias="agentName")
    agent_id: str = Field(alias="agentId")
    company_name: str = Field(alias="companyName")
    limit_max: float = Field(alias="limitMax")
    limit_remaining: float = Field(alias="limitRemaining")
    # ...
```

Enums:

- `ServiceType`, `ServiceStatus`, `MerchantStatus`, `PaymentStatusType`,
  `AccountStatus`, `BillType`, `AmountType` — all `str, Enum` (for
  3.9/3.10 compat; not `StrEnum` which is 3.11+).
- `CurrencyCode`, `CountryCode` — typed string aliases with a validator
  that checks length (3 chars) but does not enforce a closed
  enumeration; we trust the server.

`I18nText` is modelled as a thin wrapper over `dict[str, str]` with a
`get_localized(lang: str, fallback: str = "en") -> str` helper.

`PaymentItem` is a `typing.Protocol` exposing the common fields
(`pay_item_id`, `amount_local_cur`, `local_cur`, `amount_type`, `name`)
so `quote` and `collect` accept any of `Product` / `Voucher` / `Topup` /
`Cashin` / `Cashout` / `Bill` / `Subscription`.

`ApiError` parses the partner envelope:

```python
class ApiError(BaseModel):
    resp_code: int = Field(alias="respCode")
    dev_msg: str = Field(alias="devMsg")
    usr_msg: str | None = Field(default=None, alias="usrMsg")
    link: str | None = None
```

## 9. Exceptions

```python
class SmobilpayError(Exception):
    """Base. Anything unexpected (network, JSON parse, schema, transport bug)."""

class SmobilpayAuthError(SmobilpayError):
    """/oauth/token failures and unrecoverable bearer rejections."""
    http_status: int
    oauth_error: str | None        # e.g. "invalid_client", from OAuth2 body
    def __init__(self, http_status, oauth_error, message): ...

class SmobilpayApiError(SmobilpayError):
    """Non-auth 4xx/5xx from /v2/* operations."""
    http_status: int
    error: ApiError | None         # parsed Error envelope, None if body unparseable
    body: str | None               # raw body for diagnostics
    def __init__(self, http_status, error, body): ...
```

Matches the Java exception family one-to-one so smoke-test scenarios
behave identically.

## 10. API groups — exact method list

| Group | Method | Operation | HTTP | Path |
|---|---|---|---|---|
| `verify` | `ping()` | get-ping | GET | /v2/ping |
| `verify` | `account()` | get-agent-account | GET | /v2/account |
| `verify` | `history_by_date_range(date_from, date_to)` | payment-history | GET | /v2/historystd |
| `verify` | `history_by_ptn(ptn)` | payment-history | GET | /v2/historystd |
| `verify` | `history_by_trid(trid)` | payment-history | GET | /v2/historystd |
| `verify` | `verify_transaction(ptn)` | verify-transaction | GET | /v2/verifytx |
| `masterdata` | `merchants()` | get-merchant-data | GET | /v2/merchant |
| `masterdata` | `services()` | get-all-services-data | GET | /v2/service |
| `masterdata` | `products(service_id=None)` | get-generic-products | GET | /v2/product |
| `masterdata` | `vouchers(service_id)` | get-voucher-products | GET | /v2/voucher |
| `masterdata` | `topups(service_id)` | get-topup-products | GET | /v2/topup |
| `masterdata` | `cashins(service_id)` | get-cashin-products | GET | /v2/cashin |
| `masterdata` | `cashouts(service_id)` | get-cashout-products | GET | /v2/cashout |
| `account_validation` | `verify_service_number(merchant, service_id, service_number)` | verify-service-number | GET | /v2/verify |
| `account_validation` | `validate_account(destination, service_id)` | validate-account | GET | /v2/validate |
| `initiate` | `bills(merchant, service_id, service_number)` | get-bills | GET | /v2/bill |
| `initiate` | `subscriptions(merchant, service_id, service_number, customer_number)` | search-subscription | GET | /v2/subscription |
| `initiate` | `quote(request: QuoteRequest)` | quote-standard | POST | /v2/quotestd |
| `confirm` | `collect(request: CollectionRequest)` | confirm-transaction | POST | /v2/collectstd |

Plus the auth surface:

| Accessor | Returns |
|---|---|
| `client.tokens.access_token()` | Current valid bearer (mints if needed). |
| `client.tokens.refresh()` | Forces a fresh mint. |
| `client.tokens.cached_token` | Diagnostic view (`OAuth2Token` or `None`). |

## 11. Testing strategy

Target: **>= 85% coverage** (project rules require >= 80%; payment SDK
warrants higher).

**Unit (`tests/unit/`)** — pure-Python, fast, no network:

- `test_config.py` — required fields, defaults, immutability, base-URL
  trailing-slash normalisation, env-var ergonomics.
- `test_oauth2_token_manager.py` — mint success, cache hit, skew-driven
  refresh, force-refresh, `invalid_client` parsing, network failure,
  malformed JSON, concurrent-callers single-mint via lock.
- `test_transport.py` — bearer and `x-api-version` headers attached,
  401 retry-once behaviour, Error-envelope parsing, JSON failure,
  unmodelled-2xx returns `None`.
- `test_models.py` — for every model: alias round-trip against a
  canned JSON fixture lifted from the partner OpenAPI `examples` block,
  frozen-instance assertion, enum coverage.
- `test_<group>_api.py` — for each API group, one test per operation
  asserting URL, method, query params, body shape, response parsing.

**Integration (`tests/integration/test_facade.py`)** — full
`SmobilpayClient` against a respx-mocked partner. Mirrors the smoke
scenarios but offline. Catches wiring bugs that unit tests miss.

**Tooling**:

```
pytest
pytest-cov
respx
pytest-randomly
```

Markers: `@pytest.mark.unit`, `@pytest.mark.integration`.

**Quality gates** (Makefile + CI):

```
ruff check src tests smoke_test
black --check src tests smoke_test
mypy --strict src/smobilpay
bandit -r src/smobilpay
pytest --cov=smobilpay --cov-report=term-missing --cov-fail-under=85
```

## 12. Smoke-test harness — Python <-> Java parity

This is the centrepiece for cross-language verification.

- **Config shape**: `smoke-test.json` uses the same field names and
  per-flow blocks as the Java client (`baseUrl`, `publicKey`,
  `secretKey`, `apiVersion`, `cashout`, `bill`, `topup`, `voucher`,
  `product`, `subscription`, `cashin`, `verify`, `validate`). The Java
  `smoke-test.example.json` is copied verbatim into the Python repo
  root so one file drives both clients.
- **Path resolution** (matches Java):
  1. First CLI argument (`python -m smoke_test path/to.json`)
  2. `SMOBILPAY_SMOKE_CONFIG` env var
  3. `./smoke-test.json`
- **Scenario list** (same order and names as Java):
  1. Ping (auth probe)
  2. OAuth 2.0 token refresh
  3. Account profile
  4. Merchant catalog
  5. Service catalog
  6. Collection — cash-out (discover + quote)
  7. Collection — bill payment (discover + quote)
  8. Collection — airtime top-up (discover + quote)
  9. Collection — voucher purchase (discover + quote)
  10. Collection — product purchase (discover + quote)
  11. Collection — subscription top-up (discover + quote)
  12. Disbursement — cash-in (discover + quote)
  13. Account validation — verify serviceNumber
  14. Account validation — validate destination
  15. History - last 7 days
- **Behaviour**: read-only / quote-only. Never calls `/v2/collectstd`.
- **Output**: same `RUN / PASS / FAIL / SKIP` lines, same
  `Summary: N passed, M skipped, K failed` footer. Allows direct
  `diff` against the Java output.
- **Exit codes**: `0` all-pass, `1` any-fail, `2` config error.
  Matches Java.
- **Make targets**:
  - `make smoke-test` — runs the Python harness against
    `./smoke-test.json`.
  - `make smoke-test-vs-java` — runs both clients side-by-side,
    captures their output to `out/smoke-python.log` and
    `out/smoke-java.log`, and emits a `diff -u` between them. The Java
    side is invoked via
    `(cd ../java && ./gradlew runSmokeTest --console=plain --quiet)`.
    Designed for the moment you sign off on the Python rebuild.

## 13. Documentation strategy

- **README.md** — rewritten from scratch following the structure of the
  Java README:
  1. What this client does
  2. Requirements
  3. Installation (pip-from-PyPI **and** local-clone-install fallback)
  4. Quick start (the `SmobilpayClient` example above)
  5. Authentication (OAuth2-only, HMAC explicitly dropped, link to the
     partner spec)
  6. Per-API-group cheat sheet
  7. Error handling
  8. Running the smoke test (with a side note on
     `make smoke-test-vs-java`)
  9. Comparing to the Java / other-language clients
- **docs/api/{verify,masterdata,account_validation,initiate,confirm}.md**
   — one file per API group. For each operation: `operationId` from the
  partner spec, HTTP method/path, parameters, response model, common
  error codes (e.g. `respCode 41004` on voucher serviceId mismatch,
  `respCode 40408` on verify-not-supported). Cross-references
  `docs/partner-spec/s3p_3.2.0_openapi_specs_partner.yml`.
- **docs/migration-from-hmac.md** — short "we dropped HMAC, OAuth2 now,
  here's how to get credentials" note for anyone on the old
  `s3_api_auth.py`.
- The old autogenerated `docs/Model/*.md` and `docs/Api/*.md` are
  deleted.

## 14. Migration / git strategy

- Work happens on a fresh branch (`feat/oauth2-rebuild`).
- The old files (`configuration.py`, `s3_api_auth.py`, `main.py`,
  `models/`, `services/`, old top-level `docs/Model` and `docs/Api`,
  `requirements.txt`) are **deleted in the same commit** that
  introduces `src/smobilpay/`. No half-state.
- `.env.example` rewritten to OAuth2-only variables:
  - `SMOBILPAY_BASE_URL`
  - `SMOBILPAY_PUBLIC_KEY`
  - `SMOBILPAY_SECRET_KEY`
  - `SMOBILPAY_API_VERSION` (optional, defaults to `3.0.0`)
- Squash-friendly commit history sketched as:
  1. `chore: scaffold pyproject + tooling + ci` (pyproject, ruff,
     black, mypy, bandit, gitignore tweaks)
  2. `refactor: remove legacy HMAC client and autogen docs`
  3. `feat(models): pydantic v2 models aligned to partner v3.2.0 spec`
  4. `feat(auth): OAuth2TokenManager with cache + skew refresh`
  5. `feat(http): HttpTransport with bearer attach + 401 retry +
     Error envelope`
  6. `feat(api): masterdata, verify, account-validation, initiate,
     confirm groups`
  7. `feat(client): SmobilpayClient facade + SmobilpayConfig`
  8. `test: unit + integration coverage >= 85%`
  9. `feat(smoke-test): Python harness with Java-parity JSON config`
  10. `docs: README + per-group API docs aligned to partner spec`
  11. `chore: refresh Dockerfile + .env.example`

## 15. Risks and open questions

| Risk | Mitigation |
|---|---|
| Partner OpenAPI examples are sparse for some schemas. | Cross-check against the Java model unit tests; lift their fixtures where ours are missing. |
| `pydantic v2` aliases interact subtly with `populate_by_name` + `frozen`. | Cover round-trip serialisation in `test_models.py` for every model, both directions. |
| 401 retry can mask a permanent credential issue if the OAuth manager keeps re-minting. | Track consecutive 401s on the transport; raise `SmobilpayAuthError` after two failed retries on the same request. |
| Java client uses Java 17 `record` semantics (immutable). Python `frozen=True` only enforces at top level. | Document explicitly; rely on pydantic's deep-freeze of containers (tuples, frozen sub-models). |
| Smoke harness depends on the Java gradle build to compare. | The Java compare target is optional; the Python smoke run does not require Java. |

## 16. Acceptance checklist

The rebuild is done when:

- [ ] `make lint type-check test` is green with >= 85% coverage.
- [ ] `make smoke-test` runs all 15 scenarios green against the
      acceptance partner environment.
- [ ] `make smoke-test-vs-java` shows a clean diff (modulo timestamps,
      token prefixes, and identifiers) between Python and Java output.
- [ ] `import smobilpay; smobilpay.__version__` works after
      `pip install -e .`.
- [ ] README and per-group docs reference only OAuth2; no HMAC mention
      remains except in `docs/migration-from-hmac.md`.
- [ ] `s3_api_auth.py`, the top-level `services/` and `models/`, and
      the old `docs/Model/*.md`/`docs/Api/*.md` files are gone.
