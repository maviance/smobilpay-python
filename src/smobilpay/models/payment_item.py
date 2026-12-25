"""Payment-item family: Product, Voucher, Topup, Cashin, Cashout.

`Bill` and `Subscription` extend the base in `bill.py` and `subscription.py`.
"""

from __future__ import annotations

from enum import Enum
from typing import Protocol, runtime_checkable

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
    name: str | None
    amount_local_cur: float | None


class _PaymentItemBase(BaseModel):
    model_config = ConfigDict(
        frozen=True, populate_by_name=True, extra="ignore", hide_input_in_errors=True
    )

    serviceid: int
    merchant: str
    pay_item_id: str = Field(alias="payItemId")
    pay_item_descr: str | None = Field(default=None, alias="payItemDescr")
    amount_type: AmountType = Field(alias="amountType")
    local_cur: CurrencyCode = Field(alias="localCur")
    name: str | None = None  # Bill responses omit it
    amount_local_cur: float | None = Field(default=None, alias="amountLocalCur")
    description: str | None = None
    opt_strg: str | None = Field(default=None, alias="optStrg")
    opt_nmb: float | None = Field(default=None, alias="optNmb")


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
