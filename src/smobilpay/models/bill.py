"""Bill payment item + BillType enum."""

from __future__ import annotations

from enum import Enum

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
    bill_number: str | None = Field(default=None, alias="billNumber")
    customer_number: str | None = Field(default=None, alias="customerNumber")
    bill_month: str | None = Field(default=None, alias="billMonth")
    bill_year: str | None = Field(default=None, alias="billYear")
    bill_date: str | None = Field(default=None, alias="billDate")
    bill_due_date: str | None = Field(default=None, alias="billDueDate")
