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
