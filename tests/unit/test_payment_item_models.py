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
