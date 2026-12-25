"""Unit tests for the smoke-test harness output."""

from __future__ import annotations

import httpx
import pytest
import respx

from smoke_test.config import SmokeTestConfig
from smoke_test.runner import SmokeRunner


def _run(scenario: str, **blocks: object) -> int:
    cfg = SmokeTestConfig.model_validate(
        {
            "baseUrl": "https://api.example.invalid",
            "publicKey": "pub",
            "secretKey": "SECRET_KEY",
            "validate": {"destination": "237677389120", "serviceId": 20053},
            **blocks,
        }
    )
    return SmokeRunner(cfg, only=[scenario]).run()


def _ok_token() -> httpx.Response:
    return httpx.Response(200, json={"access_token": "eyJBEARER", "expires_in": 3600})


@pytest.mark.unit
def test_token_refresh_prints_no_part_of_the_bearer(load_fixture, capsys):
    with respx.mock(base_url="https://api.example.invalid") as mock:
        mock.post("/oauth/token").mock(return_value=_ok_token())
        mock.get("/v2/ping").mock(
            return_value=httpx.Response(200, json=load_fixture("ping_response"))
        )
        assert _run("token refresh") == 0
    out = capsys.readouterr().out
    assert "PASS OAuth 2.0 token refresh" in out
    assert "eyJ" not in out
    assert "SECRET" not in out


@pytest.mark.unit
def test_voucher_pin_is_never_printed(load_fixture, capsys):
    row = load_fixture("payment_status")
    rows = [{**row, "pin": "4711-0815"}, {**row, "pin": None}]
    with respx.mock(base_url="https://api.example.invalid") as mock:
        mock.post("/oauth/token").mock(return_value=_ok_token())
        mock.get("/v2/historystd").mock(return_value=httpx.Response(200, json=rows))
        assert _run("history") == 0
    out = capsys.readouterr().out
    assert "4711" not in out
    pins = [line.split("=")[1] for line in out.splitlines() if line.strip().startswith("pin ")]
    assert pins == [" REDACTED", " empty"]
    assert "'PTN-0001'" in out


@pytest.mark.unit
def test_failed_collect_prints_that_the_payment_may_have_been_executed(load_fixture, capsys):
    cashin = {
        "serviceId": 20052,
        "amount": 1000,
        "collect": True,
        "customerPhonenumber": "237699999999",
        "customerEmailaddress": "c@example.invalid",
        "serviceNumber": "237699999999",
    }
    with respx.mock(base_url="https://api.example.invalid") as mock:
        mock.post("/oauth/token").mock(return_value=_ok_token())
        mock.get("/v2/cashin").mock(
            return_value=httpx.Response(200, json=[load_fixture("cashout_response")])
        )
        mock.post("/v2/quotestd").mock(
            return_value=httpx.Response(200, json=load_fixture("quote_response"))
        )
        mock.post("/v2/collectstd").mock(return_value=httpx.Response(504))
        assert _run("cash-in", cashin=cashin) == 1
    out = capsys.readouterr().out
    assert "HTTP 504" in out
    assert "payment may have been executed: check /v2/verifytx by trid" in out


@pytest.mark.unit
def test_validate_not_enabled_for_partner_is_skipped(capsys):
    with respx.mock(base_url="https://api.example.invalid") as mock:
        mock.post("/oauth/token").mock(return_value=_ok_token())
        mock.get("/v2/validate").mock(return_value=httpx.Response(401))
        assert _run("validate destination") == 0
    assert "SKIP Account validation" in capsys.readouterr().out
