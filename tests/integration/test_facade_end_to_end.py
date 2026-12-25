"""End-to-end integration test.

Mirrors the smoke-test scenarios (read-only / quote-only) but offline
against a respx-mocked partner. Confirms the facade wires up correctly
and the OAuth2 + transport + API layers compose as expected.
"""

from __future__ import annotations

import httpx
import pytest
import respx

from smobilpay import SmobilpayClient, SmobilpayConfig
from smobilpay.models import PaymentStatusType, QuoteRequest


@pytest.fixture
def cfg() -> SmobilpayConfig:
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
def test_full_quote_only_flow(cfg: SmobilpayConfig, load_fixture) -> None:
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

            # Token refresh round-trip — second mint hits /oauth/token again.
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
