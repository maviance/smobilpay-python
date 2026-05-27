# S3P Python Client — OAuth2 Rebuild Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rebuild `/root/s3p-clients/python` from scratch into a partner-v3.2.0-compliant Python SDK with OAuth2-only auth, ≥85% test coverage, and a smoke-test harness at parity with the Java client.

**Architecture:** Single `SmobilpayClient` facade backed by `OAuth2TokenManager` + `HttpTransport` + five API-group classes. All HTTP through one `httpx.Client`. All wire JSON validated through frozen pydantic v2 models. Tests use `respx` to stub httpx; the smoke harness is a thin runner that reuses the SDK and reads the same `smoke-test.json` shape as the Java client.

**Tech Stack:** Python 3.9+, httpx, pydantic v2, pytest + respx + pytest-cov + pytest-randomly, ruff, black, mypy --strict, bandit. Packaging via pyproject.toml (PEP 621).

**Spec:** [docs/superpowers/specs/2026-05-27-s3p-python-oauth2-rebuild-design.md](../specs/2026-05-27-s3p-python-oauth2-rebuild-design.md)

**Working branch:** Create `feat/oauth2-rebuild` before starting Task 1.

```bash
git checkout -b feat/oauth2-rebuild
```

---

## Phase 1 — Scaffold

### Task 1: pyproject.toml + tooling config

**Files:**
- Create: `pyproject.toml`
- Create: `.python-version`
- Modify: `.gitignore`

- [ ] **Step 1: Write `pyproject.toml`**

```toml
[build-system]
requires = ["hatchling>=1.21"]
build-backend = "hatchling.build"

[project]
name = "smobilpay-s3p-client"
version = "0.1.0"
description = "Python client for the Smobilpay S3P partner API (v3.2.0)."
readme = "README.md"
requires-python = ">=3.9"
license = { file = "LICENSE" }
authors = [{ name = "Maviance" }]
classifiers = [
    "Development Status :: 4 - Beta",
    "Intended Audience :: Developers",
    "Programming Language :: Python :: 3",
    "Programming Language :: Python :: 3.9",
    "Programming Language :: Python :: 3.10",
    "Programming Language :: Python :: 3.11",
    "Programming Language :: Python :: 3.12",
    "Topic :: Office/Business :: Financial",
]
dependencies = [
    "httpx>=0.27,<1.0",
    "pydantic>=2.6,<3.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0",
    "pytest-cov>=5.0",
    "pytest-randomly>=3.15",
    "respx>=0.21",
    "ruff>=0.5",
    "black>=24.4",
    "mypy>=1.10",
    "bandit>=1.7",
]

[project.urls]
Homepage = "https://apidocs.smobilpay.com"

[tool.hatch.build.targets.wheel]
packages = ["src/smobilpay", "smoke_test"]

[tool.ruff]
line-length = 100
target-version = "py39"

[tool.ruff.lint]
select = ["E", "F", "I", "B", "UP", "SIM", "RUF"]
ignore = ["E501"]

[tool.black]
line-length = 100
target-version = ["py39"]

[tool.mypy]
python_version = "3.9"
strict = true
warn_return_any = true
warn_unused_ignores = true
disallow_untyped_defs = true
disallow_incomplete_defs = true
check_untyped_defs = true
plugins = ["pydantic.mypy"]

[tool.pytest.ini_options]
minversion = "8.0"
testpaths = ["tests"]
markers = [
    "unit: fast unit tests with no network",
    "integration: end-to-end tests with respx-mocked partner",
]
addopts = "-ra --strict-markers"

[tool.coverage.run]
branch = true
source = ["smobilpay"]
omit = ["smoke_test/*", "tests/*"]

[tool.coverage.report]
show_missing = true
fail_under = 85
```

- [ ] **Step 2: Write `.python-version`**

```
3.11
```

- [ ] **Step 3: Append to `.gitignore`**

```
# Build artifacts
build/
dist/
*.egg-info/

# Tooling caches
.mypy_cache/
.ruff_cache/
.pytest_cache/
.coverage
coverage.xml
htmlcov/

# Smoke-test runtime
smoke-test.json
out/
```

- [ ] **Step 4: Verify the file parses**

```bash
python -c "import tomllib, pathlib; tomllib.loads(pathlib.Path('pyproject.toml').read_text())"
```

Expected: exit 0, no output.

- [ ] **Step 5: Commit**

```bash
git add pyproject.toml .python-version .gitignore
git commit -m "chore: scaffold pyproject.toml with httpx + pydantic v2 + dev tooling"
```

---

### Task 2: Remove legacy HMAC code and autogen docs

**Files:**
- Delete: `configuration.py`, `s3_api_auth.py`, `main.py`, `requirements.txt`
- Delete: `models/`, `services/`, `docs/Model/`, `docs/Api/`

- [ ] **Step 1: Verify nothing else imports the legacy modules**

```bash
grep -rn "from configuration\|from s3_api_auth\|from services\|from models" \
  --include="*.py" /root/s3p-clients/python
```

Expected: only matches inside the files about to be deleted.

- [ ] **Step 2: Delete legacy files and directories**

```bash
git rm configuration.py s3_api_auth.py main.py requirements.txt
git rm -r models/ services/ docs/Model/ docs/Api/
```

- [ ] **Step 3: Verify the tree no longer contains them**

```bash
ls /root/s3p-clients/python
```

Expected: only `Dockerfile`, `LICENSE`, `README.md`, `docs/`, `pyproject.toml`, `.python-version`, `.env.example`, `.gitignore`, `.github/`, `.git/`.

- [ ] **Step 4: Commit**

```bash
git commit -m "refactor: remove legacy HMAC client and autogenerated docs"
```

---

### Task 3: Directory skeleton + vendored partner spec + Makefile

**Files:**
- Create: `src/smobilpay/__init__.py` and per-subpackage `__init__.py`
- Create: `tests/__init__.py`, `tests/unit/__init__.py`, `tests/integration/__init__.py`, `tests/conftest.py`
- Create: `smoke_test/__init__.py`
- Create: `docs/partner-spec/s3p_3.2.0_openapi_specs_partner.yml` (vendored)
- Create: `Makefile`

- [ ] **Step 1: Create directories**

```bash
mkdir -p src/smobilpay/auth src/smobilpay/http src/smobilpay/api src/smobilpay/models
mkdir -p tests/unit tests/integration tests/fixtures
mkdir -p smoke_test docs/partner-spec docs/api
```

- [ ] **Step 2: Write `src/smobilpay/__init__.py`**

```python
"""Python client for the Smobilpay S3P partner API (v3.2.0)."""

__version__ = "0.1.0"

# Public re-exports are wired up in Task 20 once SmobilpayClient exists.
```

- [ ] **Step 3: Create empty `__init__.py` files for every subpackage**

```bash
for f in src/smobilpay/auth src/smobilpay/http src/smobilpay/api src/smobilpay/models \
         tests tests/unit tests/integration smoke_test; do
  : > "$f/__init__.py"
done
```

- [ ] **Step 4: Vendor the partner OpenAPI spec**

```bash
cp /root/php-smobilpay-s3p-api/apidocs/s3p_3.2.0_openapi_specs_partner.yml \
   docs/partner-spec/s3p_3.2.0_openapi_specs_partner.yml
```

- [ ] **Step 5: Write `tests/conftest.py`**

```python
"""Shared pytest fixtures for the smobilpay test suite."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

FIXTURES_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture
def load_fixture():
    """Load a canned JSON fixture by filename (with or without .json extension)."""

    def _load(name: str) -> dict:
        path = FIXTURES_DIR / (name if name.endswith(".json") else f"{name}.json")
        return json.loads(path.read_text())

    return _load
```

- [ ] **Step 6: Write `Makefile`**

```make
.PHONY: install lint format type-check security test test-unit test-integration \
        smoke-test smoke-test-vs-java clean

PYTHON ?= python

install:
	$(PYTHON) -m pip install -e ".[dev]"

lint:
	ruff check src tests smoke_test

format:
	black src tests smoke_test
	ruff check --fix src tests smoke_test

type-check:
	mypy --strict src/smobilpay

security:
	bandit -r src/smobilpay

test: test-unit test-integration

test-unit:
	pytest -m unit --cov=smobilpay --cov-report=term-missing

test-integration:
	pytest -m integration --cov=smobilpay --cov-append --cov-report=term-missing

smoke-test:
	$(PYTHON) -m smoke_test

smoke-test-vs-java:
	@mkdir -p out
	$(PYTHON) -m smoke_test 2>&1 | tee out/smoke-python.log
	@(cd ../java && ./gradlew runSmokeTest --console=plain --quiet) 2>&1 | tee out/smoke-java.log
	@echo "----- diff Java vs Python -----"
	@diff -u out/smoke-java.log out/smoke-python.log || true

clean:
	rm -rf build dist *.egg-info .mypy_cache .ruff_cache .pytest_cache .coverage out
```

- [ ] **Step 7: Install and smoke-import**

```bash
make install
python -c "import smobilpay; print(smobilpay.__version__)"
```

Expected: `0.1.0`.

- [ ] **Step 8: Commit**

```bash
git add src/ tests/ smoke_test/ docs/ Makefile
git commit -m "chore: scaffold src/smobilpay skeleton, conftest, Makefile, and vendor partner spec"
```

---

## Phase 2 — Foundation (exceptions, config, common models)

### Task 4: Exceptions

**Files:**
- Create: `src/smobilpay/exceptions.py`
- Create: `tests/unit/test_exceptions.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_exceptions.py
import pytest

from smobilpay.exceptions import SmobilpayApiError, SmobilpayAuthError, SmobilpayError


@pytest.mark.unit
class TestExceptionHierarchy:
    def test_base_is_exception(self):
        assert issubclass(SmobilpayError, Exception)

    def test_auth_is_smobilpay_error(self):
        assert issubclass(SmobilpayAuthError, SmobilpayError)

    def test_api_is_smobilpay_error(self):
        assert issubclass(SmobilpayApiError, SmobilpayError)


@pytest.mark.unit
class TestSmobilpayAuthError:
    def test_carries_status_and_oauth_error(self):
        err = SmobilpayAuthError(401, "invalid_client", "creds rejected")
        assert err.http_status == 401
        assert err.oauth_error == "invalid_client"
        assert "creds rejected" in str(err)

    def test_oauth_error_optional(self):
        err = SmobilpayAuthError(0, None, "network down")
        assert err.oauth_error is None


@pytest.mark.unit
class TestSmobilpayApiError:
    def test_carries_status_error_envelope_and_body(self):
        err = SmobilpayApiError(http_status=404, error=None, body='{"raw":"unparseable"}')
        assert err.http_status == 404
        assert err.error is None
        assert err.body == '{"raw":"unparseable"}'

    def test_error_field_accepts_api_error_model(self):
        # ApiError model is defined in Task 6; this just asserts the attribute exists.
        err = SmobilpayApiError(http_status=400, error=object(), body=None)
        assert err.error is not None
```

- [ ] **Step 2: Run and confirm it fails**

```bash
pytest tests/unit/test_exceptions.py -v
```

Expected: ImportError or ModuleNotFoundError on `smobilpay.exceptions`.

- [ ] **Step 3: Write the implementation**

```python
# src/smobilpay/exceptions.py
"""Exception hierarchy for the Smobilpay client.

Mirrors the Java client's exception family one-to-one so cross-language
smoke-test comparisons behave identically.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from smobilpay.models.common import ApiError


class SmobilpayError(Exception):
    """Base for everything raised by this client.

    Raised directly for unexpected conditions: network failure, JSON parse
    failure, schema validation failure, transport bugs.
    """


class SmobilpayAuthError(SmobilpayError):
    """OAuth2 mint failure or unrecoverable bearer rejection.

    `http_status` is 0 when the failure was a network/parse error before a
    response could be observed. `oauth_error` is the standard OAuth2 error
    code (e.g. "invalid_client") parsed from the response body when
    present.
    """

    def __init__(self, http_status: int, oauth_error: Optional[str], message: str) -> None:
        super().__init__(message)
        self.http_status = http_status
        self.oauth_error = oauth_error


class SmobilpayApiError(SmobilpayError):
    """Non-auth 4xx/5xx from `/v2/*` operations.

    `error` carries the parsed `{respCode, devMsg, usrMsg, link}` envelope
    when the server returned one; `None` when the body was unparseable.
    `body` is the raw response body, always retained for diagnostics.
    """

    def __init__(
        self,
        http_status: int,
        error: Optional["ApiError"],
        body: Optional[str],
    ) -> None:
        msg = f"S3P API error (HTTP {http_status})"
        if error is not None:
            msg += f" respCode={getattr(error, 'resp_code', '?')} devMsg={getattr(error, 'dev_msg', '')}"
        super().__init__(msg)
        self.http_status = http_status
        self.error = error
        self.body = body
```

- [ ] **Step 4: Run tests**

```bash
pytest tests/unit/test_exceptions.py -v
```

Expected: all green.

- [ ] **Step 5: Commit**

```bash
git add src/smobilpay/exceptions.py tests/unit/test_exceptions.py
git commit -m "feat(exceptions): SmobilpayError + SmobilpayAuthError + SmobilpayApiError"
```

---

### Task 5: SmobilpayConfig

**Files:**
- Create: `src/smobilpay/config.py`
- Create: `tests/unit/test_config.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_config.py
import pytest
from pydantic import ValidationError

from smobilpay.config import SmobilpayConfig


@pytest.mark.unit
class TestSmobilpayConfigDefaults:
    def test_minimum_required_fields(self):
        cfg = SmobilpayConfig(
            base_url="https://api.example.invalid",
            public_key="pub",
            secret_key="sec",
        )
        assert str(cfg.base_url).rstrip("/") == "https://api.example.invalid"
        assert cfg.public_key == "pub"
        assert cfg.secret_key == "sec"
        assert cfg.api_version == "3.0.0"
        assert cfg.request_timeout_seconds == 30.0
        assert cfg.token_refresh_skew_seconds == 30.0

    def test_strips_trailing_slash_from_base_url(self):
        cfg = SmobilpayConfig(
            base_url="https://api.example.invalid/",
            public_key="pub",
            secret_key="sec",
        )
        assert not str(cfg.base_url).endswith("/")


@pytest.mark.unit
class TestSmobilpayConfigValidation:
    def test_missing_base_url_raises(self):
        with pytest.raises(ValidationError):
            SmobilpayConfig(public_key="pub", secret_key="sec")  # type: ignore[call-arg]

    def test_missing_credentials_raise(self):
        with pytest.raises(ValidationError):
            SmobilpayConfig(base_url="https://api.example.invalid")  # type: ignore[call-arg]

    def test_negative_timeout_rejected(self):
        with pytest.raises(ValidationError):
            SmobilpayConfig(
                base_url="https://api.example.invalid",
                public_key="pub",
                secret_key="sec",
                request_timeout_seconds=-1,
            )


@pytest.mark.unit
class TestSmobilpayConfigImmutability:
    def test_is_frozen(self):
        cfg = SmobilpayConfig(
            base_url="https://api.example.invalid",
            public_key="pub",
            secret_key="sec",
        )
        with pytest.raises(ValidationError):
            cfg.public_key = "other"  # type: ignore[misc]
```

- [ ] **Step 2: Run and confirm it fails**

```bash
pytest tests/unit/test_config.py -v
```

Expected: ImportError on `smobilpay.config`.

- [ ] **Step 3: Write the implementation**

```python
# src/smobilpay/config.py
"""Immutable configuration for the Smobilpay client."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator


class SmobilpayConfig(BaseModel):
    """Holds the partner base URL, OAuth2 credentials, and timing knobs.

    `base_url`, `public_key`, and `secret_key` are issued during partner
    onboarding by Maviance support. `api_version` defaults to "3.0.0" — the
    value mandated by the partner v3.2.0 spec for new integrations.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    base_url: HttpUrl
    public_key: str = Field(min_length=1)
    secret_key: str = Field(min_length=1)
    api_version: str = Field(default="3.0.0", min_length=1)
    request_timeout_seconds: float = Field(default=30.0, gt=0.0)
    token_refresh_skew_seconds: float = Field(default=30.0, ge=0.0)

    @field_validator("base_url", mode="after")
    @classmethod
    def _strip_trailing_slash(cls, value: HttpUrl) -> HttpUrl:
        # pydantic preserves trailing slash on HttpUrl; normalise so downstream
        # path joins like f"{base_url}/oauth/token" never produce a "//".
        text = str(value)
        if text.endswith("/"):
            text = text.rstrip("/")
            return HttpUrl(text)
        return value
```

- [ ] **Step 4: Run tests**

```bash
pytest tests/unit/test_config.py -v
```

Expected: all green.

- [ ] **Step 5: Commit**

```bash
git add src/smobilpay/config.py tests/unit/test_config.py
git commit -m "feat(config): frozen pydantic SmobilpayConfig with OAuth2 credentials"
```

---

### Task 6: Common models — ApiError, I18nText, currency/country codes

**Files:**
- Create: `src/smobilpay/models/common.py`
- Create: `tests/unit/test_common_models.py`
- Create: `tests/fixtures/api_error.json`

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_common_models.py
import pytest

from smobilpay.models.common import ApiError, CountryCode, CurrencyCode, I18nText


@pytest.mark.unit
class TestApiError:
    def test_parses_wire_aliases(self, load_fixture):
        payload = load_fixture("api_error")
        err = ApiError.model_validate(payload)
        assert err.resp_code == 40408
        assert err.dev_msg.startswith("Service")
        assert err.usr_msg == "Please contact support"
        assert err.link == "https://apidocs.smobilpay.com/errors/40408"

    def test_optional_fields_default_to_none(self):
        err = ApiError.model_validate({"respCode": 1, "devMsg": "x"})
        assert err.usr_msg is None
        assert err.link is None

    def test_is_frozen(self):
        err = ApiError(resp_code=1, dev_msg="x")
        with pytest.raises(Exception):
            err.resp_code = 2  # type: ignore[misc]


@pytest.mark.unit
class TestI18nText:
    def test_parses_language_and_local_text(self):
        t = I18nText.model_validate({"language": "fr", "localText": "Bonjour"})
        assert t.language == "fr"
        assert t.local_text == "Bonjour"

    def test_pick_localized_returns_requested_lang(self):
        from smobilpay.models.common import pick_localized

        items = [
            I18nText.model_validate({"language": "en", "localText": "Hello"}),
            I18nText.model_validate({"language": "fr", "localText": "Bonjour"}),
        ]
        assert pick_localized(items, "fr") == "Bonjour"

    def test_pick_localized_falls_back(self):
        from smobilpay.models.common import pick_localized

        items = [I18nText.model_validate({"language": "en", "localText": "Hello"})]
        assert pick_localized(items, "fr", fallback="en") == "Hello"

    def test_pick_localized_empty_when_neither_present(self):
        from smobilpay.models.common import pick_localized

        assert pick_localized([], "fr") == ""


@pytest.mark.unit
class TestCurrencyAndCountry:
    def test_currency_three_chars(self):
        assert CurrencyCode("XAF") == "XAF"

    def test_currency_length_validated_via_pydantic(self):
        from pydantic import BaseModel

        class M(BaseModel):
            cur: CurrencyCode

        with pytest.raises(Exception):
            M(cur="EU")  # type: ignore[arg-type]

    def test_country_three_chars(self):
        assert CountryCode("CMR") == "CMR"
```

- [ ] **Step 2: Write the fixture**

```json
{
  "respCode": 40408,
  "devMsg": "Service does not support pre-payment verification",
  "usrMsg": "Please contact support",
  "link": "https://apidocs.smobilpay.com/errors/40408"
}
```

- [ ] **Step 3: Run and confirm failure**

```bash
pytest tests/unit/test_common_models.py -v
```

Expected: ImportError on `smobilpay.models.common`.

- [ ] **Step 4: Write the implementation**

```python
# src/smobilpay/models/common.py
"""Common models shared across endpoint responses: error envelope, I18n, codes."""
from __future__ import annotations

from typing import Annotated, Optional

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

# ISO 4217 (currency) and ISO 3166-1 alpha-3 (country) — exactly 3 chars, no
# closed enumeration: we trust the server and only enforce shape.
CurrencyCode = Annotated[str, StringConstraints(min_length=3, max_length=3)]
CountryCode = Annotated[str, StringConstraints(min_length=3, max_length=3)]


class ApiError(BaseModel):
    """Standard `{respCode, devMsg, usrMsg, link}` envelope returned on 4xx/5xx."""

    model_config = ConfigDict(frozen=True, populate_by_name=True, extra="ignore")

    resp_code: int = Field(alias="respCode")
    dev_msg: str = Field(alias="devMsg")
    usr_msg: Optional[str] = Field(default=None, alias="usrMsg")
    link: Optional[str] = None


class I18nText(BaseModel):
    """A single localized text entry: one language + its localized string.

    Per the partner v3.2.0 spec, localizable fields (`Service.labelCustomerNumber`,
    `Service.labelServiceNumber`, `Service.hint`) are arrays of these entries.
    Use `pick_localized` below to select one from a list.
    """

    model_config = ConfigDict(frozen=True, populate_by_name=True, extra="ignore")

    language: str
    local_text: str = Field(alias="localText")


def pick_localized(
    items: list[I18nText],
    lang: str,
    fallback: str = "en",
) -> str:
    """Return the localized text for `lang`, or for `fallback`, or empty string."""
    by_lang = {item.language: item.local_text for item in items}
    if lang in by_lang:
        return by_lang[lang]
    if fallback in by_lang:
        return by_lang[fallback]
    return ""
```

- [ ] **Step 5: Run tests**

```bash
pytest tests/unit/test_common_models.py -v
```

Expected: all green.

- [ ] **Step 6: Commit**

```bash
git add src/smobilpay/models/common.py tests/unit/test_common_models.py tests/fixtures/api_error.json
git commit -m "feat(models): ApiError, I18nText, CurrencyCode, CountryCode"
```

---

## Phase 3 — Auth (OAuth2TokenManager)

### Task 7: OAuth2Token value object

**Files:**
- Create: `src/smobilpay/auth/oauth2.py` (initial — token value object only; manager added in Task 8)
- Create: `tests/unit/test_oauth2_token.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_oauth2_token.py
from datetime import datetime, timedelta, timezone

import pytest

from smobilpay.auth.oauth2 import OAuth2Token


@pytest.mark.unit
class TestOAuth2Token:
    def test_is_expired_when_now_past_expires_at(self):
        past = datetime.now(timezone.utc) - timedelta(seconds=1)
        tok = OAuth2Token(access_token="t", token_type="Bearer", expires_at=past)
        assert tok.is_expired(now=datetime.now(timezone.utc), skew_seconds=0)

    def test_is_not_expired_when_well_within_window(self):
        future = datetime.now(timezone.utc) + timedelta(hours=1)
        tok = OAuth2Token(access_token="t", token_type="Bearer", expires_at=future)
        assert not tok.is_expired(now=datetime.now(timezone.utc), skew_seconds=30)

    def test_skew_treats_near_expiry_as_expired(self):
        now = datetime.now(timezone.utc)
        almost = now + timedelta(seconds=10)
        tok = OAuth2Token(access_token="t", token_type="Bearer", expires_at=almost)
        assert tok.is_expired(now=now, skew_seconds=30)

    def test_is_frozen(self):
        future = datetime.now(timezone.utc) + timedelta(hours=1)
        tok = OAuth2Token(access_token="t", token_type="Bearer", expires_at=future)
        with pytest.raises(Exception):
            tok.access_token = "other"  # type: ignore[misc]
```

- [ ] **Step 2: Run and confirm failure**

```bash
pytest tests/unit/test_oauth2_token.py -v
```

- [ ] **Step 3: Write the implementation**

```python
# src/smobilpay/auth/oauth2.py
"""OAuth2 client_credentials token manager for the Smobilpay partner API.

Mints, caches, and refreshes tokens via POST /oauth/token. Mirrors the
Java client's OAuth2TokenManager so smoke-test scenarios behave
identically across languages.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class OAuth2Token(BaseModel):
    """Cached OAuth2 access token. Immutable value object."""

    model_config = ConfigDict(frozen=True)

    access_token: str
    token_type: str
    expires_at: datetime

    def is_expired(self, now: datetime, skew_seconds: float) -> bool:
        """True when `now + skew >= expires_at`."""
        return (self.expires_at - now).total_seconds() <= skew_seconds


# OAuth2TokenManager is added in Task 8.
```

- [ ] **Step 4: Run tests**

```bash
pytest tests/unit/test_oauth2_token.py -v
```

Expected: 4 passed.

- [ ] **Step 5: Commit**

```bash
git add src/smobilpay/auth/oauth2.py tests/unit/test_oauth2_token.py
git commit -m "feat(auth): OAuth2Token value object with skew-aware expiry"
```

---

### Task 8: OAuth2TokenManager — mint, cache, refresh

**Files:**
- Modify: `src/smobilpay/auth/oauth2.py` (append `OAuth2TokenManager`)
- Create: `tests/unit/test_oauth2_token_manager.py`

- [ ] **Step 1: Write the failing tests**

```python
# tests/unit/test_oauth2_token_manager.py
from datetime import datetime, timedelta, timezone

import httpx
import pytest
import respx

from smobilpay.auth.oauth2 import OAuth2TokenManager
from smobilpay.config import SmobilpayConfig
from smobilpay.exceptions import SmobilpayAuthError


@pytest.fixture
def cfg():
    return SmobilpayConfig(
        base_url="https://api.example.invalid",
        public_key="pub",
        secret_key="sec",
        token_refresh_skew_seconds=30.0,
    )


@pytest.fixture
def client():
    return httpx.Client()


def _mint_response(access_token: str = "abc.def.ghi", expires_in: int = 3600) -> httpx.Response:
    return httpx.Response(
        200,
        json={"access_token": access_token, "token_type": "Bearer", "expires_in": expires_in},
    )


@pytest.mark.unit
class TestMint:
    def test_mints_token_with_basic_auth_and_form_body(self, cfg, client):
        mgr = OAuth2TokenManager(cfg, client)
        with respx.mock(base_url="https://api.example.invalid") as mock:
            route = mock.post("/oauth/token").mock(return_value=_mint_response())
            token = mgr.access_token()
            assert token == "abc.def.ghi"
            req = route.calls.last.request
            assert req.headers["Authorization"].startswith("Basic ")
            assert req.headers["Content-Type"] == "application/x-www-form-urlencoded"
            assert req.read() == b"grant_type=client_credentials"

    def test_caches_token_for_subsequent_calls(self, cfg, client):
        mgr = OAuth2TokenManager(cfg, client)
        with respx.mock(base_url="https://api.example.invalid") as mock:
            route = mock.post("/oauth/token").mock(return_value=_mint_response())
            mgr.access_token()
            mgr.access_token()
            assert route.call_count == 1

    def test_refresh_forces_new_mint(self, cfg, client):
        mgr = OAuth2TokenManager(cfg, client)
        with respx.mock(base_url="https://api.example.invalid") as mock:
            route = mock.post("/oauth/token").mock(
                side_effect=[_mint_response("first", 3600), _mint_response("second", 3600)]
            )
            assert mgr.access_token() == "first"
            assert mgr.refresh() == "second"
            assert mgr.access_token() == "second"
            assert route.call_count == 2

    def test_re_mints_when_token_within_skew_window(self, cfg, client):
        # Manager uses an injectable now(). Token expires in 10s, skew is 30s ->
        # the cached token is treated as already expired and a fresh mint happens.
        times = iter(
            [
                datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
                datetime(2026, 1, 1, 12, 0, 5, tzinfo=timezone.utc),
            ]
        )
        mgr = OAuth2TokenManager(cfg, client, now=lambda: next(times))
        with respx.mock(base_url="https://api.example.invalid") as mock:
            route = mock.post("/oauth/token").mock(
                side_effect=[_mint_response("first", 10), _mint_response("second", 3600)]
            )
            assert mgr.access_token() == "first"
            assert mgr.access_token() == "second"
            assert route.call_count == 2


@pytest.mark.unit
class TestErrorHandling:
    def test_401_invalid_client_raises_auth_error(self, cfg, client):
        mgr = OAuth2TokenManager(cfg, client)
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(
                return_value=httpx.Response(401, json={"error": "invalid_client"})
            )
            with pytest.raises(SmobilpayAuthError) as exc:
                mgr.access_token()
            assert exc.value.http_status == 401
            assert exc.value.oauth_error == "invalid_client"

    def test_400_unsupported_grant_type_raises_auth_error(self, cfg, client):
        mgr = OAuth2TokenManager(cfg, client)
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(
                return_value=httpx.Response(400, json={"error": "unsupported_grant_type"})
            )
            with pytest.raises(SmobilpayAuthError) as exc:
                mgr.access_token()
            assert exc.value.oauth_error == "unsupported_grant_type"

    def test_network_error_raises_auth_error_with_status_zero(self, cfg, client):
        mgr = OAuth2TokenManager(cfg, client)
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(side_effect=httpx.ConnectError("nope"))
            with pytest.raises(SmobilpayAuthError) as exc:
                mgr.access_token()
            assert exc.value.http_status == 0
            assert exc.value.oauth_error is None

    def test_malformed_json_raises_auth_error(self, cfg, client):
        mgr = OAuth2TokenManager(cfg, client)
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(
                return_value=httpx.Response(200, content=b"not json")
            )
            with pytest.raises(SmobilpayAuthError):
                mgr.access_token()

    def test_missing_access_token_field_raises(self, cfg, client):
        mgr = OAuth2TokenManager(cfg, client)
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(
                return_value=httpx.Response(200, json={"token_type": "Bearer", "expires_in": 3600})
            )
            with pytest.raises(SmobilpayAuthError):
                mgr.access_token()


@pytest.mark.unit
class TestInvalidate:
    def test_invalidate_drops_cached_token(self, cfg, client):
        mgr = OAuth2TokenManager(cfg, client)
        with respx.mock(base_url="https://api.example.invalid") as mock:
            route = mock.post("/oauth/token").mock(
                side_effect=[_mint_response("first"), _mint_response("second")]
            )
            mgr.access_token()
            mgr.invalidate()
            mgr.access_token()
            assert route.call_count == 2
```

- [ ] **Step 2: Run and confirm failure**

```bash
pytest tests/unit/test_oauth2_token_manager.py -v
```

Expected: ImportError on `OAuth2TokenManager`.

- [ ] **Step 3: Append `OAuth2TokenManager` to `src/smobilpay/auth/oauth2.py`**

Replace the placeholder comment `# OAuth2TokenManager is added in Task 8.` with:

```python
import base64
import threading
from datetime import datetime, timedelta, timezone
from typing import Callable

import httpx

from smobilpay.config import SmobilpayConfig
from smobilpay.exceptions import SmobilpayAuthError


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class OAuth2TokenManager:
    """Mints, caches, and refreshes OAuth2 access tokens.

    - `access_token()` returns a cached token, minting if absent or within
      `config.token_refresh_skew_seconds` of expiry.
    - `refresh()` unconditionally mints a fresh token (used by the smoke-test
      "token refresh" scenario).
    - `invalidate()` drops the cached token (used by HttpTransport when a /v2/*
      call returns 401 — the next access_token() call mints fresh).

    Thread-safe via an internal Lock. The token cache is shared across the
    process; concurrent callers observe a single in-flight mint.
    """

    _TOKEN_PATH = "/oauth/token"
    _GRANT_BODY = "grant_type=client_credentials"

    def __init__(
        self,
        config: SmobilpayConfig,
        http_client: httpx.Client,
        *,
        now: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._config = config
        self._client = http_client
        self._now = now
        self._lock = threading.Lock()
        self._cached: Optional[OAuth2Token] = None

    @property
    def cached_token(self) -> Optional[OAuth2Token]:
        return self._cached

    def access_token(self) -> str:
        snapshot = self._cached
        if snapshot is not None and not snapshot.is_expired(
            self._now(), self._config.token_refresh_skew_seconds
        ):
            return snapshot.access_token
        return self._mint_and_cache()

    def refresh(self) -> str:
        with self._lock:
            minted = self._mint(self._now())
            self._cached = minted
            return minted.access_token

    def invalidate(self) -> None:
        with self._lock:
            self._cached = None

    # --- internals --------------------------------------------------------

    def _mint_and_cache(self) -> str:
        with self._lock:
            snapshot = self._cached
            if snapshot is not None and not snapshot.is_expired(
                self._now(), self._config.token_refresh_skew_seconds
            ):
                return snapshot.access_token
            minted = self._mint(self._now())
            self._cached = minted
            return minted.access_token

    def _mint(self, issued_at: datetime) -> "OAuth2Token":
        url = f"{self._config.base_url}{self._TOKEN_PATH}"
        creds = f"{self._config.public_key}:{self._config.secret_key}".encode("utf-8")
        basic = base64.b64encode(creds).decode("ascii")
        headers = {
            "Authorization": f"Basic {basic}",
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json",
        }
        try:
            resp = self._client.post(
                url,
                headers=headers,
                content=self._GRANT_BODY,
                timeout=self._config.request_timeout_seconds,
            )
        except httpx.HTTPError as exc:
            raise SmobilpayAuthError(0, None, f"failed to call /oauth/token: {exc}") from exc

        if not 200 <= resp.status_code < 300:
            oauth_error = self._try_read_oauth_error(resp)
            raise SmobilpayAuthError(
                resp.status_code,
                oauth_error,
                f"OAuth token mint failed (HTTP {resp.status_code})"
                + (f", error={oauth_error}" if oauth_error else "")
                + (f": {resp.text}" if resp.text else ""),
            )

        try:
            payload = resp.json()
        except ValueError as exc:
            raise SmobilpayAuthError(
                resp.status_code, None, f"OAuth token response was not JSON: {exc}"
            ) from exc

        access_token = payload.get("access_token")
        expires_in = payload.get("expires_in")
        if not isinstance(access_token, str) or not access_token:
            raise SmobilpayAuthError(
                resp.status_code, None, "OAuth token response missing 'access_token'"
            )
        if not isinstance(expires_in, int):
            raise SmobilpayAuthError(
                resp.status_code, None, "OAuth token response missing or invalid 'expires_in'"
            )

        token_type = payload.get("token_type", "Bearer")
        expires_at = issued_at + timedelta(seconds=expires_in)
        return OAuth2Token(access_token=access_token, token_type=token_type, expires_at=expires_at)

    @staticmethod
    def _try_read_oauth_error(resp: httpx.Response) -> Optional[str]:
        try:
            payload = resp.json()
        except ValueError:
            return None
        err = payload.get("error") if isinstance(payload, dict) else None
        return err if isinstance(err, str) else None
```

Also: at the top of the file, add `from typing import Optional` to the existing imports (or merge with the typing import already present).

- [ ] **Step 4: Run tests**

```bash
pytest tests/unit/test_oauth2_token_manager.py tests/unit/test_oauth2_token.py -v
```

Expected: all green.

- [ ] **Step 5: Type-check**

```bash
mypy --strict src/smobilpay
```

Expected: no errors.

- [ ] **Step 6: Commit**

```bash
git add src/smobilpay/auth/oauth2.py tests/unit/test_oauth2_token_manager.py
git commit -m "feat(auth): OAuth2TokenManager with cache, skew refresh, invalidate, thread safety"
```

---

## Phase 4 — HTTP transport

### Task 9: HttpTransport — bearer attach, version header, 401 retry, error envelope

**Files:**
- Create: `src/smobilpay/http/transport.py`
- Create: `tests/unit/test_transport.py`
- Create: `tests/fixtures/ping_response.json`

- [ ] **Step 1: Write the canned response fixture**

```json
{
  "time": "2026-05-27T12:00:00Z",
  "version": "3.2.0",
  "nonce": "abc-123",
  "key": "PARTNER_PUBLIC_KEY"
}
```

- [ ] **Step 2: Write the failing tests**

```python
# tests/unit/test_transport.py
import httpx
import pytest
import respx
from pydantic import BaseModel, ConfigDict, Field

from smobilpay.auth.oauth2 import OAuth2TokenManager
from smobilpay.config import SmobilpayConfig
from smobilpay.exceptions import SmobilpayApiError, SmobilpayAuthError, SmobilpayError
from smobilpay.http.transport import HttpTransport


class _Ping(BaseModel):
    model_config = ConfigDict(frozen=True, populate_by_name=True, extra="ignore")

    time: str
    version: str
    nonce: str
    key: str


@pytest.fixture
def cfg():
    return SmobilpayConfig(
        base_url="https://api.example.invalid",
        public_key="pub",
        secret_key="sec",
    )


@pytest.fixture
def transport(cfg):
    client = httpx.Client()
    mgr = OAuth2TokenManager(cfg, client)
    return HttpTransport(cfg, client, mgr)


def _ok_token() -> httpx.Response:
    return httpx.Response(
        200, json={"access_token": "BEARER", "token_type": "Bearer", "expires_in": 3600}
    )


@pytest.mark.unit
class TestHeaders:
    def test_attaches_bearer_and_x_api_version(self, transport, load_fixture):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            ping_route = mock.get("/v2/ping").mock(
                return_value=httpx.Response(200, json=load_fixture("ping_response"))
            )
            pong = transport.request("GET", "/v2/ping", response_model=_Ping)
            assert pong is not None and pong.version == "3.2.0"
            req = ping_route.calls.last.request
            assert req.headers["Authorization"] == "Bearer BEARER"
            assert req.headers["x-api-version"] == "3.0.0"
            assert req.headers["Accept"] == "application/json"

    def test_content_type_only_set_when_body_present(self, transport, load_fixture):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            route = mock.get("/v2/ping").mock(
                return_value=httpx.Response(200, json=load_fixture("ping_response"))
            )
            transport.request("GET", "/v2/ping", response_model=_Ping)
            assert "Content-Type" not in route.calls.last.request.headers

    def test_post_with_body_sets_json_content_type(self, transport):
        class _Body(BaseModel):
            amount: int
            pay_item_id: str = Field(alias="payItemId")

        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            route = mock.post("/v2/quotestd").mock(
                return_value=httpx.Response(200, json={"quoteId": "Q1"})
            )
            transport.request("POST", "/v2/quotestd", body=_Body(amount=500, payItemId="P1"))
            assert route.calls.last.request.headers["Content-Type"] == "application/json"
            assert b'"payItemId":"P1"' in route.calls.last.request.read().replace(b" ", b"")


@pytest.mark.unit
class TestQueryParams:
    def test_query_params_attached(self, transport):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            route = mock.get("/v2/product").mock(return_value=httpx.Response(200, json=[]))
            transport.request("GET", "/v2/product", query={"serviceid": 90006})
            assert route.calls.last.request.url.params["serviceid"] == "90006"

    def test_none_query_values_are_dropped(self, transport):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            route = mock.get("/v2/subscription").mock(return_value=httpx.Response(200, json=[]))
            transport.request(
                "GET",
                "/v2/subscription",
                query={"merchant": "X", "serviceid": 1, "serviceNumber": None, "customerNumber": "C"},
            )
            params = route.calls.last.request.url.params
            assert "serviceNumber" not in params
            assert params["customerNumber"] == "C"


@pytest.mark.unit
class TestRetryOn401:
    def test_401_invalidates_token_and_retries_once(self, transport, load_fixture):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(
                side_effect=[
                    _ok_token(),
                    httpx.Response(
                        200,
                        json={"access_token": "BEARER2", "token_type": "Bearer", "expires_in": 3600},
                    ),
                ]
            )
            ping = mock.get("/v2/ping").mock(
                side_effect=[
                    httpx.Response(401, json={"respCode": 40101, "devMsg": "expired"}),
                    httpx.Response(200, json=load_fixture("ping_response")),
                ]
            )
            pong = transport.request("GET", "/v2/ping", response_model=_Ping)
            assert pong is not None
            assert ping.call_count == 2
            assert ping.calls[1].request.headers["Authorization"] == "Bearer BEARER2"

    def test_persistent_401_raises_auth_error(self, transport):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            mock.get("/v2/ping").mock(
                return_value=httpx.Response(401, json={"error": "invalid_token"})
            )
            with pytest.raises(SmobilpayAuthError) as exc:
                transport.request("GET", "/v2/ping", response_model=_Ping)
            assert exc.value.http_status == 401


@pytest.mark.unit
class TestErrorEnvelope:
    def test_4xx_parses_error_envelope(self, transport):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            mock.get("/v2/voucher").mock(
                return_value=httpx.Response(
                    400,
                    json={"respCode": 41004, "devMsg": "Service is not a VOUCHER", "usrMsg": "n/a"},
                )
            )
            with pytest.raises(SmobilpayApiError) as exc:
                transport.request("GET", "/v2/voucher", query={"serviceid": 99})
            assert exc.value.http_status == 400
            assert exc.value.error is not None
            assert exc.value.error.resp_code == 41004

    def test_4xx_with_unparseable_body_carries_raw(self, transport):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            mock.get("/v2/ping").mock(return_value=httpx.Response(500, content=b"<html>500</html>"))
            with pytest.raises(SmobilpayApiError) as exc:
                transport.request("GET", "/v2/ping", response_model=_Ping)
            assert exc.value.error is None
            assert exc.value.body == "<html>500</html>"


@pytest.mark.unit
class TestResponseParsing:
    def test_2xx_with_model_returns_parsed(self, transport, load_fixture):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            mock.get("/v2/ping").mock(
                return_value=httpx.Response(200, json=load_fixture("ping_response"))
            )
            pong = transport.request("GET", "/v2/ping", response_model=_Ping)
            assert pong is not None
            assert pong.nonce == "abc-123"

    def test_2xx_without_model_returns_none(self, transport):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            mock.get("/v2/ping").mock(return_value=httpx.Response(204))
            assert transport.request("GET", "/v2/ping") is None

    def test_invalid_json_raises_smobilpay_error(self, transport):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            mock.get("/v2/ping").mock(return_value=httpx.Response(200, content=b"not json"))
            with pytest.raises(SmobilpayError):
                transport.request("GET", "/v2/ping", response_model=_Ping)
```

- [ ] **Step 3: Run and confirm failure**

```bash
pytest tests/unit/test_transport.py -v
```

Expected: ImportError on `smobilpay.http.transport`.

- [ ] **Step 4: Write the implementation**

```python
# src/smobilpay/http/transport.py
"""Single HTTP transport layer used by every API group.

Owns: bearer attach via the OAuth2TokenManager, x-api-version header,
JSON body serialisation, 2xx -> pydantic response parsing, 401 retry-once,
and `{respCode,devMsg,usrMsg,link}` error envelope parsing.

API methods are one-liners on top of `HttpTransport.request`.
"""
from __future__ import annotations

import json
from typing import Any, Mapping, Optional, Type, TypeVar, Union

import httpx
from pydantic import BaseModel, ValidationError

from smobilpay.auth.oauth2 import OAuth2TokenManager
from smobilpay.config import SmobilpayConfig
from smobilpay.exceptions import SmobilpayApiError, SmobilpayAuthError, SmobilpayError
from smobilpay.models.common import ApiError

T = TypeVar("T", bound=BaseModel)


class HttpTransport:
    """Wraps a single `httpx.Client` and an `OAuth2TokenManager`."""

    def __init__(
        self,
        config: SmobilpayConfig,
        http_client: httpx.Client,
        token_manager: OAuth2TokenManager,
    ) -> None:
        self._config = config
        self._client = http_client
        self._tokens = token_manager

    def request(
        self,
        method: str,
        path: str,
        *,
        query: Optional[Mapping[str, Any]] = None,
        body: Union[BaseModel, Mapping[str, Any], None] = None,
        response_model: Optional[Type[T]] = None,
    ) -> Optional[Union[T, list[T]]]:
        """Issue a request and return the parsed body.

        - For an array-typed `response_model`, pass the *element* type and the
          caller wraps as needed: this method returns `list[T]` if the
          response is a JSON array, else `T`, else `None` (for 2xx with no
          model).
        """
        url = f"{self._config.base_url}{path}"
        clean_query = (
            {k: v for k, v in query.items() if v is not None} if query is not None else None
        )
        raw_body, content_type = self._serialize_body(body)

        resp = self._send(method, url, clean_query, raw_body, content_type)
        if resp.status_code == 401:
            self._tokens.invalidate()
            resp = self._send(method, url, clean_query, raw_body, content_type)
            if resp.status_code == 401:
                raise SmobilpayAuthError(
                    401,
                    self._try_read_oauth_error(resp),
                    f"Authentication rejected after token refresh: {resp.text}",
                )

        if not 200 <= resp.status_code < 300:
            self._raise_api_error(resp)

        return self._parse_2xx(resp, response_model)

    # --- internals --------------------------------------------------------

    def _send(
        self,
        method: str,
        url: str,
        query: Optional[Mapping[str, Any]],
        body: Optional[bytes],
        content_type: Optional[str],
    ) -> httpx.Response:
        headers: dict[str, str] = {
            "Authorization": f"Bearer {self._tokens.access_token()}",
            "x-api-version": self._config.api_version,
            "Accept": "application/json",
        }
        if content_type is not None:
            headers["Content-Type"] = content_type

        try:
            return self._client.request(
                method,
                url,
                params=query,
                content=body,
                headers=headers,
                timeout=self._config.request_timeout_seconds,
            )
        except httpx.HTTPError as exc:
            raise SmobilpayError(f"HTTP transport failure on {method} {url}: {exc}") from exc

    @staticmethod
    def _serialize_body(
        body: Union[BaseModel, Mapping[str, Any], None],
    ) -> tuple[Optional[bytes], Optional[str]]:
        if body is None:
            return None, None
        if isinstance(body, BaseModel):
            return body.model_dump_json(by_alias=True).encode("utf-8"), "application/json"
        return json.dumps(body).encode("utf-8"), "application/json"

    def _raise_api_error(self, resp: httpx.Response) -> None:
        parsed: Optional[ApiError] = None
        try:
            parsed = ApiError.model_validate_json(resp.content)
        except (ValueError, ValidationError):
            parsed = None
        raise SmobilpayApiError(resp.status_code, parsed, resp.text)

    def _parse_2xx(
        self, resp: httpx.Response, response_model: Optional[Type[T]]
    ) -> Optional[Union[T, list[T]]]:
        if response_model is None:
            return None
        try:
            payload = resp.json()
        except ValueError as exc:
            raise SmobilpayError(f"response was not JSON: {exc}") from exc

        try:
            if isinstance(payload, list):
                return [response_model.model_validate(item) for item in payload]
            return response_model.model_validate(payload)
        except ValidationError as exc:
            raise SmobilpayError(f"response did not match {response_model.__name__}: {exc}") from exc

    @staticmethod
    def _try_read_oauth_error(resp: httpx.Response) -> Optional[str]:
        try:
            payload = resp.json()
        except ValueError:
            return None
        if isinstance(payload, dict):
            err = payload.get("error")
            if isinstance(err, str):
                return err
        return None
```

- [ ] **Step 5: Run tests**

```bash
pytest tests/unit/test_transport.py -v
```

Expected: all green.

- [ ] **Step 6: Type-check**

```bash
mypy --strict src/smobilpay
```

Expected: no errors.

- [ ] **Step 7: Commit**

```bash
git add src/smobilpay/http/transport.py tests/unit/test_transport.py tests/fixtures/ping_response.json
git commit -m "feat(http): HttpTransport with bearer attach, 401 retry, error envelope"
```

---

## Phase 5 — Domain models

> **Pattern repeated in every model task:**
>
> 1. Write fixture JSON under `tests/fixtures/` (response shape from the partner spec's `examples` block or the Java client's tests).
> 2. Write failing test asserting alias round-trip, required fields, and frozen-ness.
> 3. Run, observe failure.
> 4. Write pydantic model with `ConfigDict(frozen=True, populate_by_name=True, extra="ignore")` and `Field(alias="wireName")`.
> 5. Run, observe green.
> 6. Commit.
>
> Every model uses **`snake_case`** Python attributes and aliases to the wire field names exactly as defined in `docs/partner-spec/s3p_3.2.0_openapi_specs_partner.yml`.

### Task 10: Ping + Account models

**Files:**
- Create: `src/smobilpay/models/ping.py`
- Create: `src/smobilpay/models/account.py`
- Create: `tests/unit/test_ping_account_models.py`
- Create: `tests/fixtures/account_response.json`
- Modify: `src/smobilpay/models/__init__.py` to re-export

- [ ] **Step 1: Write the fixture for Account**

```json
{
  "balance": 12345.67,
  "currency": "XAF",
  "key": "PARTNER_PUBLIC_KEY",
  "agentId": "AG-001",
  "agentName": "Test Agent",
  "agentAddress": "Yaoundé",
  "agentPhonenumber": "237699999999",
  "companyName": "Maviance",
  "companyAddress": "Douala",
  "companyPhonenumber": "237677777777",
  "limitMax": 1000000.0,
  "limitRemaining": 750000.0
}
```

`tests/fixtures/ping_response.json` already exists from Task 9.

- [ ] **Step 2: Write the failing test**

```python
# tests/unit/test_ping_account_models.py
import pytest

from smobilpay.models import Account, Ping


@pytest.mark.unit
class TestPing:
    def test_parses_required_fields(self, load_fixture):
        p = Ping.model_validate(load_fixture("ping_response"))
        assert p.time == "2026-05-27T12:00:00Z"
        assert p.version == "3.2.0"
        assert p.nonce == "abc-123"
        assert p.key == "PARTNER_PUBLIC_KEY"

    def test_is_frozen(self):
        p = Ping(time="t", version="v", nonce="n", key="k")
        with pytest.raises(Exception):
            p.time = "x"  # type: ignore[misc]


@pytest.mark.unit
class TestAccount:
    def test_parses_wire_aliases(self, load_fixture):
        a = Account.model_validate(load_fixture("account_response"))
        assert a.balance == 12345.67
        assert a.currency == "XAF"
        assert a.agent_id == "AG-001"
        assert a.agent_name == "Test Agent"
        assert a.agent_phonenumber == "237699999999"
        assert a.company_name == "Maviance"
        assert a.limit_max == 1000000.0
        assert a.limit_remaining == 750000.0
```

- [ ] **Step 3: Run and confirm failure**

```bash
pytest tests/unit/test_ping_account_models.py -v
```

Expected: ImportError on `smobilpay.models`.

- [ ] **Step 4: Write `src/smobilpay/models/ping.py`**

```python
"""Ping — authenticated round-trip probe response."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class Ping(BaseModel):
    model_config = ConfigDict(frozen=True, populate_by_name=True, extra="ignore")

    time: str
    version: str
    nonce: str
    key: str
```

- [ ] **Step 5: Write `src/smobilpay/models/account.py`**

```python
"""Account — agent profile, balance, daily collection limits."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from smobilpay.models.common import CurrencyCode


class Account(BaseModel):
    model_config = ConfigDict(frozen=True, populate_by_name=True, extra="ignore")

    balance: float
    currency: CurrencyCode
    key: str
    agent_id: str = Field(alias="agentId")
    agent_name: str = Field(alias="agentName")
    agent_address: str = Field(alias="agentAddress")
    agent_phonenumber: str = Field(alias="agentPhonenumber")
    company_name: str = Field(alias="companyName")
    company_address: str = Field(alias="companyAddress")
    company_phonenumber: str = Field(alias="companyPhonenumber")
    limit_max: float = Field(alias="limitMax")
    limit_remaining: float = Field(alias="limitRemaining")
```

- [ ] **Step 6: Wire re-exports in `src/smobilpay/models/__init__.py`**

```python
"""Re-exports for the smobilpay.models namespace."""
from smobilpay.models.account import Account
from smobilpay.models.common import ApiError, CountryCode, CurrencyCode, I18nText, pick_localized
from smobilpay.models.ping import Ping

__all__ = [
    "Account",
    "ApiError",
    "CountryCode",
    "CurrencyCode",
    "I18nText",
    "Ping",
    "pick_localized",
]
```

- [ ] **Step 7: Run tests**

```bash
pytest tests/unit/test_ping_account_models.py tests/unit/test_common_models.py -v
```

Expected: all green.

- [ ] **Step 8: Commit**

```bash
git add src/smobilpay/models/ping.py src/smobilpay/models/account.py \
        src/smobilpay/models/__init__.py tests/unit/test_ping_account_models.py \
        tests/fixtures/account_response.json
git commit -m "feat(models): Ping and Account"
```

---

### Task 11: Merchant + Service models (with enums)

**Files:**
- Create: `src/smobilpay/models/merchant.py`
- Create: `src/smobilpay/models/service.py`
- Create: `tests/unit/test_merchant_service_models.py`
- Create: `tests/fixtures/merchant_response.json`
- Create: `tests/fixtures/service_response.json`
- Modify: `src/smobilpay/models/__init__.py`

- [ ] **Step 1: Write fixtures**

`tests/fixtures/merchant_response.json`:

```json
{
  "merchant": "ENEO",
  "name": "ENEO Cameroon",
  "description": "National electricity utility",
  "country": "CMR",
  "status": "Active",
  "logo": "https://cdn.smobilpay.invalid/logos/eneo.png",
  "logoHash": "deadbeef12345678"
}
```

`tests/fixtures/service_response.json`:

```json
{
  "serviceid": 10039,
  "merchant": "ENEO",
  "title": "ENEO Postpaid Bill",
  "description": "Pay your postpaid electricity bill",
  "category": "ELECTRICITY",
  "country": "CMR",
  "localCur": "XAF",
  "type": "SEARCHABLE_BILL",
  "status": "Active",
  "isReqCustomerName": false,
  "isReqCustomerAddress": false,
  "isReqCustomerNumber": false,
  "isReqServiceNumber": true,
  "isVerifiable": true,
  "labelServiceNumber": [
    {"language": "en", "localText": "Contract number"},
    {"language": "fr", "localText": "Numéro de contrat"}
  ],
  "denomination": 50
}
```

- [ ] **Step 2: Write the failing test**

```python
# tests/unit/test_merchant_service_models.py
import pytest

from smobilpay.models import (
    Merchant,
    MerchantStatus,
    Service,
    ServiceStatus,
    ServiceType,
    pick_localized,
)


@pytest.mark.unit
class TestMerchant:
    def test_parses(self, load_fixture):
        m = Merchant.model_validate(load_fixture("merchant_response"))
        assert m.merchant == "ENEO"
        assert m.country == "CMR"
        assert m.status is MerchantStatus.ACTIVE
        assert m.logo_hash == "deadbeef12345678"

    def test_optional_logo_can_be_absent(self):
        m = Merchant.model_validate(
            {
                "merchant": "X",
                "name": "X",
                "description": "x",
                "country": "CMR",
                "status": "Inactive",
            }
        )
        assert m.logo is None
        assert m.status is MerchantStatus.INACTIVE


@pytest.mark.unit
class TestService:
    def test_parses(self, load_fixture):
        s = Service.model_validate(load_fixture("service_response"))
        assert s.serviceid == 10039
        assert s.type is ServiceType.SEARCHABLE_BILL
        assert s.status is ServiceStatus.ACTIVE
        assert s.is_req_service_number is True
        assert s.is_verifiable is True
        assert s.denomination == 50
        assert pick_localized(s.label_service_number or [], "fr") == "Numéro de contrat"

    def test_unknown_type_rejected(self):
        with pytest.raises(Exception):
            Service.model_validate(
                {
                    "serviceid": 1,
                    "merchant": "X",
                    "title": "t",
                    "description": "d",
                    "category": "C",
                    "country": "CMR",
                    "localCur": "XAF",
                    "type": "NEW_THING_NOT_IN_ENUM",
                    "status": "Active",
                    "isReqCustomerName": False,
                    "isReqCustomerAddress": False,
                    "isReqCustomerNumber": False,
                    "isReqServiceNumber": False,
                    "isVerifiable": False,
                }
            )
```

- [ ] **Step 3: Write `src/smobilpay/models/merchant.py`**

```python
"""Merchant model + status enum."""
from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from smobilpay.models.common import CountryCode


class MerchantStatus(str, Enum):
    ACTIVE = "Active"
    INACTIVE = "Inactive"


class Merchant(BaseModel):
    model_config = ConfigDict(frozen=True, populate_by_name=True, extra="ignore")

    merchant: str
    name: str
    description: str
    country: CountryCode
    status: MerchantStatus
    category: Optional[str] = None  # deprecated per spec
    logo: Optional[str] = None
    logo_hash: Optional[str] = Field(default=None, alias="logoHash")
```

- [ ] **Step 4: Write `src/smobilpay/models/service.py`**

```python
"""Service model + ServiceType + ServiceStatus enums."""
from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from smobilpay.models.common import CountryCode, CurrencyCode, I18nText


class ServiceStatus(str, Enum):
    ACTIVE = "Active"
    INACTIVE = "Inactive"


class ServiceType(str, Enum):
    SEARCHABLE_BILL = "SEARCHABLE_BILL"
    NON_SEARCHABLE_BILL = "NON_SEARCHABLE_BILL"
    PRODUCT = "PRODUCT"
    TOPUP = "TOPUP"
    SUBSCRIPTION = "SUBSCRIPTION"
    CASHIN = "CASHIN"
    CASHOUT = "CASHOUT"
    VOUCHER = "VOUCHER"


class Service(BaseModel):
    model_config = ConfigDict(frozen=True, populate_by_name=True, extra="ignore")

    serviceid: int
    merchant: str
    title: str
    description: str
    category: str
    country: CountryCode
    local_cur: CurrencyCode = Field(alias="localCur")
    type: ServiceType
    status: ServiceStatus
    is_req_customer_name: bool = Field(alias="isReqCustomerName")
    is_req_customer_address: bool = Field(alias="isReqCustomerAddress")
    is_req_customer_number: bool = Field(alias="isReqCustomerNumber")
    is_req_service_number: bool = Field(alias="isReqServiceNumber")
    is_verifiable: bool = Field(alias="isVerifiable")
    label_customer_number: Optional[list[I18nText]] = Field(default=None, alias="labelCustomerNumber")
    label_service_number: Optional[list[I18nText]] = Field(default=None, alias="labelServiceNumber")
    validation_mask: Optional[str] = Field(default=None, alias="validationMask")
    hint: Optional[list[I18nText]] = None
    denomination: Optional[int] = None
```

- [ ] **Step 5: Update `src/smobilpay/models/__init__.py` re-exports**

Append the new types and merge into `__all__`:

```python
from smobilpay.models.merchant import Merchant, MerchantStatus
from smobilpay.models.service import Service, ServiceStatus, ServiceType
```

- [ ] **Step 6: Run tests**

```bash
pytest tests/unit/test_merchant_service_models.py -v
```

Expected: all green.

- [ ] **Step 7: Commit**

```bash
git add src/smobilpay/models/merchant.py src/smobilpay/models/service.py \
        src/smobilpay/models/__init__.py tests/unit/test_merchant_service_models.py \
        tests/fixtures/merchant_response.json tests/fixtures/service_response.json
git commit -m "feat(models): Merchant, Service, MerchantStatus, ServiceStatus, ServiceType"
```

---

### Task 12: PaymentItem family — Product, Voucher, Topup, Cashin, Cashout

**Files:**
- Create: `src/smobilpay/models/payment_item.py`
- Create: `tests/unit/test_payment_item_models.py`
- Create: `tests/fixtures/cashout_response.json`
- Modify: `src/smobilpay/models/__init__.py`

The partner spec defines a `PaymentItemBase` schema, and `Product`/`Voucher`/`Topup`/`Cashin`/`Cashout` all `allOf`-extend it with no additional fields. We model the base once and alias the five types; `Bill` and `Subscription` add fields and live in Task 13.

- [ ] **Step 1: Write `tests/fixtures/cashout_response.json`**

```json
{
  "serviceid": 20053,
  "merchant": "CMMTNMOMO",
  "payItemId": "PI-20053-CMMTN-cashout",
  "payItemDescr": "MTN MoMo cash-out",
  "amountType": "CUSTOM",
  "localCur": "XAF",
  "name": "MTN MoMo cash-out",
  "description": "Customer initiates cash-out at agent counter",
  "amountLocalCur": null
}
```

- [ ] **Step 2: Write the failing test**

```python
# tests/unit/test_payment_item_models.py
import pytest

from smobilpay.models import (
    AmountType,
    Cashin,
    Cashout,
    PaymentItem,
    Product,
    Topup,
    Voucher,
)


@pytest.mark.unit
class TestPaymentItemBase:
    def test_cashout_parses(self, load_fixture):
        c = Cashout.model_validate(load_fixture("cashout_response"))
        assert c.serviceid == 20053
        assert c.pay_item_id == "PI-20053-CMMTN-cashout"
        assert c.amount_type is AmountType.CUSTOM
        assert c.local_cur == "XAF"
        assert c.amount_local_cur is None

    @pytest.mark.parametrize("cls", [Product, Voucher, Topup, Cashin, Cashout])
    def test_all_share_base_shape(self, load_fixture, cls):
        item = cls.model_validate(load_fixture("cashout_response"))
        assert item.pay_item_id == "PI-20053-CMMTN-cashout"

    def test_satisfies_payment_item_protocol(self, load_fixture):
        item = Cashout.model_validate(load_fixture("cashout_response"))
        # Type-check shim — Protocol membership is structural in Python.
        def use(_p: PaymentItem) -> str:
            return _p.pay_item_id

        assert use(item) == "PI-20053-CMMTN-cashout"


@pytest.mark.unit
class TestAmountType:
    @pytest.mark.parametrize("v", ["FIXED", "CUSTOM", "PARTIAL", "OVERPAY"])
    def test_accepts_all_values(self, v):
        assert AmountType(v).value == v
```

- [ ] **Step 3: Write `src/smobilpay/models/payment_item.py`**

```python
"""Payment-item family: Product, Voucher, Topup, Cashin, Cashout.

`Bill` and `Subscription` extend the base in `bill.py` and `subscription.py`.
"""
from __future__ import annotations

from enum import Enum
from typing import Optional, Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field

from smobilpay.models.common import CurrencyCode


class AmountType(str, Enum):
    FIXED = "FIXED"
    CUSTOM = "CUSTOM"
    PARTIAL = "PARTIAL"
    OVERPAY = "OVERPAY"


@runtime_checkable
class PaymentItem(Protocol):
    """Structural type satisfied by every payment-item subclass.

    Used by `client.initiate.quote(item)` and `client.confirm.collect(...)` so
    a caller can hand in any of Product / Voucher / Topup / Cashin / Cashout /
    Bill / Subscription without an explicit upcast.
    """

    pay_item_id: str
    amount_type: AmountType
    local_cur: str
    name: str
    amount_local_cur: Optional[float]


class _PaymentItemBase(BaseModel):
    model_config = ConfigDict(frozen=True, populate_by_name=True, extra="ignore")

    serviceid: int
    merchant: str
    pay_item_id: str = Field(alias="payItemId")
    pay_item_descr: Optional[str] = Field(default=None, alias="payItemDescr")
    amount_type: AmountType = Field(alias="amountType")
    local_cur: CurrencyCode = Field(alias="localCur")
    name: str
    amount_local_cur: Optional[float] = Field(default=None, alias="amountLocalCur")
    description: Optional[str] = None
    opt_strg: Optional[str] = Field(default=None, alias="optStrg")
    opt_nmb: Optional[float] = Field(default=None, alias="optNmb")


class Product(_PaymentItemBase):
    """Product purchase. amountType restricted to FIXED or CUSTOM by spec."""


class Voucher(_PaymentItemBase):
    """Voucher purchase. amountType restricted to FIXED or CUSTOM by spec."""


class Topup(_PaymentItemBase):
    """Airtime top-up. amountType restricted to FIXED or CUSTOM by spec."""


class Cashin(_PaymentItemBase):
    """Cash-in (mobile-wallet deposit). amountType restricted to FIXED or CUSTOM."""


class Cashout(_PaymentItemBase):
    """Cash-out (generic mobile-money collection). amountType restricted to FIXED or CUSTOM."""
```

- [ ] **Step 4: Re-exports**

Append to `src/smobilpay/models/__init__.py`:

```python
from smobilpay.models.payment_item import (
    AmountType,
    Cashin,
    Cashout,
    PaymentItem,
    Product,
    Topup,
    Voucher,
)
```

- [ ] **Step 5: Run tests**

```bash
pytest tests/unit/test_payment_item_models.py -v
```

Expected: all green.

- [ ] **Step 6: Commit**

```bash
git add src/smobilpay/models/payment_item.py src/smobilpay/models/__init__.py \
        tests/unit/test_payment_item_models.py tests/fixtures/cashout_response.json
git commit -m "feat(models): PaymentItem protocol + Product, Voucher, Topup, Cashin, Cashout"
```

---

### Task 13: Bill + Subscription

**Files:**
- Create: `src/smobilpay/models/bill.py`
- Create: `src/smobilpay/models/subscription.py`
- Create: `tests/unit/test_bill_subscription_models.py`
- Create: `tests/fixtures/bill_response.json`
- Create: `tests/fixtures/subscription_response.json`
- Modify: `src/smobilpay/models/__init__.py`

- [ ] **Step 1: Write fixtures**

`tests/fixtures/bill_response.json`:

```json
{
  "serviceid": 10039,
  "merchant": "ENEO",
  "payItemId": "PI-BILL-001",
  "amountType": "FIXED",
  "localCur": "XAF",
  "name": "ENEO postpaid bill",
  "amountLocalCur": 18500.0,
  "billType": "REGULAR",
  "penaltyAmount": 0.0,
  "payOrder": 1,
  "serviceNumber": "203157530",
  "billNumber": "B-202604-0001",
  "billMonth": "04",
  "billYear": "2026",
  "billDate": "2026-04-01",
  "billDueDate": "2026-04-15"
}
```

`tests/fixtures/subscription_response.json`:

```json
{
  "serviceid": 5000,
  "merchant": "CMSABC",
  "payItemId": "PI-SUB-001",
  "amountType": "FIXED",
  "localCur": "XAF",
  "name": "SABC Subscription",
  "amountLocalCur": 5000.0,
  "serviceNumber": "0000000101",
  "customerName": "Customer One",
  "startDate": "2026-05-01",
  "dueDate": "2026-06-01",
  "endDate": "2026-12-31"
}
```

- [ ] **Step 2: Write the failing test**

```python
# tests/unit/test_bill_subscription_models.py
import pytest

from smobilpay.models import Bill, BillType, Subscription


@pytest.mark.unit
class TestBill:
    def test_parses(self, load_fixture):
        b = Bill.model_validate(load_fixture("bill_response"))
        assert b.pay_item_id == "PI-BILL-001"
        assert b.bill_type is BillType.REGULAR
        assert b.penalty_amount == 0.0
        assert b.pay_order == 1
        assert b.service_number == "203157530"
        assert b.bill_due_date == "2026-04-15"
        # Inherited from PaymentItemBase:
        assert b.local_cur == "XAF"
        assert b.amount_local_cur == 18500.0

    def test_overdue_enum(self):
        b = Bill.model_validate(
            {
                "serviceid": 1,
                "merchant": "X",
                "payItemId": "P",
                "amountType": "FIXED",
                "localCur": "XAF",
                "name": "n",
                "billType": "OVERDUE",
                "penaltyAmount": 1.0,
                "payOrder": 0,
                "serviceNumber": "S",
            }
        )
        assert b.bill_type is BillType.OVERDUE


@pytest.mark.unit
class TestSubscription:
    def test_parses(self, load_fixture):
        s = Subscription.model_validate(load_fixture("subscription_response"))
        assert s.pay_item_id == "PI-SUB-001"
        assert s.service_number == "0000000101"
        assert s.customer_name == "Customer One"
        assert s.start_date == "2026-05-01"
        assert s.due_date == "2026-06-01"
        assert s.end_date == "2026-12-31"
```

- [ ] **Step 3: Write `src/smobilpay/models/bill.py`**

```python
"""Bill payment item + BillType enum."""
from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import Field

from smobilpay.models.payment_item import _PaymentItemBase


class BillType(str, Enum):
    REGULAR = "REGULAR"
    OVERDUE = "OVERDUE"


class Bill(_PaymentItemBase):
    bill_type: BillType = Field(alias="billType")
    penalty_amount: float = Field(alias="penaltyAmount")
    pay_order: int = Field(alias="payOrder", ge=0, le=255)
    service_number: str = Field(alias="serviceNumber")
    bill_number: Optional[str] = Field(default=None, alias="billNumber")
    customer_number: Optional[str] = Field(default=None, alias="customerNumber")
    bill_month: Optional[str] = Field(default=None, alias="billMonth")
    bill_year: Optional[str] = Field(default=None, alias="billYear")
    bill_date: Optional[str] = Field(default=None, alias="billDate")
    bill_due_date: Optional[str] = Field(default=None, alias="billDueDate")
```

- [ ] **Step 4: Write `src/smobilpay/models/subscription.py`**

```python
"""Subscription payment item."""
from __future__ import annotations

from typing import Optional

from pydantic import Field

from smobilpay.models.payment_item import _PaymentItemBase


class Subscription(_PaymentItemBase):
    service_number: str = Field(alias="serviceNumber")
    customer_reference: Optional[str] = Field(default=None, alias="customerReference")
    customer_name: Optional[str] = Field(default=None, alias="customerName")
    customer_number: Optional[str] = Field(default=None, alias="customerNumber")
    start_date: Optional[str] = Field(default=None, alias="startDate")
    due_date: Optional[str] = Field(default=None, alias="dueDate")
    end_date: Optional[str] = Field(default=None, alias="endDate")
```

- [ ] **Step 5: Re-exports**

Append to `src/smobilpay/models/__init__.py`:

```python
from smobilpay.models.bill import Bill, BillType
from smobilpay.models.subscription import Subscription
```

- [ ] **Step 6: Run tests**

```bash
pytest tests/unit/test_bill_subscription_models.py -v
```

Expected: all green.

- [ ] **Step 7: Commit**

```bash
git add src/smobilpay/models/bill.py src/smobilpay/models/subscription.py \
        src/smobilpay/models/__init__.py tests/unit/test_bill_subscription_models.py \
        tests/fixtures/bill_response.json tests/fixtures/subscription_response.json
git commit -m "feat(models): Bill + Subscription with BillType enum"
```

---

### Task 14: Quote, Collection, PaymentStatus, CustomerAccount

**Files:**
- Create: `src/smobilpay/models/quote.py`
- Create: `src/smobilpay/models/collection.py`
- Create: `src/smobilpay/models/payment_status.py`
- Create: `src/smobilpay/models/customer_account.py`
- Create: `tests/unit/test_quote_collection_status_models.py`
- Create: `tests/fixtures/{quote_response,collection_response,payment_status,customer_account}.json`
- Modify: `src/smobilpay/models/__init__.py`

- [ ] **Step 1: Write fixtures**

`tests/fixtures/quote_response.json`:

```json
{
  "quoteId": "11111111-2222-3333-4444-555555555555",
  "expiresAt": "2026-05-27T12:10:00Z",
  "payItemId": "PI-1",
  "amountLocalCur": 500.0,
  "priceLocalCur": 510.0,
  "priceSystemCur": 0.83,
  "localCur": "XAF",
  "systemCur": "EUR",
  "promotion": null
}
```

`tests/fixtures/collection_response.json`:

```json
{
  "ptn": "PTN-0001",
  "timestamp": "2026-05-27T12:11:00Z",
  "agentBalance": 12300.0,
  "receiptNumber": "RN-1234",
  "veriCode": "V-001",
  "priceLocalCur": 510.0,
  "priceSystemCur": 0.83,
  "localCur": "XAF",
  "systemCur": "EUR",
  "trid": "client-tx-1",
  "pin": null,
  "status": "PENDING",
  "payItemId": "PI-1",
  "payItemDescr": "Cash-out CMMTN",
  "tag": "myTag1"
}
```

`tests/fixtures/payment_status.json`:

```json
{
  "ptn": "PTN-0001",
  "serviceid": "20053",
  "merchant": "CMMTNMOMO",
  "timestamp": "2026-05-27T12:11:00Z",
  "receiptNumber": "RN-1234",
  "veriCode": "V-001",
  "clearingDate": "2026-05-28",
  "trid": "client-tx-1",
  "priceLocalCur": 510.0,
  "priceSystemCur": 0.83,
  "localCur": "XAF",
  "systemCur": "EUR",
  "pin": null,
  "status": "SUCCESS",
  "payItemId": "PI-1",
  "payItemDescr": "Cash-out CMMTN",
  "errorCode": 0,
  "tag": "myTag1"
}
```

`tests/fixtures/customer_account.json`:

```json
{
  "destination": "237677389120",
  "status": "VERIFIED",
  "name": "Customer One"
}
```

- [ ] **Step 2: Write the failing test**

```python
# tests/unit/test_quote_collection_status_models.py
import pytest

from smobilpay.models import (
    AccountStatus,
    CollectionRequest,
    CollectionResponse,
    CustomerAccount,
    PaymentStatus,
    PaymentStatusType,
    QuoteRequest,
    QuoteResponse,
)


@pytest.mark.unit
class TestQuoteRequest:
    def test_serialises_with_wire_aliases(self):
        req = QuoteRequest(amount=500, pay_item_id="PI-1")
        # by_alias=True is how HttpTransport serialises bodies.
        payload = req.model_dump_json(by_alias=True)
        assert '"payItemId":"PI-1"' in payload.replace(" ", "")
        assert '"amount":500' in payload.replace(" ", "")

    def test_amount_must_be_positive(self):
        with pytest.raises(Exception):
            QuoteRequest(amount=0, pay_item_id="PI-1")


@pytest.mark.unit
class TestQuoteResponse:
    def test_parses(self, load_fixture):
        q = QuoteResponse.model_validate(load_fixture("quote_response"))
        assert q.quote_id == "11111111-2222-3333-4444-555555555555"
        assert q.expires_at == "2026-05-27T12:10:00Z"
        assert q.amount_local_cur == 500.0
        assert q.price_local_cur == 510.0
        assert q.local_cur == "XAF"
        assert q.system_cur == "EUR"
        assert q.promotion is None


@pytest.mark.unit
class TestCollectionRequest:
    def test_serialises_with_wire_aliases(self):
        req = CollectionRequest(
            quote_id="Q1",
            customer_phonenumber="237699999999",
            customer_emailaddress="c@example.invalid",
            trid="my-tx-1",
        )
        body = req.model_dump_json(by_alias=True)
        assert '"quoteId":"Q1"' in body.replace(" ", "")
        assert '"customerPhonenumber":"237699999999"' in body.replace(" ", "")
        assert '"customerEmailaddress":"c@example.invalid"' in body.replace(" ", "")
        assert '"trid":"my-tx-1"' in body.replace(" ", "")


@pytest.mark.unit
class TestCollectionResponse:
    def test_parses(self, load_fixture):
        c = CollectionResponse.model_validate(load_fixture("collection_response"))
        assert c.ptn == "PTN-0001"
        assert c.status is PaymentStatusType.PENDING
        assert c.receipt_number == "RN-1234"
        assert c.veri_code == "V-001"
        assert c.tag == "myTag1"


@pytest.mark.unit
class TestPaymentStatus:
    def test_parses(self, load_fixture):
        s = PaymentStatus.model_validate(load_fixture("payment_status"))
        assert s.ptn == "PTN-0001"
        assert s.status is PaymentStatusType.SUCCESS
        assert s.trid == "client-tx-1"
        assert s.error_code == 0
        assert s.clearing_date == "2026-05-28"


@pytest.mark.unit
class TestCustomerAccount:
    def test_parses(self, load_fixture):
        a = CustomerAccount.model_validate(load_fixture("customer_account"))
        assert a.destination == "237677389120"
        assert a.status is AccountStatus.VERIFIED
        assert a.name == "Customer One"

    @pytest.mark.parametrize("v", ["UNKNOWN", "VALIDATED", "VERIFIED"])
    def test_status_enum_values(self, v):
        assert AccountStatus(v).value == v
```

- [ ] **Step 3: Write `src/smobilpay/models/quote.py`**

```python
"""Quote request + response."""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from smobilpay.models.common import CurrencyCode


class QuoteRequest(BaseModel):
    model_config = ConfigDict(frozen=True, populate_by_name=True, extra="forbid")

    amount: int = Field(ge=1)
    pay_item_id: str = Field(alias="payItemId")


class QuoteResponse(BaseModel):
    model_config = ConfigDict(frozen=True, populate_by_name=True, extra="ignore")

    quote_id: str = Field(alias="quoteId")
    expires_at: str = Field(alias="expiresAt")
    pay_item_id: str = Field(alias="payItemId")
    amount_local_cur: float = Field(alias="amountLocalCur")
    price_local_cur: Optional[float] = Field(default=None, alias="priceLocalCur")
    price_system_cur: Optional[float] = Field(default=None, alias="priceSystemCur")
    local_cur: CurrencyCode = Field(alias="localCur")
    system_cur: CurrencyCode = Field(alias="systemCur")
    promotion: Optional[str] = None
```

- [ ] **Step 4: Write `src/smobilpay/models/collection.py`**

```python
"""Collection request + response."""
from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from smobilpay.models.common import CurrencyCode


class PaymentStatusType(str, Enum):
    REVERSED = "REVERSED"
    PENDING = "PENDING"
    ERRORED = "ERRORED"
    SUCCESS = "SUCCESS"


class CollectionRequest(BaseModel):
    model_config = ConfigDict(frozen=True, populate_by_name=True, extra="forbid")

    quote_id: str = Field(alias="quoteId")
    customer_phonenumber: str = Field(alias="customerPhonenumber")
    customer_emailaddress: str = Field(alias="customerEmailaddress")
    customer_name: Optional[str] = Field(default=None, alias="customerName")
    customer_address: Optional[str] = Field(default=None, alias="customerAddress")
    customer_number: Optional[str] = Field(default=None, alias="customerNumber")
    service_number: Optional[str] = Field(default=None, alias="serviceNumber")
    trid: Optional[str] = None
    tag: Optional[str] = Field(default=None, max_length=50)
    callback_url: Optional[str] = Field(default=None, alias="callbackUrl", max_length=255)
    cdata: Optional[str] = None


class CollectionResponse(BaseModel):
    model_config = ConfigDict(frozen=True, populate_by_name=True, extra="ignore")

    ptn: str
    timestamp: str
    agent_balance: float = Field(alias="agentBalance")
    receipt_number: str = Field(alias="receiptNumber")
    veri_code: str = Field(alias="veriCode")
    price_local_cur: float = Field(alias="priceLocalCur")
    price_system_cur: float = Field(alias="priceSystemCur")
    local_cur: CurrencyCode = Field(alias="localCur")
    system_cur: CurrencyCode = Field(alias="systemCur")
    trid: Optional[str] = None
    pin: Optional[str] = None
    status: PaymentStatusType
    pay_item_id: Optional[str] = Field(default=None, alias="payItemId")
    pay_item_descr: Optional[str] = Field(default=None, alias="payItemDescr")
    tag: Optional[str] = Field(default=None, max_length=50)
```

- [ ] **Step 5: Write `src/smobilpay/models/payment_status.py`**

```python
"""PaymentStatus — used by /v2/verifytx and /v2/historystd responses."""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from smobilpay.models.collection import PaymentStatusType
from smobilpay.models.common import CurrencyCode


class PaymentStatus(BaseModel):
    model_config = ConfigDict(frozen=True, populate_by_name=True, extra="ignore")

    ptn: str
    serviceid: str
    merchant: str
    timestamp: str
    receipt_number: str = Field(alias="receiptNumber")
    veri_code: str = Field(alias="veriCode")
    clearing_date: Optional[str] = Field(default=None, alias="clearingDate")
    trid: str
    price_local_cur: float = Field(alias="priceLocalCur")
    price_system_cur: float = Field(alias="priceSystemCur")
    local_cur: CurrencyCode = Field(alias="localCur")
    system_cur: CurrencyCode = Field(alias="systemCur")
    pin: Optional[str] = None
    status: PaymentStatusType
    pay_item_id: Optional[str] = Field(default=None, alias="payItemId")
    pay_item_descr: Optional[str] = Field(default=None, alias="payItemDescr")
    error_code: int = Field(alias="errorCode")
    tag: Optional[str] = Field(default=None, max_length=50)
```

- [ ] **Step 6: Write `src/smobilpay/models/customer_account.py`**

```python
"""CustomerAccount — returned by the restricted GET /v2/validate endpoint."""
from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict


class AccountStatus(str, Enum):
    UNKNOWN = "UNKNOWN"
    VALIDATED = "VALIDATED"
    VERIFIED = "VERIFIED"


class CustomerAccount(BaseModel):
    model_config = ConfigDict(frozen=True, populate_by_name=True, extra="ignore")

    destination: str
    status: AccountStatus
    name: Optional[str] = None
```

- [ ] **Step 7: Update `src/smobilpay/models/__init__.py`**

Add the new re-exports:

```python
from smobilpay.models.collection import CollectionRequest, CollectionResponse, PaymentStatusType
from smobilpay.models.customer_account import AccountStatus, CustomerAccount
from smobilpay.models.payment_status import PaymentStatus
from smobilpay.models.quote import QuoteRequest, QuoteResponse
```

- [ ] **Step 8: Run all model tests**

```bash
pytest tests/unit/test_*models.py -v
```

Expected: all green.

- [ ] **Step 9: Type-check all of `smobilpay/models`**

```bash
mypy --strict src/smobilpay
```

Expected: no errors.

- [ ] **Step 10: Commit**

```bash
git add src/smobilpay/models/ tests/unit/test_quote_collection_status_models.py tests/fixtures/
git commit -m "feat(models): Quote, Collection, PaymentStatus, CustomerAccount + status enums"
```

---

## Phase 6 — API groups

> **Pattern repeated for every API group:**
>
> 1. Write a fixture file (if the response shape needs a new fixture beyond what models tests already produced).
> 2. Write failing test stubbing the partner endpoint with respx, asserting the API method calls the right URL with the right query/body, parses the response, and surfaces errors via `SmobilpayApiError`/`SmobilpayAuthError`.
> 3. Run, observe failure.
> 4. Write the API method (`HttpTransport.request` one-liner per op).
> 5. Run, observe green.
> 6. Commit.
>
> Each API group is constructed with `HttpTransport` and exposes endpoint methods. None of them do any other work — they translate kwargs into a single `transport.request(...)` call.

### Task 15: VerifyApi

**Files:**
- Create: `src/smobilpay/api/verify.py`
- Create: `tests/unit/test_verify_api.py`
- Create: `tests/fixtures/history_response.json` (array of `PaymentStatus`)

- [ ] **Step 1: Write `tests/fixtures/history_response.json`**

```json
[
  {
    "ptn": "PTN-0001",
    "serviceid": "20053",
    "merchant": "CMMTNMOMO",
    "timestamp": "2026-05-27T12:11:00Z",
    "receiptNumber": "RN-1234",
    "veriCode": "V-001",
    "clearingDate": "2026-05-28",
    "trid": "client-tx-1",
    "priceLocalCur": 510.0,
    "priceSystemCur": 0.83,
    "localCur": "XAF",
    "systemCur": "EUR",
    "status": "SUCCESS",
    "errorCode": 0
  }
]
```

- [ ] **Step 2: Write the failing test**

```python
# tests/unit/test_verify_api.py
import httpx
import pytest
import respx

from smobilpay.api.verify import VerifyApi
from smobilpay.auth.oauth2 import OAuth2TokenManager
from smobilpay.config import SmobilpayConfig
from smobilpay.http.transport import HttpTransport
from smobilpay.models import PaymentStatus, PaymentStatusType, Ping


@pytest.fixture
def api():
    cfg = SmobilpayConfig(
        base_url="https://api.example.invalid",
        public_key="pub",
        secret_key="sec",
    )
    client = httpx.Client()
    return VerifyApi(HttpTransport(cfg, client, OAuth2TokenManager(cfg, client)))


def _ok_token() -> httpx.Response:
    return httpx.Response(
        200, json={"access_token": "BEARER", "token_type": "Bearer", "expires_in": 3600}
    )


@pytest.mark.unit
class TestPing:
    def test_calls_get_v2_ping(self, api, load_fixture):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            route = mock.get("/v2/ping").mock(
                return_value=httpx.Response(200, json=load_fixture("ping_response"))
            )
            pong = api.ping()
            assert isinstance(pong, Ping)
            assert route.called


@pytest.mark.unit
class TestAccount:
    def test_calls_get_v2_account(self, api, load_fixture):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            mock.get("/v2/account").mock(
                return_value=httpx.Response(200, json=load_fixture("account_response"))
            )
            acct = api.account()
            assert acct.agent_id == "AG-001"


@pytest.mark.unit
class TestHistory:
    def test_history_by_date_range(self, api, load_fixture):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            route = mock.get("/v2/historystd").mock(
                return_value=httpx.Response(200, json=load_fixture("history_response"))
            )
            rows = api.history_by_date_range("2026-05-20", "2026-05-27")
            assert len(rows) == 1
            assert rows[0].status is PaymentStatusType.SUCCESS
            params = route.calls.last.request.url.params
            assert params["dateFrom"] == "2026-05-20"
            assert params["dateTo"] == "2026-05-27"

    def test_history_by_ptn(self, api, load_fixture):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            route = mock.get("/v2/historystd").mock(
                return_value=httpx.Response(200, json=load_fixture("history_response"))
            )
            api.history_by_ptn("PTN-0001")
            assert route.calls.last.request.url.params["ptn"] == "PTN-0001"

    def test_history_by_trid(self, api, load_fixture):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            route = mock.get("/v2/historystd").mock(
                return_value=httpx.Response(200, json=load_fixture("history_response"))
            )
            api.history_by_trid("client-tx-1")
            assert route.calls.last.request.url.params["trid"] == "client-tx-1"


@pytest.mark.unit
class TestVerifyTransaction:
    def test_calls_get_v2_verifytx_with_ptn(self, api, load_fixture):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            route = mock.get("/v2/verifytx").mock(
                return_value=httpx.Response(200, json=load_fixture("payment_status"))
            )
            status = api.verify_transaction("PTN-0001")
            assert isinstance(status, PaymentStatus)
            assert route.calls.last.request.url.params["ptn"] == "PTN-0001"
```

- [ ] **Step 3: Run and confirm failure**

```bash
pytest tests/unit/test_verify_api.py -v
```

Expected: ImportError on `smobilpay.api.verify`.

- [ ] **Step 4: Write `src/smobilpay/api/verify.py`**

```python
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
        result = self._t.request("GET", "/v2/historystd", query=query, response_model=PaymentStatus)
        # HttpTransport returns list[T] when the body is a JSON array.
        return result if isinstance(result, list) else []
```

- [ ] **Step 5: Run tests**

```bash
pytest tests/unit/test_verify_api.py -v
```

Expected: all green.

- [ ] **Step 6: Commit**

```bash
git add src/smobilpay/api/verify.py tests/unit/test_verify_api.py tests/fixtures/history_response.json
git commit -m "feat(api): VerifyApi — ping, account, history×3, verify_transaction"
```

---

### Task 16: MasterdataApi

**Files:**
- Create: `src/smobilpay/api/masterdata.py`
- Create: `tests/unit/test_masterdata_api.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_masterdata_api.py
import httpx
import pytest
import respx

from smobilpay.api.masterdata import MasterdataApi
from smobilpay.auth.oauth2 import OAuth2TokenManager
from smobilpay.config import SmobilpayConfig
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


@pytest.fixture
def api():
    cfg = SmobilpayConfig(
        base_url="https://api.example.invalid",
        public_key="pub",
        secret_key="sec",
    )
    client = httpx.Client()
    return MasterdataApi(HttpTransport(cfg, client, OAuth2TokenManager(cfg, client)))


def _ok_token() -> httpx.Response:
    return httpx.Response(
        200, json={"access_token": "BEARER", "token_type": "Bearer", "expires_in": 3600}
    )


@pytest.mark.unit
class TestMerchants:
    def test_calls_get_v2_merchant(self, api, load_fixture):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            mock.get("/v2/merchant").mock(
                return_value=httpx.Response(200, json=[load_fixture("merchant_response")])
            )
            rows = api.merchants()
            assert len(rows) == 1
            assert isinstance(rows[0], Merchant)


@pytest.mark.unit
class TestServices:
    def test_calls_get_v2_service(self, api, load_fixture):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            mock.get("/v2/service").mock(
                return_value=httpx.Response(200, json=[load_fixture("service_response")])
            )
            rows = api.services()
            assert len(rows) == 1
            assert isinstance(rows[0], Service)


@pytest.mark.unit
class TestPerTypeProductLists:
    @pytest.mark.parametrize(
        "method,path,cls",
        [
            ("products", "/v2/product", Product),
            ("vouchers", "/v2/voucher", Voucher),
            ("topups", "/v2/topup", Topup),
            ("cashins", "/v2/cashin", Cashin),
            ("cashouts", "/v2/cashout", Cashout),
        ],
    )
    def test_calls_correct_endpoint_with_serviceid(self, api, load_fixture, method, path, cls):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            route = mock.get(path).mock(
                return_value=httpx.Response(200, json=[load_fixture("cashout_response")])
            )
            rows = getattr(api, method)(20053)
            assert len(rows) == 1
            assert isinstance(rows[0], cls)
            assert route.calls.last.request.url.params["serviceid"] == "20053"

    def test_products_serviceid_optional(self, api, load_fixture):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            route = mock.get("/v2/product").mock(
                return_value=httpx.Response(200, json=[load_fixture("cashout_response")])
            )
            api.products()  # no serviceId
            assert "serviceid" not in route.calls.last.request.url.params
```

- [ ] **Step 2: Run and confirm failure**

```bash
pytest tests/unit/test_masterdata_api.py -v
```

- [ ] **Step 3: Write `src/smobilpay/api/masterdata.py`**

```python
"""Masterdata API group — discovery endpoints for catalog data."""
from __future__ import annotations

from typing import Optional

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


def _as_list(result: object) -> list:
    return result if isinstance(result, list) else []


class MasterdataApi:
    """Operations grouped under the `Masterdata` tag in the partner spec."""

    def __init__(self, transport: HttpTransport) -> None:
        self._t = transport

    def merchants(self) -> list[Merchant]:
        return _as_list(self._t.request("GET", "/v2/merchant", response_model=Merchant))

    def services(self) -> list[Service]:
        return _as_list(self._t.request("GET", "/v2/service", response_model=Service))

    def products(self, service_id: Optional[int] = None) -> list[Product]:
        query = {"serviceid": service_id} if service_id is not None else None
        return _as_list(self._t.request("GET", "/v2/product", query=query, response_model=Product))

    def vouchers(self, service_id: int) -> list[Voucher]:
        return _as_list(
            self._t.request("GET", "/v2/voucher", query={"serviceid": service_id}, response_model=Voucher)
        )

    def topups(self, service_id: int) -> list[Topup]:
        return _as_list(
            self._t.request("GET", "/v2/topup", query={"serviceid": service_id}, response_model=Topup)
        )

    def cashins(self, service_id: int) -> list[Cashin]:
        return _as_list(
            self._t.request("GET", "/v2/cashin", query={"serviceid": service_id}, response_model=Cashin)
        )

    def cashouts(self, service_id: int) -> list[Cashout]:
        return _as_list(
            self._t.request("GET", "/v2/cashout", query={"serviceid": service_id}, response_model=Cashout)
        )
```

- [ ] **Step 4: Run tests**

```bash
pytest tests/unit/test_masterdata_api.py -v
```

Expected: all green.

- [ ] **Step 5: Commit**

```bash
git add src/smobilpay/api/masterdata.py tests/unit/test_masterdata_api.py
git commit -m "feat(api): MasterdataApi — merchants, services, products, vouchers, topups, cashins, cashouts"
```

---

### Task 17: AccountValidationApi

**Files:**
- Create: `src/smobilpay/api/account_validation.py`
- Create: `tests/unit/test_account_validation_api.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_account_validation_api.py
import httpx
import pytest
import respx

from smobilpay.api.account_validation import AccountValidationApi
from smobilpay.auth.oauth2 import OAuth2TokenManager
from smobilpay.config import SmobilpayConfig
from smobilpay.exceptions import SmobilpayApiError
from smobilpay.http.transport import HttpTransport
from smobilpay.models import AccountStatus


@pytest.fixture
def api():
    cfg = SmobilpayConfig(
        base_url="https://api.example.invalid",
        public_key="pub",
        secret_key="sec",
    )
    client = httpx.Client()
    return AccountValidationApi(HttpTransport(cfg, client, OAuth2TokenManager(cfg, client)))


def _ok_token() -> httpx.Response:
    return httpx.Response(
        200, json={"access_token": "BEARER", "token_type": "Bearer", "expires_in": 3600}
    )


@pytest.mark.unit
class TestVerifyServiceNumber:
    def test_returns_true_on_2xx(self, api):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            route = mock.get("/v2/verify").mock(return_value=httpx.Response(200))
            ok = api.verify_service_number(merchant="ENEO", service_id=10039, service_number="203157530")
            assert ok is True
            params = route.calls.last.request.url.params
            assert params["merchant"] == "ENEO"
            assert params["serviceid"] == "10039"
            assert params["serviceNumber"] == "203157530"

    def test_returns_false_on_404(self, api):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            mock.get("/v2/verify").mock(
                return_value=httpx.Response(404, json={"respCode": 40404, "devMsg": "not found"})
            )
            assert api.verify_service_number("ENEO", 10039, "999") is False

    def test_non_404_4xx_propagates_api_error(self, api):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            mock.get("/v2/verify").mock(
                return_value=httpx.Response(400, json={"respCode": 40408, "devMsg": "not supported"})
            )
            with pytest.raises(SmobilpayApiError):
                api.verify_service_number("ENEO", 10039, "x")


@pytest.mark.unit
class TestValidateAccount:
    def test_calls_get_v2_validate(self, api, load_fixture):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            route = mock.get("/v2/validate").mock(
                return_value=httpx.Response(200, json=load_fixture("customer_account"))
            )
            acct = api.validate_account(destination="237677389120", service_id=20053)
            assert acct.status is AccountStatus.VERIFIED
            params = route.calls.last.request.url.params
            assert params["destination"] == "237677389120"
            assert params["serviceid"] == "20053"
```

- [ ] **Step 2: Run and confirm failure**

```bash
pytest tests/unit/test_account_validation_api.py -v
```

- [ ] **Step 3: Write `src/smobilpay/api/account_validation.py`**

```python
"""Account validation API group — /v2/verify, /v2/validate.

`/v2/verify` is a "boolean" probe: 2xx means valid, 404 means invalid.
`/v2/validate` is the restricted endpoint that returns a CustomerAccount.
"""
from __future__ import annotations

from smobilpay.exceptions import SmobilpayApiError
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
                query={"merchant": merchant, "serviceid": service_id, "serviceNumber": service_number},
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
            query={"destination": destination, "serviceid": service_id},
            response_model=CustomerAccount,
        )
        assert isinstance(result, CustomerAccount)
        return result
```

- [ ] **Step 4: Run tests**

```bash
pytest tests/unit/test_account_validation_api.py -v
```

Expected: all green.

- [ ] **Step 5: Commit**

```bash
git add src/smobilpay/api/account_validation.py tests/unit/test_account_validation_api.py
git commit -m "feat(api): AccountValidationApi — verify_service_number, validate_account"
```

---

### Task 18: InitiateApi (bills, subscriptions, quote)

**Files:**
- Create: `src/smobilpay/api/initiate.py`
- Create: `tests/unit/test_initiate_api.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_initiate_api.py
import httpx
import pytest
import respx

from smobilpay.api.initiate import InitiateApi
from smobilpay.auth.oauth2 import OAuth2TokenManager
from smobilpay.config import SmobilpayConfig
from smobilpay.http.transport import HttpTransport
from smobilpay.models import Bill, QuoteRequest, QuoteResponse, Subscription


@pytest.fixture
def api():
    cfg = SmobilpayConfig(
        base_url="https://api.example.invalid",
        public_key="pub",
        secret_key="sec",
    )
    client = httpx.Client()
    return InitiateApi(HttpTransport(cfg, client, OAuth2TokenManager(cfg, client)))


def _ok_token() -> httpx.Response:
    return httpx.Response(
        200, json={"access_token": "BEARER", "token_type": "Bearer", "expires_in": 3600}
    )


@pytest.mark.unit
class TestBills:
    def test_calls_get_v2_bill(self, api, load_fixture):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            route = mock.get("/v2/bill").mock(
                return_value=httpx.Response(200, json=[load_fixture("bill_response")])
            )
            rows = api.bills(merchant="ENEO", service_id=10039, service_number="203157530")
            assert len(rows) == 1
            assert isinstance(rows[0], Bill)
            params = route.calls.last.request.url.params
            assert params["merchant"] == "ENEO"
            assert params["serviceid"] == "10039"
            assert params["serviceNumber"] == "203157530"


@pytest.mark.unit
class TestSubscriptions:
    def test_calls_get_v2_subscription_with_service_number(self, api, load_fixture):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            route = mock.get("/v2/subscription").mock(
                return_value=httpx.Response(200, json=[load_fixture("subscription_response")])
            )
            rows = api.subscriptions(
                merchant="CMSABC", service_id=5000, service_number="0000000101"
            )
            assert len(rows) == 1
            assert isinstance(rows[0], Subscription)
            params = route.calls.last.request.url.params
            assert params["serviceNumber"] == "0000000101"
            assert "customerNumber" not in params

    def test_calls_get_v2_subscription_with_customer_number(self, api, load_fixture):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            route = mock.get("/v2/subscription").mock(
                return_value=httpx.Response(200, json=[load_fixture("subscription_response")])
            )
            api.subscriptions(merchant="CMSABC", service_id=5000, customer_number="C-1")
            params = route.calls.last.request.url.params
            assert params["customerNumber"] == "C-1"
            assert "serviceNumber" not in params

    def test_at_least_one_identifier_required(self, api):
        with pytest.raises(ValueError):
            api.subscriptions(merchant="X", service_id=1)


@pytest.mark.unit
class TestQuote:
    def test_posts_v2_quotestd(self, api, load_fixture):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            route = mock.post("/v2/quotestd").mock(
                return_value=httpx.Response(200, json=load_fixture("quote_response"))
            )
            quote = api.quote(QuoteRequest(amount=500, pay_item_id="PI-1"))
            assert isinstance(quote, QuoteResponse)
            assert quote.quote_id == "11111111-2222-3333-4444-555555555555"
            body = route.calls.last.request.read().replace(b" ", b"")
            assert b'"payItemId":"PI-1"' in body
            assert b'"amount":500' in body
```

- [ ] **Step 2: Run and confirm failure**

```bash
pytest tests/unit/test_initiate_api.py -v
```

- [ ] **Step 3: Write `src/smobilpay/api/initiate.py`**

```python
"""Initiate API group — bills, subscriptions, quote."""
from __future__ import annotations

from typing import Optional

from smobilpay.http.transport import HttpTransport
from smobilpay.models import Bill, QuoteRequest, QuoteResponse, Subscription


def _as_list(result: object) -> list:
    return result if isinstance(result, list) else []


class InitiateApi:
    """Operations grouped under the `Initiate` tag in the partner spec."""

    def __init__(self, transport: HttpTransport) -> None:
        self._t = transport

    def bills(self, merchant: str, service_id: int, service_number: str) -> list[Bill]:
        return _as_list(
            self._t.request(
                "GET",
                "/v2/bill",
                query={"merchant": merchant, "serviceid": service_id, "serviceNumber": service_number},
                response_model=Bill,
            )
        )

    def subscriptions(
        self,
        merchant: str,
        service_id: int,
        service_number: Optional[str] = None,
        customer_number: Optional[str] = None,
    ) -> list[Subscription]:
        if service_number is None and customer_number is None:
            raise ValueError(
                "subscriptions() requires either service_number or customer_number"
            )
        return _as_list(
            self._t.request(
                "GET",
                "/v2/subscription",
                query={
                    "merchant": merchant,
                    "serviceid": service_id,
                    "serviceNumber": service_number,
                    "customerNumber": customer_number,
                },
                response_model=Subscription,
            )
        )

    def quote(self, request: QuoteRequest) -> QuoteResponse:
        result = self._t.request(
            "POST", "/v2/quotestd", body=request, response_model=QuoteResponse
        )
        assert isinstance(result, QuoteResponse)
        return result
```

- [ ] **Step 4: Run tests**

```bash
pytest tests/unit/test_initiate_api.py -v
```

Expected: all green.

- [ ] **Step 5: Commit**

```bash
git add src/smobilpay/api/initiate.py tests/unit/test_initiate_api.py
git commit -m "feat(api): InitiateApi — bills, subscriptions, quote"
```

---

### Task 19: ConfirmApi

**Files:**
- Create: `src/smobilpay/api/confirm.py`
- Create: `tests/unit/test_confirm_api.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_confirm_api.py
import httpx
import pytest
import respx

from smobilpay.api.confirm import ConfirmApi
from smobilpay.auth.oauth2 import OAuth2TokenManager
from smobilpay.config import SmobilpayConfig
from smobilpay.http.transport import HttpTransport
from smobilpay.models import CollectionRequest, CollectionResponse, PaymentStatusType


@pytest.fixture
def api():
    cfg = SmobilpayConfig(
        base_url="https://api.example.invalid",
        public_key="pub",
        secret_key="sec",
    )
    client = httpx.Client()
    return ConfirmApi(HttpTransport(cfg, client, OAuth2TokenManager(cfg, client)))


def _ok_token() -> httpx.Response:
    return httpx.Response(
        200, json={"access_token": "BEARER", "token_type": "Bearer", "expires_in": 3600}
    )


@pytest.mark.unit
class TestCollect:
    def test_posts_v2_collectstd(self, api, load_fixture):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(return_value=_ok_token())
            route = mock.post("/v2/collectstd").mock(
                return_value=httpx.Response(200, json=load_fixture("collection_response"))
            )
            resp = api.collect(
                CollectionRequest(
                    quote_id="Q1",
                    customer_phonenumber="237699999999",
                    customer_emailaddress="c@example.invalid",
                    trid="my-tx-1",
                )
            )
            assert isinstance(resp, CollectionResponse)
            assert resp.status is PaymentStatusType.PENDING
            body = route.calls.last.request.read().replace(b" ", b"")
            assert b'"quoteId":"Q1"' in body
            assert b'"customerPhonenumber":"237699999999"' in body
            assert b'"trid":"my-tx-1"' in body
```

- [ ] **Step 2: Run and confirm failure**

```bash
pytest tests/unit/test_confirm_api.py -v
```

- [ ] **Step 3: Write `src/smobilpay/api/confirm.py`**

```python
"""Confirm API group — /v2/collectstd (executes a payment against a quote)."""
from __future__ import annotations

from smobilpay.http.transport import HttpTransport
from smobilpay.models import CollectionRequest, CollectionResponse


class ConfirmApi:
    """Operations grouped under the `Confirm` tag in the partner spec."""

    def __init__(self, transport: HttpTransport) -> None:
        self._t = transport

    def collect(self, request: CollectionRequest) -> CollectionResponse:
        result = self._t.request(
            "POST", "/v2/collectstd", body=request, response_model=CollectionResponse
        )
        assert isinstance(result, CollectionResponse)
        return result
```

- [ ] **Step 4: Run tests**

```bash
pytest tests/unit/test_confirm_api.py -v
```

Expected: all green.

- [ ] **Step 5: Commit**

```bash
git add src/smobilpay/api/confirm.py tests/unit/test_confirm_api.py
git commit -m "feat(api): ConfirmApi — collect"
```

---

## Phase 7 — SmobilpayClient facade + integration

### Task 20: SmobilpayClient facade + top-level re-exports

**Files:**
- Create: `src/smobilpay/client.py`
- Modify: `src/smobilpay/__init__.py` (wire public exports)
- Create: `tests/unit/test_client_facade.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_client_facade.py
import httpx
import pytest
import respx

from smobilpay import SmobilpayClient, SmobilpayConfig
from smobilpay.api.account_validation import AccountValidationApi
from smobilpay.api.confirm import ConfirmApi
from smobilpay.api.initiate import InitiateApi
from smobilpay.api.masterdata import MasterdataApi
from smobilpay.api.verify import VerifyApi
from smobilpay.auth.oauth2 import OAuth2TokenManager


@pytest.fixture
def cfg():
    return SmobilpayConfig(
        base_url="https://api.example.invalid",
        public_key="pub",
        secret_key="sec",
    )


@pytest.mark.unit
class TestFacadeWiring:
    def test_exposes_all_api_groups(self, cfg):
        with SmobilpayClient(cfg) as client:
            assert isinstance(client.verify, VerifyApi)
            assert isinstance(client.masterdata, MasterdataApi)
            assert isinstance(client.account_validation, AccountValidationApi)
            assert isinstance(client.initiate, InitiateApi)
            assert isinstance(client.confirm, ConfirmApi)
            assert isinstance(client.tokens, OAuth2TokenManager)

    def test_config_accessor(self, cfg):
        with SmobilpayClient(cfg) as client:
            assert client.config is cfg

    def test_context_manager_closes_httpx_client(self, cfg):
        client = SmobilpayClient(cfg)
        assert not client._http.is_closed
        client.close()
        assert client._http.is_closed

    def test_works_with_injected_httpx_client(self, cfg):
        injected = httpx.Client()
        with SmobilpayClient(cfg, http_client=injected) as client:
            assert client._http is injected


@pytest.mark.unit
class TestFacadeEndToEnd:
    def test_ping_through_facade(self, cfg, load_fixture):
        with respx.mock(base_url="https://api.example.invalid") as mock:
            mock.post("/oauth/token").mock(
                return_value=httpx.Response(
                    200,
                    json={"access_token": "B", "token_type": "Bearer", "expires_in": 3600},
                )
            )
            mock.get("/v2/ping").mock(
                return_value=httpx.Response(200, json=load_fixture("ping_response"))
            )
            with SmobilpayClient(cfg) as client:
                pong = client.verify.ping()
                assert pong.version == "3.2.0"
```

- [ ] **Step 2: Run and confirm failure**

```bash
pytest tests/unit/test_client_facade.py -v
```

Expected: ImportError on `SmobilpayClient`.

- [ ] **Step 3: Write `src/smobilpay/client.py`**

```python
"""Top-level SmobilpayClient facade.

Construct once per application with a SmobilpayConfig; the client owns a
single httpx.Client and lazily mints/refreshes a single OAuth2 bearer.

The facade is a context manager so the underlying httpx.Client is closed
cleanly. Thread-safe — the OAuth2TokenManager and httpx.Client both are.
"""
from __future__ import annotations

from types import TracebackType
from typing import Optional, Type

import httpx

from smobilpay.api.account_validation import AccountValidationApi
from smobilpay.api.confirm import ConfirmApi
from smobilpay.api.initiate import InitiateApi
from smobilpay.api.masterdata import MasterdataApi
from smobilpay.api.verify import VerifyApi
from smobilpay.auth.oauth2 import OAuth2TokenManager
from smobilpay.config import SmobilpayConfig
from smobilpay.http.transport import HttpTransport


class SmobilpayClient:
    """Facade exposing every partner-spec operation grouped by tag.

    >>> with SmobilpayClient(config) as client:
    ...     pong = client.verify.ping()
    ...     merchants = client.masterdata.merchants()
    """

    def __init__(
        self,
        config: SmobilpayConfig,
        *,
        http_client: Optional[httpx.Client] = None,
    ) -> None:
        self._config = config
        self._http = http_client if http_client is not None else httpx.Client(
            timeout=config.request_timeout_seconds
        )
        self._owns_http = http_client is None
        self._tokens = OAuth2TokenManager(config, self._http)
        transport = HttpTransport(config, self._http, self._tokens)

        self._verify = VerifyApi(transport)
        self._masterdata = MasterdataApi(transport)
        self._account_validation = AccountValidationApi(transport)
        self._initiate = InitiateApi(transport)
        self._confirm = ConfirmApi(transport)

    # --- public surface ---------------------------------------------------

    @property
    def config(self) -> SmobilpayConfig:
        return self._config

    @property
    def tokens(self) -> OAuth2TokenManager:
        return self._tokens

    @property
    def verify(self) -> VerifyApi:
        return self._verify

    @property
    def masterdata(self) -> MasterdataApi:
        return self._masterdata

    @property
    def account_validation(self) -> AccountValidationApi:
        return self._account_validation

    @property
    def initiate(self) -> InitiateApi:
        return self._initiate

    @property
    def confirm(self) -> ConfirmApi:
        return self._confirm

    # --- lifecycle --------------------------------------------------------

    def close(self) -> None:
        """Close the underlying httpx.Client if we created it ourselves."""
        if self._owns_http and not self._http.is_closed:
            self._http.close()

    def __enter__(self) -> "SmobilpayClient":
        return self

    def __exit__(
        self,
        exc_type: Optional[Type[BaseException]],
        exc: Optional[BaseException],
        tb: Optional[TracebackType],
    ) -> None:
        self.close()
```

- [ ] **Step 4: Wire top-level re-exports in `src/smobilpay/__init__.py`**

```python
"""Python client for the Smobilpay S3P partner API (v3.2.0)."""

from smobilpay.client import SmobilpayClient
from smobilpay.config import SmobilpayConfig
from smobilpay.exceptions import SmobilpayApiError, SmobilpayAuthError, SmobilpayError

__version__ = "0.1.0"
__all__ = [
    "SmobilpayClient",
    "SmobilpayConfig",
    "SmobilpayError",
    "SmobilpayAuthError",
    "SmobilpayApiError",
    "__version__",
]
```

- [ ] **Step 5: Run all tests + type-check**

```bash
pytest tests/unit -v
mypy --strict src/smobilpay
```

Expected: every unit test green, mypy clean.

- [ ] **Step 6: Commit**

```bash
git add src/smobilpay/client.py src/smobilpay/__init__.py tests/unit/test_client_facade.py
git commit -m "feat(client): SmobilpayClient facade with grouped API attributes and context-manager lifecycle"
```

---

### Task 21: Integration test — full facade against respx-mocked partner

**Files:**
- Create: `tests/integration/test_facade_end_to_end.py`

This single integration test exercises the full client surface against a
mocked partner. It catches wiring bugs the per-group unit tests miss
(missing alias, wrong path, forgotten header).

- [ ] **Step 1: Write the integration test**

```python
# tests/integration/test_facade_end_to_end.py
"""End-to-end integration test.

Mirrors the smoke-test scenarios (read-only / quote-only) but offline
against a respx-mocked partner. Confirms the facade wires up correctly
and the OAuth2 + transport + API layers compose as expected.
"""
import httpx
import pytest
import respx

from smobilpay import SmobilpayClient, SmobilpayConfig
from smobilpay.models import (
    PaymentStatusType,
    QuoteRequest,
)


@pytest.fixture
def cfg():
    return SmobilpayConfig(
        base_url="https://api.example.invalid",
        public_key="pub",
        secret_key="sec",
    )


def _ok_token() -> httpx.Response:
    return httpx.Response(
        200, json={"access_token": "BEARER", "token_type": "Bearer", "expires_in": 3600}
    )


@pytest.mark.integration
def test_full_quote_only_flow(cfg, load_fixture):
    with respx.mock(base_url="https://api.example.invalid") as mock:
        mock.post("/oauth/token").mock(return_value=_ok_token())
        mock.get("/v2/ping").mock(
            return_value=httpx.Response(200, json=load_fixture("ping_response"))
        )
        mock.get("/v2/account").mock(
            return_value=httpx.Response(200, json=load_fixture("account_response"))
        )
        mock.get("/v2/merchant").mock(
            return_value=httpx.Response(200, json=[load_fixture("merchant_response")])
        )
        mock.get("/v2/service").mock(
            return_value=httpx.Response(200, json=[load_fixture("service_response")])
        )
        mock.get("/v2/cashout").mock(
            return_value=httpx.Response(200, json=[load_fixture("cashout_response")])
        )
        mock.post("/v2/quotestd").mock(
            return_value=httpx.Response(200, json=load_fixture("quote_response"))
        )
        mock.get("/v2/historystd").mock(
            return_value=httpx.Response(200, json=load_fixture("history_response"))
        )

        with SmobilpayClient(cfg) as client:
            # Auth probe
            assert client.verify.ping().version == "3.2.0"

            # Token refresh round-trip — the second mint hits /oauth/token again.
            first = client.tokens.access_token()
            forced = client.tokens.refresh()
            assert first == forced == "BEARER"

            # Account profile
            assert client.verify.account().agent_id == "AG-001"

            # Catalog
            merchants = client.masterdata.merchants()
            assert merchants[0].merchant == "ENEO"
            services = client.masterdata.services()
            assert services[0].serviceid == 10039

            # Cashout discovery + quote (the smoke-test "Collection — cash-out" scenario).
            cashouts = client.masterdata.cashouts(20053)
            assert cashouts[0].pay_item_id == "PI-20053-CMMTN-cashout"
            quote = client.initiate.quote(
                QuoteRequest(amount=500, pay_item_id=cashouts[0].pay_item_id)
            )
            assert quote.quote_id == "11111111-2222-3333-4444-555555555555"

            # History
            history = client.verify.history_by_date_range("2026-05-20", "2026-05-27")
            assert len(history) == 1
            assert history[0].status is PaymentStatusType.SUCCESS
```

- [ ] **Step 2: Run integration tests**

```bash
pytest -m integration -v
```

Expected: 1 test, green.

- [ ] **Step 3: Run all checks and check coverage**

```bash
make lint type-check security test
```

Expected: lint clean, mypy clean, bandit clean, coverage ≥ 85%.

- [ ] **Step 4: Commit**

```bash
git add tests/integration/test_facade_end_to_end.py
git commit -m "test(integration): end-to-end facade flow against respx-mocked partner"
```

---

## Phase 8 — Smoke-test harness

The harness is the Python counterpart of `/root/s3p-clients/java/src/samples/java/org/maviance/smobilpay/samples/SmokeTest.java`. Same JSON config shape, same scenario list in the same order, same output format, same exit codes — so `make smoke-test-vs-java` can diff the two side-by-side.

### Task 22: SmokeTestConfig (pydantic, same shape as Java JSON)

**Files:**
- Create: `smoke_test/config.py`
- Create: `tests/unit/test_smoke_test_config.py`
- Create: `smoke-test.example.json` (verbatim copy of Java client's example)

- [ ] **Step 1: Copy the Java example file verbatim**

```bash
cp /root/s3p-clients/java/smoke-test.example.json smoke-test.example.json
```

The Python harness consumes the exact same field shape — `baseUrl`, `publicKey`, `secretKey`, `apiVersion`, `cashout`, `bill`, `topup`, `voucher`, `product`, `subscription`, `cashin`, `verify`, `validate`.

- [ ] **Step 2: Write the failing test**

```python
# tests/unit/test_smoke_test_config.py
import json
from pathlib import Path

import pytest

from smoke_test.config import SmokeTestConfig


@pytest.mark.unit
class TestSmokeTestConfigLoad:
    def test_loads_java_example_verbatim(self):
        path = Path(__file__).parents[2] / "smoke-test.example.json"
        cfg = SmokeTestConfig.model_validate(json.loads(path.read_text()))
        assert cfg.base_url == "https://api.acceptance.example.invalid"
        assert cfg.api_version == "3.0.0"
        assert cfg.cashout is not None and cfg.cashout.service_id == 20053
        assert cfg.bill is not None and cfg.bill.merchant == "ENEO"
        assert cfg.topup is not None
        assert cfg.voucher is None  # the Java example sets it to null
        assert cfg.product is not None
        assert cfg.subscription is not None
        assert cfg.cashin is not None
        assert cfg.verify is not None
        assert cfg.validate_ is not None

    def test_missing_credentials_raise(self):
        with pytest.raises(Exception):
            SmokeTestConfig.model_validate({"baseUrl": "https://x"})

    def test_skips_fields_at_null(self):
        cfg = SmokeTestConfig.model_validate(
            {
                "baseUrl": "https://api.example.invalid",
                "publicKey": "pub",
                "secretKey": "sec",
                "cashout": None,
                "bill": None,
            }
        )
        assert cfg.cashout is None
        assert cfg.bill is None


@pytest.mark.unit
class TestPathResolution:
    def test_first_cli_arg_wins(self, monkeypatch, tmp_path):
        from smoke_test.config import resolve_config_path

        f = tmp_path / "a.json"
        f.write_text("{}")
        monkeypatch.setenv("SMOBILPAY_SMOKE_CONFIG", str(tmp_path / "b.json"))
        assert resolve_config_path([str(f)]) == f

    def test_env_var_used_when_no_cli_arg(self, monkeypatch, tmp_path):
        from smoke_test.config import resolve_config_path

        f = tmp_path / "via-env.json"
        f.write_text("{}")
        monkeypatch.setenv("SMOBILPAY_SMOKE_CONFIG", str(f))
        assert resolve_config_path([]) == f

    def test_falls_back_to_default(self, monkeypatch):
        from smoke_test.config import resolve_config_path

        monkeypatch.delenv("SMOBILPAY_SMOKE_CONFIG", raising=False)
        assert resolve_config_path([]).name == "smoke-test.json"
```

- [ ] **Step 3: Run and confirm failure**

```bash
pytest tests/unit/test_smoke_test_config.py -v
```

Expected: ImportError on `smoke_test.config`.

- [ ] **Step 4: Write `smoke_test/config.py`**

```python
"""Configuration model for the smoke-test harness.

Field names mirror the Java client's smoke-test.json shape so one file
drives both clients. Per-flow blocks (cashout, bill, ...) are optional —
a `null` or missing block simply skips the corresponding scenario.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Optional, Sequence

from pydantic import BaseModel, ConfigDict, Field


class _Block(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)


class CashoutCfg(_Block):
    service_id: int = Field(alias="serviceId")
    amount: int


class BillCfg(_Block):
    merchant: str
    service_id: int = Field(alias="serviceId")
    service_number: str = Field(alias="serviceNumber")


class TopupCfg(_Block):
    service_id: int = Field(alias="serviceId")
    amount: int


class VoucherCfg(_Block):
    service_id: int = Field(alias="serviceId")
    amount: Optional[int] = None


class ProductCfg(_Block):
    service_id: int = Field(alias="serviceId")
    amount: Optional[int] = None


class SubscriptionCfg(_Block):
    merchant: str
    service_id: int = Field(alias="serviceId")
    service_number: Optional[str] = Field(default=None, alias="serviceNumber")
    customer_number: Optional[str] = Field(default=None, alias="customerNumber")
    amount: Optional[int] = None


class CashinCfg(_Block):
    service_id: int = Field(alias="serviceId")
    amount: int


class VerifyCfg(_Block):
    merchant: str
    service_id: int = Field(alias="serviceId")
    service_number: str = Field(alias="serviceNumber")


class ValidateCfg(_Block):
    destination: str
    service_id: int = Field(alias="serviceId")


class SmokeTestConfig(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    base_url: str = Field(alias="baseUrl")
    public_key: str = Field(alias="publicKey")
    secret_key: str = Field(alias="secretKey")
    api_version: str = Field(default="3.0.0", alias="apiVersion")

    cashout: Optional[CashoutCfg] = None
    bill: Optional[BillCfg] = None
    topup: Optional[TopupCfg] = None
    voucher: Optional[VoucherCfg] = None
    product: Optional[ProductCfg] = None
    subscription: Optional[SubscriptionCfg] = None
    cashin: Optional[CashinCfg] = None
    verify: Optional[VerifyCfg] = None
    # `validate` is a reserved name on pydantic models, so we rename the
    # Python attribute and keep the wire alias.
    validate_: Optional[ValidateCfg] = Field(default=None, alias="validate")


def resolve_config_path(argv: Sequence[str]) -> Path:
    """Match the Java harness's resolution order: CLI arg -> env var -> ./smoke-test.json."""
    if argv:
        first = argv[0].strip()
        if first:
            return Path(first)
    env = os.environ.get("SMOBILPAY_SMOKE_CONFIG", "").strip()
    if env:
        return Path(env)
    return Path("smoke-test.json")
```

- [ ] **Step 5: Run tests**

```bash
pytest tests/unit/test_smoke_test_config.py -v
```

Expected: all green.

- [ ] **Step 6: Commit**

```bash
git add smoke_test/config.py smoke-test.example.json tests/unit/test_smoke_test_config.py
git commit -m "feat(smoke-test): config schema matching the Java harness JSON shape"
```

---

### Task 23: SmokeRunner — 15 scenarios in same order/names as Java

**Files:**
- Create: `smoke_test/runner.py`

This file has no unit tests of its own: it is exercised by an end-to-end manual run (Task 24) and by parity-diffing against the Java harness output. The scenario *list* is verified to match Java in Task 24.

- [ ] **Step 1: Write `smoke_test/runner.py`**

```python
"""Smoke-test scenarios — Python counterpart of Java SmokeTest.java.

Same ordered scenario list, same RUN/PASS/FAIL/SKIP output format, same exit
codes (0 all-pass / 1 any-fail / 2 config error). Read-only / quote-only —
NEVER calls /v2/collectstd.
"""
from __future__ import annotations

import datetime as dt
import sys
from dataclasses import dataclass
from typing import Callable, Optional

from smobilpay import (
    SmobilpayApiError,
    SmobilpayAuthError,
    SmobilpayClient,
    SmobilpayConfig,
)
from smobilpay.models import (
    AmountType,
    Bill,
    Cashin,
    Cashout,
    PaymentItem,
    Product,
    QuoteRequest,
    Service,
    ServiceType,
    Subscription,
    Topup,
    Voucher,
)
from smoke_test.config import SmokeTestConfig

_SEP = "-" * 70


class _Skip(Exception):
    """Raised inside a scenario to short-circuit it as SKIP."""


@dataclass
class _Counters:
    passed: int = 0
    failed: int = 0
    skipped: int = 0


class SmokeRunner:
    """Runs the smoke scenarios in order, printing the same labels as Java."""

    def __init__(self, cfg: SmokeTestConfig) -> None:
        self._cfg = cfg
        self._counters = _Counters()

    def run(self) -> int:
        client_cfg = SmobilpayConfig(
            base_url=self._cfg.base_url,
            public_key=self._cfg.public_key,
            secret_key=self._cfg.secret_key,
            api_version=self._cfg.api_version,
        )
        self._banner(
            f"Smobilpay smoke test  —  baseUrl={str(client_cfg.base_url).rstrip('/')}"
            f", apiVersion={client_cfg.api_version}"
            f", publicKey={self._redact_key(client_cfg.public_key)}"
        )
        with SmobilpayClient(client_cfg) as client:
            self._run("Ping (auth probe)", lambda: self._ping(client))
            self._run("OAuth 2.0 token refresh", lambda: self._token_refresh(client))
            self._run("Account profile", lambda: self._account(client))
            self._run("Merchant catalog", lambda: self._merchants(client))
            self._run("Service catalog", lambda: self._services(client))
            self._run(
                "Collection — cash-out (discover + quote)", lambda: self._cashout(client)
            )
            self._run("Collection — bill payment (discover + quote)", lambda: self._bill(client))
            self._run(
                "Collection — airtime top-up (discover + quote)", lambda: self._topup(client)
            )
            self._run(
                "Collection — voucher purchase (discover + quote)", lambda: self._voucher(client)
            )
            self._run(
                "Collection — product purchase (discover + quote)", lambda: self._product(client)
            )
            self._run(
                "Collection — subscription top-up (discover + quote)",
                lambda: self._subscription(client),
            )
            self._run(
                "Disbursement — cash-in (discover + quote)", lambda: self._cashin(client)
            )
            self._run(
                "Account validation — verify serviceNumber",
                lambda: self._verify_service_number(client),
            )
            self._run(
                "Account validation — validate destination",
                lambda: self._validate_account(client),
            )
            self._run("History - last 7 days", lambda: self._history(client))

        self._summary()
        return 0 if self._counters.failed == 0 else 1

    # --- scenarios --------------------------------------------------------

    def _ping(self, client: SmobilpayClient) -> None:
        pong = client.verify.ping()
        self._detail(f"server time:    {pong.time}")
        self._detail(f"server version: {pong.version}")
        self._detail(f"nonce echo:     {pong.nonce}")
        self._detail(f"public key:     {pong.key}")

    def _token_refresh(self, client: SmobilpayClient) -> None:
        first = client.tokens.access_token()
        forced = client.tokens.refresh()
        client.verify.ping()
        self._detail(f"first  bearer prefix: {first[:12]}...")
        self._detail(f"forced bearer prefix: {forced[:12]}...")
        self._detail(f"identical: {first == forced}")

    def _account(self, client: SmobilpayClient) -> None:
        a = client.verify.account()
        self._detail(f"agent:           {a.agent_name} (id={a.agent_id})")
        self._detail(f"company:         {a.company_name}")
        self._detail(f"balance:         {a.balance} {a.currency}")
        self._detail(f"daily limit max: {a.limit_max}")
        self._detail(f"limit remaining: {a.limit_remaining}")

    def _merchants(self, client: SmobilpayClient) -> None:
        rows = client.masterdata.merchants()
        self._detail(f"merchants: {len(rows)}")
        for m in rows[:5]:
            self._detail(f"  - {m.merchant} : {m.name} ({m.country}, {m.status.value})")
        if len(rows) > 5:
            self._detail(f"  ...and {len(rows) - 5} more")

    def _services(self, client: SmobilpayClient) -> None:
        rows = client.masterdata.services()
        self._detail(f"services: {len(rows)}")
        by_type: dict[ServiceType, int] = {}
        for s in rows:
            by_type[s.type] = by_type.get(s.type, 0) + 1
        self._detail("distribution by type:")
        for t in sorted(by_type, key=lambda x: x.value):
            self._detail(f"  - {t.value}: {by_type[t]}")
        self._list_of_type(rows, ServiceType.VOUCHER, "VOUCHER services")
        self._list_of_type(rows, ServiceType.SUBSCRIPTION, "SUBSCRIPTION services")
        verifiable = [s for s in rows if s.is_verifiable]
        if verifiable:
            self._detail("verifiable services (isVerifiable=true) — candidates for the 'verify' block:")
            for s in verifiable:
                self._detail(f"  - serviceId={s.serviceid} merchant={s.merchant} title={s.title}")

    def _list_of_type(self, rows: list[Service], t: ServiceType, label: str) -> None:
        matches = [s for s in rows if s.type is t]
        if not matches:
            return
        self._detail(f"{label}:")
        for s in matches:
            self._detail(f"  - serviceId={s.serviceid} merchant={s.merchant} title={s.title}")

    def _cashout(self, client: SmobilpayClient) -> None:
        c = self._cfg.cashout
        if c is None:
            self._skip("no 'cashout' block in config")
        items: list[Cashout] = client.masterdata.cashouts(c.service_id)
        if not items:
            raise RuntimeError(f"no cashout items for serviceId={c.service_id}")
        self._pick_and_quote(client, items[0], c.amount)

    def _bill(self, client: SmobilpayClient) -> None:
        b = self._cfg.bill
        if b is None:
            self._skip("no 'bill' block in config")
        bills: list[Bill] = client.initiate.bills(b.merchant, b.service_id, b.service_number)
        if not bills:
            raise RuntimeError(
                f"no bills for {b.merchant}/{b.service_id}/{b.service_number}"
            )
        bill = bills[0]
        amount = int(bill.amount_local_cur) if bill.amount_local_cur is not None else 0
        self._pick_and_quote(client, bill, amount)

    def _topup(self, client: SmobilpayClient) -> None:
        c = self._cfg.topup
        if c is None:
            self._skip("no 'topup' block in config")
        items: list[Topup] = client.masterdata.topups(c.service_id)
        if not items:
            raise RuntimeError(f"no topup items for serviceId={c.service_id}")
        self._pick_and_quote(client, items[0], c.amount)

    def _voucher(self, client: SmobilpayClient) -> None:
        c = self._cfg.voucher
        if c is None:
            self._skip("no 'voucher' block in config")
        try:
            items: list[Voucher] = client.masterdata.vouchers(c.service_id)
        except SmobilpayApiError as exc:
            if exc.error is not None and exc.error.resp_code == 41004:
                self._skip(
                    f"/v2/voucher rejects serviceId={c.service_id}"
                    " (respCode 41004) even though the catalog labels it VOUCHER"
                )
            raise
        if not items:
            raise RuntimeError(f"no vouchers for serviceId={c.service_id}")
        self._pick_and_quote(client, items[0], self._resolve_amount(items[0], c.amount))

    def _product(self, client: SmobilpayClient) -> None:
        c = self._cfg.product
        if c is None:
            self._skip("no 'product' block in config")
        items: list[Product] = client.masterdata.products(c.service_id)
        if not items:
            raise RuntimeError(f"no products for serviceId={c.service_id}")
        self._pick_and_quote(client, items[0], self._resolve_amount(items[0], c.amount))

    def _subscription(self, client: SmobilpayClient) -> None:
        c = self._cfg.subscription
        if c is None:
            self._skip("no 'subscription' block in config")
        if c.service_number is None and c.customer_number is None:
            self._skip("subscription block needs either 'serviceNumber' or 'customerNumber'")
        subs: list[Subscription] = client.initiate.subscriptions(
            merchant=c.merchant,
            service_id=c.service_id,
            service_number=c.service_number,
            customer_number=c.customer_number,
        )
        if not subs:
            raise RuntimeError(
                f"no subscriptions for {c.merchant}/{c.service_id}"
                f" (serviceNumber={c.service_number}, customerNumber={c.customer_number})"
            )
        self._pick_and_quote(client, subs[0], self._resolve_amount(subs[0], c.amount))

    def _cashin(self, client: SmobilpayClient) -> None:
        c = self._cfg.cashin
        if c is None:
            self._skip("no 'cashin' block in config")
        items: list[Cashin] = client.masterdata.cashins(c.service_id)
        if not items:
            raise RuntimeError(f"no cashin items for serviceId={c.service_id}")
        self._pick_and_quote(client, items[0], c.amount)

    def _verify_service_number(self, client: SmobilpayClient) -> None:
        c = self._cfg.verify
        if c is None:
            self._skip("no 'verify' block in config")
        try:
            ok = client.account_validation.verify_service_number(
                c.merchant, c.service_id, c.service_number
            )
            label = "valid" if ok else "invalid"
            self._detail(f"{c.service_number} for {c.merchant}/{c.service_id} -> {label}")
        except SmobilpayApiError as exc:
            if exc.error is not None and exc.error.resp_code == 40408:
                self._skip(
                    f"service {c.merchant}/{c.service_id} does not support"
                    " pre-payment verification (respCode 40408)"
                )
            raise

    def _validate_account(self, client: SmobilpayClient) -> None:
        c = self._cfg.validate_
        if c is None:
            self._skip("no 'validate' block in config")
        try:
            acct = client.account_validation.validate_account(c.destination, c.service_id)
            self._detail(f"destination: {acct.destination}")
            self._detail(f"status:      {acct.status.value}")
            self._detail(f"name:        {acct.name}")
        except SmobilpayApiError as exc:
            if exc.http_status == 401:
                self._skip(
                    "GET /v2/validate is a restricted endpoint and is not enabled"
                    " for this partner (HTTP 401). Compliance review is required —"
                    " contact your Maviance integration manager."
                )
            raise

    def _history(self, client: SmobilpayClient) -> None:
        today = dt.date.today()
        week_ago = today - dt.timedelta(days=7)
        rows = client.verify.history_by_date_range(week_ago.isoformat(), today.isoformat())
        self._detail(f"range:        {week_ago} -> {today}")
        self._detail(f"transactions: {len(rows)}")
        for s in rows[:3]:
            self._detail(
                f"  - {s.ptn} : {s.status.value}, {s.price_local_cur} {s.local_cur}"
                f", trid={s.trid}"
            )

    # --- helpers ----------------------------------------------------------

    def _pick_and_quote(
        self, client: SmobilpayClient, item: PaymentItem, amount: int
    ) -> None:
        self._detail(
            f"picked: {item.pay_item_id} ({item.name}, {item.amount_type.value},"
            f" local={item.amount_local_cur} {item.local_cur})"
        )
        quote = client.initiate.quote(
            QuoteRequest(amount=amount, pay_item_id=item.pay_item_id)
        )
        self._detail(f"quoteId:        {quote.quote_id}")
        self._detail(f"expiresAt:      {quote.expires_at}")
        self._detail(f"price (local):  {quote.price_local_cur} {quote.local_cur}")
        self._detail(f"price (system): {quote.price_system_cur} {quote.system_cur}")
        self._detail(f"promotion:      {quote.promotion}")
        self._detail("(intentionally NOT calling /v2/collectstd)")

    @staticmethod
    def _resolve_amount(item: PaymentItem, configured: Optional[int]) -> int:
        if configured is not None and configured > 0:
            return configured
        if item.amount_local_cur is not None and item.amount_local_cur >= 1.0:
            return int(item.amount_local_cur)
        raise RuntimeError(
            f"item {item.pay_item_id} has no fixed catalog amount"
            f" (got {item.amount_local_cur}). Set 'amount' in this block of smoke-test.json."
        )

    # --- output -----------------------------------------------------------

    def _run(self, name: str, scenario: Callable[[], None]) -> None:
        print(_SEP)
        print(f"RUN  {name}")
        try:
            scenario()
            self._counters.passed += 1
            print(f"PASS {name}")
        except _Skip as exc:
            self._counters.skipped += 1
            print(f"SKIP {name} - {exc}")
        except SmobilpayAuthError as exc:
            self._counters.failed += 1
            print(
                f"FAIL {name} - auth error (HTTP {exc.http_status}"
                + (f", error={exc.oauth_error}" if exc.oauth_error else "")
                + f"): {exc}"
            )
        except SmobilpayApiError as exc:
            self._counters.failed += 1
            print(f"FAIL {name} - API error (HTTP {exc.http_status})")
            if exc.error is not None:
                self._detail(f"respCode: {exc.error.resp_code}")
                self._detail(f"devMsg:   {exc.error.dev_msg}")
                if exc.error.usr_msg is not None:
                    self._detail(f"usrMsg:   {exc.error.usr_msg}")
                if exc.error.link is not None:
                    self._detail(f"link:     {exc.error.link}")
        except Exception as exc:  # noqa: BLE001 - smoke harness catches everything
            self._counters.failed += 1
            print(f"FAIL {name} - {type(exc).__name__}: {exc}")

    def _skip(self, reason: str) -> None:
        raise _Skip(reason)

    @staticmethod
    def _detail(line: str) -> None:
        print(f"     {line}")

    @staticmethod
    def _banner(message: str) -> None:
        print()
        print("=" * 70)
        print(message)
        print("=" * 70)

    def _summary(self) -> None:
        print(_SEP)
        print(
            f"Summary: {self._counters.passed} passed,"
            f" {self._counters.skipped} skipped,"
            f" {self._counters.failed} failed"
        )
        print(_SEP)

    @staticmethod
    def _redact_key(key: str) -> str:
        if not key or len(key) <= 4:
            return "****"
        return f"{key[:4]}...{key[-2:]}"
```

- [ ] **Step 2: Sanity-check the import**

```bash
python -c "from smoke_test.runner import SmokeRunner; print('ok')"
```

Expected: `ok`.

- [ ] **Step 3: Commit**

```bash
git add smoke_test/runner.py
git commit -m "feat(smoke-test): scenarios mirroring Java SmokeTest in same order and labels"
```

---

### Task 24: `python -m smoke_test` entrypoint + scenario-parity check

**Files:**
- Create: `smoke_test/__main__.py`
- Create: `tests/unit/test_smoke_test_parity.py`

- [ ] **Step 1: Write the entrypoint**

```python
# smoke_test/__main__.py
"""`python -m smoke_test [path]` — run the smoke-test harness.

Path resolution order (matches Java):
  1. First CLI argument
  2. $SMOBILPAY_SMOKE_CONFIG
  3. ./smoke-test.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from pydantic import ValidationError

from smoke_test.config import SmokeTestConfig, resolve_config_path
from smoke_test.runner import SmokeRunner


def main(argv: list[str] | None = None) -> int:
    args = (argv if argv is not None else sys.argv[1:])
    path: Path = resolve_config_path(args)
    if not path.is_file():
        sys.stderr.write(
            f"Configuration error: config file not found at {path.absolute()}."
            " Pass a path as the first argument, set SMOBILPAY_SMOKE_CONFIG,"
            " or create ./smoke-test.json (see smoke-test.example.json).\n"
        )
        return 2
    try:
        cfg = SmokeTestConfig.model_validate(json.loads(path.read_text()))
    except (json.JSONDecodeError, ValidationError) as exc:
        sys.stderr.write(f"Configuration error: could not parse {path.absolute()}: {exc}\n")
        return 2
    return SmokeRunner(cfg).run()


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 2: Write the parity test (lock the scenario list to Java's)**

```python
# tests/unit/test_smoke_test_parity.py
"""Locks the Python scenario list to the Java SmokeTest's list.

If Java drifts, this test will turn red and force us to keep them in sync.
"""
import re
from pathlib import Path

import pytest

EXPECTED_SCENARIOS = [
    "Ping (auth probe)",
    "OAuth 2.0 token refresh",
    "Account profile",
    "Merchant catalog",
    "Service catalog",
    "Collection — cash-out (discover + quote)",
    "Collection — bill payment (discover + quote)",
    "Collection — airtime top-up (discover + quote)",
    "Collection — voucher purchase (discover + quote)",
    "Collection — product purchase (discover + quote)",
    "Collection — subscription top-up (discover + quote)",
    "Disbursement — cash-in (discover + quote)",
    "Account validation — verify serviceNumber",
    "Account validation — validate destination",
    "History - last 7 days",
]


@pytest.mark.unit
def test_python_runner_scenarios_match_expected_order():
    runner_src = (Path(__file__).parents[2] / "smoke_test" / "runner.py").read_text()
    labels = re.findall(r"self\._run\(\s*\"([^\"]+)\"", runner_src)
    assert labels == EXPECTED_SCENARIOS


@pytest.mark.unit
def test_java_smoke_test_scenarios_match_expected_order():
    java_src_path = Path(__file__).parents[3] / "java" / "src" / "samples" / "java" / "org" / "maviance" / "smobilpay" / "samples" / "SmokeTest.java"
    if not java_src_path.is_file():
        pytest.skip(f"Java source not present at {java_src_path}; cross-language parity check skipped")
    java_src = java_src_path.read_text()
    labels = re.findall(r"run\(\s*\"([^\"]+)\"", java_src)
    assert labels == EXPECTED_SCENARIOS
```

- [ ] **Step 3: Run the parity test**

```bash
pytest tests/unit/test_smoke_test_parity.py -v
```

Expected: both tests green (or the Java one skipped if Java sources aren't present on this checkout).

- [ ] **Step 4: Dry-run the entrypoint without a config**

```bash
python -m smoke_test /tmp/does-not-exist.json
echo "exit=$?"
```

Expected: exit 2 with a clear "config file not found" message.

- [ ] **Step 5: Commit**

```bash
git add smoke_test/__main__.py tests/unit/test_smoke_test_parity.py
git commit -m "feat(smoke-test): python -m smoke_test entrypoint and Java-parity scenario lock"
```

---

## Phase 9 — Docs, Docker, env, CI

### Task 25: README rewrite + per-API docs + migration note

**Files:**
- Modify: `README.md` (complete rewrite)
- Create: `docs/api/verify.md`
- Create: `docs/api/masterdata.md`
- Create: `docs/api/account_validation.md`
- Create: `docs/api/initiate.md`
- Create: `docs/api/confirm.md`
- Create: `docs/migration-from-hmac.md`

- [ ] **Step 1: Overwrite `README.md`**

The README follows the Java client's structure. Replace the entire existing file with this content:

```markdown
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

From PyPI once published:

\`\`\`bash
pip install smobilpay-s3p-client
\`\`\`

Or, for local development from a clone of `s3p-clients/python`:

\`\`\`bash
pip install -e ".[dev]"
\`\`\`

## Quick start

The library exposes a single `SmobilpayClient` facade. Construct it once
per application with your partner credentials; it lazily mints and
caches the OAuth 2.0 bearer for the lifetime of the process.

\`\`\`python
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
    bills = client.initiate.bills(merchant="ENEO", service_id=10039, service_number="203157530")
    quote = client.initiate.quote(QuoteRequest(amount=500, pay_item_id=bills[0].pay_item_id))
    print("quoteId:", quote.quote_id)

    # client.confirm.collect(...) is what actually moves money. Wire it up
    # only after end-to-end review with your Maviance integration manager.
\`\`\`

## Authentication

The Smobilpay partner API uses **OAuth 2.0 `client_credentials`** exclusively.
Legacy HMAC request signing is **not** supported.

The client handles token issuance for you:

- On first authenticated request, it POSTs the partner credentials to
  `/oauth/token` and caches the returned bearer.
- Subsequent requests reuse the cached bearer until it is within
  `token_refresh_skew_seconds` of expiry (default 30s).
- A 401 from `/v2/*` invalidates the cache and retries the request once
  with a freshly minted bearer.

The OAuth manager is exposed for diagnostics:

\`\`\`python
client.tokens.access_token()  # current valid bearer (mints if needed)
client.tokens.refresh()       # force a fresh mint
client.tokens.cached_token    # diagnostic view (OAuth2Token | None)
\`\`\`

## API groups

| Attribute | Operations | Spec tag |
|---|---|---|
| `client.verify` | `ping()`, `account()`, `history_by_date_range(from, to)`, `history_by_ptn(ptn)`, `history_by_trid(trid)`, `verify_transaction(ptn)` | Verify |
| `client.masterdata` | `merchants()`, `services()`, `products(service_id=None)`, `vouchers(id)`, `topups(id)`, `cashins(id)`, `cashouts(id)` | Masterdata |
| `client.account_validation` | `verify_service_number(merchant, id, number)`, `validate_account(destination, id)` | Account Validation |
| `client.initiate` | `bills(merchant, id, number)`, `subscriptions(merchant, id, service_number=, customer_number=)`, `quote(QuoteRequest)` | Initiate |
| `client.confirm` | `collect(CollectionRequest)` | Confirm |

Detailed per-operation docs live in [docs/api/](docs/api/) and cross-reference the
OpenAPI spec at [docs/partner-spec/s3p_3.2.0_openapi_specs_partner.yml](docs/partner-spec/s3p_3.2.0_openapi_specs_partner.yml).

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

\`\`\`python
from smobilpay import SmobilpayApiError, SmobilpayAuthError, SmobilpayClient

try:
    client.confirm.collect(request)
except SmobilpayApiError as exc:
    if exc.error is not None and exc.error.resp_code == 40404:
        ...  # quote expired or unknown
    raise
except SmobilpayAuthError:
    ...  # rotate credentials
\`\`\`

## Running the smoke test

The repository ships a smoke-test harness that exercises all 15 partner
scenarios (read-only / quote-only — it never calls `/v2/collectstd`).

1. Copy the example config and fill in your acceptance-environment values:

   \`\`\`bash
   cp smoke-test.example.json smoke-test.json
   $EDITOR smoke-test.json
   \`\`\`

2. Run the harness:

   \`\`\`bash
   make smoke-test
   \`\`\`

3. To diff Python output against the Java client side-by-side, with the
   `s3p-clients` mono-repo checked out and the Java client at
   `../java`:

   \`\`\`bash
   make smoke-test-vs-java
   \`\`\`

Output format and exit codes (0 all-pass, 1 any-fail, 2 config error)
match the Java client byte-for-byte modulo timestamps, identifiers, and
bearer prefixes.

## Comparing to other language clients

This client is one of several partner-facing clients under
`/root/s3p-clients/{python,java,go,php,dart,nodejs}`. The Python and Java
clients are kept in lockstep — same API surface, same smoke-test
configuration shape, same scenario order and labels — so a partner
moving between them needs no mental translation.
```

(The fenced blocks above use escaped backticks `\`\`\`` so you can copy the entire block into `README.md`. After pasting, unescape them.)

- [ ] **Step 2: Write `docs/api/verify.md`**

```markdown
# Verify API group

`client.verify` — operations grouped under the partner spec's `Verify` tag.

| Method | Operation | HTTP | Path |
|---|---|---|---|
| `ping()` | `get-ping` | GET | `/v2/ping` |
| `account()` | `get-agent-account` | GET | `/v2/account` |
| `history_by_date_range(date_from, date_to)` | `payment-history` | GET | `/v2/historystd?dateFrom=&dateTo=` |
| `history_by_ptn(ptn)` | `payment-history` | GET | `/v2/historystd?ptn=` |
| `history_by_trid(trid)` | `payment-history` | GET | `/v2/historystd?trid=` |
| `verify_transaction(ptn)` | `verify-transaction` | GET | `/v2/verifytx?ptn=` |

## ping() -> Ping

Authenticated round-trip probe. Returns the server time, server-emitted
protocol version, the nonce echoed from the request, and the public key
of the caller. Useful for verifying credential setup end to end.

## account() -> Account

Returns the agent profile: agent identity (id, name, address, phone),
collector company info, current balance, and the daily collection limit
(max + remaining; remaining resets at 00:00 UTC).

## history_by_date_range / history_by_ptn / history_by_trid

Three convenience wrappers over the same `/v2/historystd` endpoint with
different query parameters. All return `list[PaymentStatus]`.

## verify_transaction(ptn) -> PaymentStatus

Look up the live status of a previously issued collection by `ptn`.

Spec reference: [docs/partner-spec/s3p_3.2.0_openapi_specs_partner.yml](../partner-spec/s3p_3.2.0_openapi_specs_partner.yml).
```

- [ ] **Step 3: Write `docs/api/masterdata.md`**

```markdown
# Masterdata API group

`client.masterdata` — discovery endpoints used to populate a payment UI.

| Method | Operation | HTTP | Path |
|---|---|---|---|
| `merchants()` | `get-merchant-data` | GET | `/v2/merchant` |
| `services()` | `get-all-services-data` | GET | `/v2/service` |
| `products(service_id=None)` | `get-generic-products` | GET | `/v2/product[?serviceid=]` |
| `vouchers(service_id)` | `get-voucher-products` | GET | `/v2/voucher?serviceid=` |
| `topups(service_id)` | `get-topup-products` | GET | `/v2/topup?serviceid=` |
| `cashins(service_id)` | `get-cashin-products` | GET | `/v2/cashin?serviceid=` |
| `cashouts(service_id)` | `get-cashout-products` | GET | `/v2/cashout?serviceid=` |

`products()` is the only one with an optional `service_id` — the others
require it. Each method returns a list of the corresponding model
(`Product`, `Voucher`, `Topup`, `Cashin`, `Cashout`); all share the
`PaymentItemBase` shape (`pay_item_id`, `amount_type`, `local_cur`,
`name`, `amount_local_cur`, ...).

**Common error code**: `respCode 41004` on `/v2/voucher` when the
service id is not actually a `VOUCHER` type — the smoke test treats this
as a SKIP rather than a FAIL.

Spec reference: [docs/partner-spec/s3p_3.2.0_openapi_specs_partner.yml](../partner-spec/s3p_3.2.0_openapi_specs_partner.yml).
```

- [ ] **Step 4: Write `docs/api/account_validation.md`**

```markdown
# Account Validation API group

`client.account_validation` — pre-payment account checks.

| Method | Operation | HTTP | Path |
|---|---|---|---|
| `verify_service_number(merchant, service_id, service_number)` | `verify-service-number` | GET | `/v2/verify?merchant=&serviceid=&serviceNumber=` |
| `validate_account(destination, service_id)` | `validate-account` | GET | `/v2/validate?destination=&serviceid=` |

## verify_service_number(merchant, service_id, service_number) -> bool

True when the merchant accepts the service number; False on HTTP 404.
Any other 4xx/5xx propagates as `SmobilpayApiError`.

**Common error code**: `respCode 40408` when the service does not
support pre-payment verification — the smoke test treats this as SKIP.

## validate_account(destination, service_id) -> CustomerAccount

Restricted endpoint — many partners receive HTTP 401 here until a
compliance review with Maviance enables the endpoint for them. The
smoke test treats 401 as SKIP for this scenario.

`CustomerAccount.status` is one of `UNKNOWN`, `VALIDATED` (syntax only),
or `VERIFIED` (cross-checked with the service provider).

Spec reference: [docs/partner-spec/s3p_3.2.0_openapi_specs_partner.yml](../partner-spec/s3p_3.2.0_openapi_specs_partner.yml).
```

- [ ] **Step 5: Write `docs/api/initiate.md`**

```markdown
# Initiate API group

`client.initiate` — lookups and quotes that prepare a payment collection.

| Method | Operation | HTTP | Path |
|---|---|---|---|
| `bills(merchant, service_id, service_number)` | `get-bills` | GET | `/v2/bill?merchant=&serviceid=&serviceNumber=` |
| `subscriptions(merchant, service_id, service_number=, customer_number=)` | `search-subscription` | GET | `/v2/subscription?merchant=&serviceid=[&serviceNumber=][&customerNumber=]` |
| `quote(QuoteRequest)` | `quote-standard` | POST | `/v2/quotestd` |

## bills(...) -> list[Bill]

Search for `SEARCHABLE_BILL`-type payment items for a customer's service
number. Returns at least one `Bill` per pending outstanding amount.

## subscriptions(...) -> list[Subscription]

Search for `SUBSCRIPTION`-type payment items. At least one of
`service_number` or `customer_number` must be provided — the wrapper
raises `ValueError` if both are omitted.

## quote(QuoteRequest) -> QuoteResponse

Issue a quote on a specific `pay_item_id` for the given `amount`. The
quote expires at `expires_at`; `client.confirm.collect(...)` must be
called against the quote id before that time.

Spec reference: [docs/partner-spec/s3p_3.2.0_openapi_specs_partner.yml](../partner-spec/s3p_3.2.0_openapi_specs_partner.yml).
```

- [ ] **Step 6: Write `docs/api/confirm.md`**

```markdown
# Confirm API group

`client.confirm` — executes a payment collection against a quote.

| Method | Operation | HTTP | Path |
|---|---|---|---|
| `collect(CollectionRequest)` | `confirm-transaction` | POST | `/v2/collectstd` |

## collect(CollectionRequest) -> CollectionResponse

Executes the collection. **This is the only endpoint that moves money**;
the smoke harness intentionally never calls it.

Required `CollectionRequest` fields:

- `quote_id` — from a prior `client.initiate.quote(...)` call.
- `customer_phonenumber` — international format, digits only, no leading
  `+`. E.g. `237699999999`.
- `customer_emailaddress` — for regulatory compliance.

Conditionally required (per the originating `Service` definition):

- `customer_name` when `service.is_req_customer_name`.
- `customer_address` when `service.is_req_customer_address`.
- `customer_number` when `service.is_req_customer_number`.
- `service_number` when `service.is_req_service_number`.

Optional:

- `trid` — your own external transaction reference. The API does **not**
  enforce uniqueness; you do.
- `tag` — free-form, max 50 chars, echoed in `PaymentStatus`.
- `callback_url`, `cdata` — webhook URL / extended payload.

**Status semantics**: when `x-api-version: 3.0.0` is set (the library
default), a server-side `SUCCESS` is rewritten to `PENDING`. Use
`client.verify.verify_transaction(ptn)` or your registered callback to
observe the final status.

Spec reference: [docs/partner-spec/s3p_3.2.0_openapi_specs_partner.yml](../partner-spec/s3p_3.2.0_openapi_specs_partner.yml).
```

- [ ] **Step 7: Write `docs/migration-from-hmac.md`**

```markdown
# Migrating from the HMAC-based Python client

The previous version of this client signed every request with
`s3pAuth` HMAC-SHA1. The partner v3.2.0 spec **drops HMAC entirely** in
favour of OAuth 2.0 `client_credentials`. There is no transition
window; the new client cannot speak the old protocol.

## What changed

- `s3_api_auth.py`, `configuration.py`, `services/*`, `models/*` are gone.
- All endpoints sit under one facade: `SmobilpayClient`. See the README
  for the new surface.
- Credentials are still issued by Maviance support as a `publicKey` /
  `secretKey` pair. They are now used as **HTTP Basic** at
  `POST /oauth/token` instead of as an HMAC key.
- Required environment variables:
  - `SMOBILPAY_BASE_URL`
  - `SMOBILPAY_PUBLIC_KEY`
  - `SMOBILPAY_SECRET_KEY`
  - `SMOBILPAY_API_VERSION` (optional, defaults to `3.0.0`)

## Calling site changes

Before:

\`\`\`python
from services.account_service import AccountService

account_service = AccountService()
account = account_service.fetch_account_info()
\`\`\`

After:

\`\`\`python
from smobilpay import SmobilpayClient, SmobilpayConfig

config = SmobilpayConfig(
    base_url=os.environ["SMOBILPAY_BASE_URL"],
    public_key=os.environ["SMOBILPAY_PUBLIC_KEY"],
    secret_key=os.environ["SMOBILPAY_SECRET_KEY"],
)
with SmobilpayClient(config) as client:
    account = client.verify.account()
\`\`\`

Field names on the returned model are now `snake_case` (e.g.
`agent_name` instead of `agentName`); pydantic still accepts both
through aliasing, so JSON parsed via `model_validate({...})` works on
either casing.

## Getting credentials

Same process as before — talk to your Maviance integration manager. The
same `publicKey` / `secretKey` pair you had for HMAC will work for
OAuth 2.0 against the v3.2.0 partner API. If you need a fresh pair,
support@smobilpay.com.
```

- [ ] **Step 8: Commit**

```bash
git add README.md docs/api/ docs/migration-from-hmac.md
git commit -m "docs: rewrite README + per-API-group docs + HMAC migration note"
```

---

### Task 26: Refresh `.env.example` + Dockerfile + CI workflow

**Files:**
- Modify: `.env.example` (rewrite)
- Modify: `Dockerfile` (rewrite)
- Modify: `.github/workflows/*.yml` (refresh)

- [ ] **Step 1: Rewrite `.env.example`**

```bash
# Smobilpay S3P API credentials (OAuth 2.0)
# Issued by Maviance support during partner onboarding.

SMOBILPAY_BASE_URL=https://api.acceptance.example.invalid
SMOBILPAY_PUBLIC_KEY=placeholder_public_key
SMOBILPAY_SECRET_KEY=placeholder_secret_key

# Optional. Defaults to 3.0.0 — the value mandated by the v3.2.0 partner spec.
SMOBILPAY_API_VERSION=3.0.0
```

- [ ] **Step 2: Rewrite `Dockerfile`**

```dockerfile
# Smobilpay S3P Python client — runnable container.
# Builds the package and runs the smoke-test harness.
FROM python:3.11-slim

WORKDIR /app

# Install build deps + the package in editable mode.
COPY pyproject.toml README.md ./
COPY src ./src
COPY smoke_test ./smoke_test
RUN pip install --no-cache-dir -e ".[dev]"

# Smoke-test entrypoint. Mount a smoke-test.json at /app/smoke-test.json
# or pass a path via the SMOBILPAY_SMOKE_CONFIG env var.
ENV SMOBILPAY_SMOKE_CONFIG=/app/smoke-test.json
ENTRYPOINT ["python", "-m", "smoke_test"]
```

- [ ] **Step 3: Inspect the existing GitHub workflow**

```bash
ls .github/workflows/
cat .github/workflows/*.yml
```

The existing workflow is the legacy CI for the HMAC version. Decide based on what you see:

- If it tries to run the deleted `main.py` or `services/*`: replace it (Step 4).
- If it is a simple `pytest` runner against a different layout: replace it too.

- [ ] **Step 4: Replace the CI workflow with the OAuth2 layout's gates**

Create or overwrite a single workflow file at `.github/workflows/ci.yml`:

```yaml
name: CI

on:
  push:
    branches: [master, main]
  pull_request:

jobs:
  test:
    runs-on: ubuntu-latest
    strategy:
      fail-fast: false
      matrix:
        python-version: ["3.9", "3.10", "3.11", "3.12"]
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: ${{ matrix.python-version }}
      - name: Install
        run: |
          python -m pip install --upgrade pip
          pip install -e ".[dev]"
      - name: Lint
        run: ruff check src tests smoke_test
      - name: Format check
        run: black --check src tests smoke_test
      - name: Type check
        run: mypy --strict src/smobilpay
      - name: Security scan
        run: bandit -r src/smobilpay
      - name: Test
        run: pytest --cov=smobilpay --cov-report=term-missing --cov-fail-under=85
```

Remove any other workflow files that reference the deleted legacy code paths.

- [ ] **Step 5: Verify local quality gates still pass**

```bash
make lint type-check security test
```

Expected: all green, coverage ≥ 85%.

- [ ] **Step 6: Commit**

```bash
git add .env.example Dockerfile .github/workflows/
git commit -m "chore: refresh .env.example, Dockerfile, and CI workflow for OAuth2 layout"
```

---

## Acceptance — final checklist

Before opening the PR for `feat/oauth2-rebuild`:

- [ ] `make lint type-check security test` — green, coverage ≥ 85 %.
- [ ] `python -m smoke_test` against the acceptance environment — all 15 scenarios PASS or SKIP, none FAIL.
- [ ] `make smoke-test-vs-java` — `diff` between Python and Java output is clean modulo timestamps, identifiers, and bearer prefixes.
- [ ] `pip install -e .` followed by `python -c "import smobilpay; print(smobilpay.__version__)"` prints `0.1.0`.
- [ ] `grep -ri "HMAC\|s3pAuth\|sha1\|hmac" src/ smoke_test/ docs/api/ README.md` returns no matches (only `docs/migration-from-hmac.md` is allowed to mention HMAC).
- [ ] `git ls-files` shows no remaining `services/`, `models/` (top-level), `s3_api_auth.py`, `configuration.py`, `main.py`, `requirements.txt`, `docs/Model/`, `docs/Api/` paths.

---

## Self-review notes (filled during plan write-up)

- **Spec coverage:** Every section in `2026-05-27-s3p-python-oauth2-rebuild-design.md` has a corresponding task — scaffold (T1–3), exceptions (T4), config (T5), common models (T6), auth (T7–8), transport (T9), domain models (T10–14), API groups (T15–19), facade + integration (T20–21), smoke harness (T22–24), docs (T25), env/Dockerfile/CI (T26).
- **Placeholder scan:** None — every step has either complete code, a complete shell snippet, or an exact verification command with expected output.
- **Type consistency:** `SmobilpayConfig`, `OAuth2TokenManager`, `HttpTransport`, every API group, the facade, and every model use the same method/property names from first definition through last reference. `pay_item_id`, `amount_type`, `local_cur` appear identically across all `PaymentItem` subclasses, the `PaymentItem` protocol, the smoke runner, and the docs.
- **Privacy of `_PaymentItemBase`:** The leading underscore is conventional only; subclasses (`Bill`, `Subscription`) intentionally import it. This is acceptable for a single internal package.
- **`pick_localized` correction:** Task 6 was corrected mid-flight after re-reading the partner OpenAPI schema — `i18nText` is a `{language, localText}` pair, not a language-keyed dict.








