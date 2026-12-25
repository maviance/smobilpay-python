import pytest
from pydantic import ValidationError

from smobilpay.models import (
    AccountStatus,
    CollectionRequest,
    CollectionResponse,
    Commission,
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
        from pydantic import ValidationError

        with pytest.raises(ValidationError):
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

    def test_numbers_become_strings(self, load_fixture):
        numbers = {"ptn": 1, "receiptNumber": 2, "veriCode": 3, "trid": 4, "payItemId": 5}
        c = CollectionResponse.model_validate({**load_fixture("collection_response"), **numbers})
        assert (c.ptn, c.receipt_number, c.veri_code, c.trid, c.pay_item_id) == tuple("12345")

    @pytest.mark.parametrize("field", ["ptn", "status"])
    def test_boolean_is_rejected(self, load_fixture, field):
        with pytest.raises(ValidationError):
            CollectionResponse.model_validate({**load_fixture("collection_response"), field: True})


@pytest.mark.unit
class TestPaymentStatus:
    def test_parses(self, load_fixture):
        s = PaymentStatus.model_validate(load_fixture("payment_status"))
        assert s.ptn == "PTN-0001"
        assert s.status is PaymentStatusType.SUCCESS
        assert s.trid == "client-tx-1"
        assert s.error_code == 0
        assert s.clearing_date == "2026-05-28"

    def test_null_error_code_accepted(self, load_fixture):
        # Real partner responses sometimes set errorCode to null for SUCCESS rows.
        payload = load_fixture("payment_status")
        payload["errorCode"] = None
        s = PaymentStatus.model_validate(payload)
        assert s.error_code is None

    @pytest.mark.parametrize("wire,parsed", [(703202, 703202), ("703202", 703202), ("E-7", "E-7")])
    def test_error_code_may_be_a_number_or_a_string(self, load_fixture, wire, parsed):
        payload = {**load_fixture("payment_status"), "errorCode": wire}
        assert PaymentStatus.model_validate(payload).error_code == parsed

    @pytest.mark.parametrize("field,value", [("ptn", True), ("errorCode", 1.5)])
    def test_wrong_type_is_still_rejected(self, load_fixture, field, value):
        with pytest.raises(ValidationError):
            PaymentStatus.model_validate({**load_fixture("payment_status"), field: value})

    def test_null_fields_and_string_prices_accepted(self, load_fixture):
        payload = load_fixture("payment_status")
        payload.update(dict.fromkeys(["trid", "pin", "tag", "clearingDate", "payItemId"]))
        payload["priceLocalCur"] = "1234.00"
        s = PaymentStatus.model_validate(payload)
        assert s.trid is None
        assert s.price_local_cur == 1234.0

    def test_commission_is_optional(self, load_fixture):
        payload = load_fixture("payment_status")
        assert PaymentStatus.model_validate(payload).commission is None
        payload["commission"] = {"earnings": 2.5, "currency": "XAF"}
        s = PaymentStatus.model_validate(payload)
        assert s.commission == Commission(earnings=2.5, currency="XAF")

    @pytest.mark.parametrize(
        "status",
        [
            "PENDING",
            "SUCCESS",
            "ERRORED",
            "REVERSED",
            "DEBITED",
            "INPROCESS",
            "UNDERINVESTIGATION",
            "ERROREDREFUNDED",
        ],
    )
    def test_known_statuses(self, load_fixture, status):
        payload = {**load_fixture("payment_status"), "status": status}
        assert PaymentStatus.model_validate(payload).status.value == status

    def test_new_status_becomes_unknown(self, load_fixture):
        payload = {**load_fixture("payment_status"), "status": "BRANDNEW"}
        assert PaymentStatus.model_validate(payload).status is PaymentStatusType.UNKNOWN

    @pytest.mark.parametrize("status", [None, 1, ["SUCCESS"]])
    def test_status_that_is_not_a_string_is_rejected(self, load_fixture, status):
        with pytest.raises(ValidationError):
            PaymentStatus.model_validate({**load_fixture("payment_status"), "status": status})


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
