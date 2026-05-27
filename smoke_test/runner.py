"""Smoke-test scenarios — Python counterpart of Java SmokeTest.java.

Same ordered scenario list, same RUN/PASS/FAIL/SKIP output format, same exit
codes (0 all-pass / 1 any-fail / 2 config error).

By default the harness is quote-only and never calls /v2/collectstd. The
cash-in scenario opts into a real POST /v2/collectstd when
`cashin.collect=true` (with `customerPhonenumber`, `customerEmailaddress`,
`serviceNumber` provided) — this MOVES MONEY on the configured environment.
"""
from __future__ import annotations

import datetime as dt
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import cast

from smobilpay import (
    SmobilpayApiError,
    SmobilpayAuthError,
    SmobilpayClient,
    SmobilpayConfig,
)
from smobilpay.models import (
    Bill,
    Cashin,
    Cashout,
    CollectionRequest,
    CollectionResponse,
    PaymentItem,
    Product,
    QuoteRequest,
    QuoteResponse,
    Service,
    ServiceType,
    Subscription,
    Topup,
    Voucher,
)
from smoke_test.config import CashinCfg, SmokeTestConfig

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
            will_collect = self._cfg.cashin is not None and self._cfg.cashin.collect
            cashin_label = (
                "Disbursement — cash-in (discover + quote + collect)"
                if will_collect
                else "Disbursement — cash-in (discover + quote)"
            )
            self._run(cashin_label, lambda: self._cashin(client))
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
        assert c is not None
        items: list[Cashout] = client.masterdata.cashouts(c.service_id)
        if not items:
            raise RuntimeError(f"no cashout items for serviceId={c.service_id}")
        self._pick_and_quote(client, cast(PaymentItem, items[0]), c.amount)

    def _bill(self, client: SmobilpayClient) -> None:
        b = self._cfg.bill
        if b is None:
            self._skip("no 'bill' block in config")
        assert b is not None
        bills: list[Bill] = client.initiate.bills(b.merchant, b.service_id, b.service_number)
        if not bills:
            raise RuntimeError(
                f"no bills for {b.merchant}/{b.service_id}/{b.service_number}"
            )
        bill = bills[0]
        amount = int(bill.amount_local_cur) if bill.amount_local_cur is not None else 0
        self._pick_and_quote(client, cast(PaymentItem, bill), amount)

    def _topup(self, client: SmobilpayClient) -> None:
        c = self._cfg.topup
        if c is None:
            self._skip("no 'topup' block in config")
        assert c is not None
        items: list[Topup] = client.masterdata.topups(c.service_id)
        if not items:
            raise RuntimeError(f"no topup items for serviceId={c.service_id}")
        self._pick_and_quote(client, cast(PaymentItem, items[0]), c.amount)

    def _voucher(self, client: SmobilpayClient) -> None:
        c = self._cfg.voucher
        if c is None:
            self._skip("no 'voucher' block in config")
        assert c is not None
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
        chosen = cast(PaymentItem, items[0])
        self._pick_and_quote(client, chosen, self._resolve_amount(chosen, c.amount))

    def _product(self, client: SmobilpayClient) -> None:
        c = self._cfg.product
        if c is None:
            self._skip("no 'product' block in config")
        assert c is not None
        items: list[Product] = client.masterdata.products(c.service_id)
        if not items:
            raise RuntimeError(f"no products for serviceId={c.service_id}")
        chosen = cast(PaymentItem, items[0])
        self._pick_and_quote(client, chosen, self._resolve_amount(chosen, c.amount))

    def _subscription(self, client: SmobilpayClient) -> None:
        c = self._cfg.subscription
        if c is None:
            self._skip("no 'subscription' block in config")
        assert c is not None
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
        chosen = cast(PaymentItem, subs[0])
        self._pick_and_quote(client, chosen, self._resolve_amount(chosen, c.amount))

    def _cashin(self, client: SmobilpayClient) -> None:
        c = self._cfg.cashin
        if c is None:
            self._skip("no 'cashin' block in config")
        assert c is not None
        if c.collect:
            # All three fields are required when collecting.
            if not (c.customer_phonenumber and c.customer_phonenumber.strip()):
                raise RuntimeError(
                    "'cashin.collect' is true but 'cashin.customerPhonenumber' is missing"
                )
            if not (c.customer_emailaddress and c.customer_emailaddress.strip()):
                raise RuntimeError(
                    "'cashin.collect' is true but 'cashin.customerEmailaddress' is missing"
                )
            if not (c.service_number and c.service_number.strip()):
                raise RuntimeError(
                    "'cashin.collect' is true but 'cashin.serviceNumber' is missing"
                )
        items: list[Cashin] = client.masterdata.cashins(c.service_id)
        if not items:
            raise RuntimeError(f"no cashin items for serviceId={c.service_id}")
        item = cast(PaymentItem, items[0])
        quote = self._quote_only(client, item, c.amount)
        if c.collect:
            self._collect_and_report(client, quote, c)
        else:
            self._detail("(intentionally NOT calling /v2/collectstd)")

    def _verify_service_number(self, client: SmobilpayClient) -> None:
        c = self._cfg.verify
        if c is None:
            self._skip("no 'verify' block in config")
        assert c is not None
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
        assert c is not None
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
        # Server expects ISO 8601 datetime, not bare date. Send midnight UTC.
        rows = client.verify.history_by_date_range(
            f"{week_ago.isoformat()}T00:00:00Z",
            f"{today.isoformat()}T23:59:59Z",
        )
        self._detail(f"range:        {week_ago} -> {today}")
        self._detail(f"transactions: {len(rows)}")
        for s in rows[:30]:
            self._detail(
                f"  - {s.ptn} : {s.status.value}, {s.price_local_cur} {s.local_cur}"
                f", trid={s.trid}"
            )

    # --- helpers ----------------------------------------------------------

    def _pick_and_quote(
        self, client: SmobilpayClient, item: PaymentItem, amount: int
    ) -> None:
        """Quote-only path used by every scenario except cashin's collect mode."""
        self._quote_only(client, item, amount)
        self._detail("(intentionally NOT calling /v2/collectstd)")

    def _quote_only(
        self, client: SmobilpayClient, item: PaymentItem, amount: int
    ) -> QuoteResponse:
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
        return quote

    def _collect_and_report(
        self,
        client: SmobilpayClient,
        quote: QuoteResponse,
        cashin: CashinCfg,
    ) -> None:
        trid = f"python-smoke-{time.time_ns() // 1_000_000}"
        # Type-narrowing: the three fields are guaranteed non-blank by the
        # caller's pre-condition checks.
        assert cashin.customer_phonenumber is not None
        assert cashin.customer_emailaddress is not None
        assert cashin.service_number is not None
        request = CollectionRequest(
            quote_id=quote.quote_id,
            customer_phonenumber=cashin.customer_phonenumber,
            customer_emailaddress=cashin.customer_emailaddress,
            service_number=cashin.service_number,
            trid=trid,
        )
        self._detail(
            f"POST /v2/collectstd  trid={trid}"
            f"  customerPhonenumber={cashin.customer_phonenumber}"
            f"  serviceNumber={cashin.service_number}"
        )
        resp: CollectionResponse = client.confirm.collect(request)
        self._detail(f"status:         {resp.status.value}")
        self._detail(f"ptn:            {resp.ptn}")
        self._detail(f"receiptNumber:  {resp.receipt_number}")
        self._detail(f"veriCode:       {resp.veri_code}")
        self._detail(f"price (local):  {resp.price_local_cur} {resp.local_cur}")
        self._detail(f"price (system): {resp.price_system_cur} {resp.system_cur}")
        self._detail(f"agentBalance:   {resp.agent_balance}")
        self._detail(f"trid:           {resp.trid}")
        self._detail(f"timestamp:      {resp.timestamp}")

    @staticmethod
    def _resolve_amount(item: PaymentItem, configured: int | None) -> int:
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
        except Exception as exc:  # smoke harness intentionally catches everything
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
