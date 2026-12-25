"""Subscription payment item."""

from __future__ import annotations

from pydantic import Field

from smobilpay.models.payment_item import _PaymentItemBase


class Subscription(_PaymentItemBase):
    service_number: str = Field(alias="serviceNumber")
    customer_reference: str | None = Field(default=None, alias="customerReference")
    customer_name: str | None = Field(default=None, alias="customerName")
    customer_number: str | None = Field(default=None, alias="customerNumber")
    start_date: str | None = Field(default=None, alias="startDate")
    due_date: str | None = Field(default=None, alias="dueDate")
    end_date: str | None = Field(default=None, alias="endDate")
