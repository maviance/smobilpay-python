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
        # Inherited from _PaymentItemBase:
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

    def test_bill_without_name_accepted(self):
        # Real partner responses omit `name` from Bill entries.
        b = Bill.model_validate(
            {
                "serviceid": 1,
                "merchant": "X",
                "payItemId": "P",
                "amountType": "FIXED",
                "localCur": "XAF",
                # NO "name" field — must still parse
                "billType": "REGULAR",
                "penaltyAmount": 0.0,
                "payOrder": 0,
                "serviceNumber": "S",
            }
        )
        assert b.name is None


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
