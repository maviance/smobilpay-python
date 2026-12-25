"""Collection request + response."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field

from smobilpay.models.common import CurrencyCode


class PaymentStatusType(str, Enum):
    REVERSED = "REVERSED"
    PENDING = "PENDING"
    ERRORED = "ERRORED"
    SUCCESS = "SUCCESS"


class CollectionRequest(BaseModel):
    model_config = ConfigDict(frozen=True, populate_by_name=True, extra="forbid")

    quote_id: str = Field(alias="quoteId")
    customer_phonenumber: str = Field(alias="customerPhonenumber")
    customer_emailaddress: str = Field(alias="customerEmailaddress")
    customer_name: str | None = Field(default=None, alias="customerName")
    customer_address: str | None = Field(default=None, alias="customerAddress")
    customer_number: str | None = Field(default=None, alias="customerNumber")
    service_number: str | None = Field(default=None, alias="serviceNumber")
    trid: str | None = None
    tag: str | None = Field(default=None, max_length=50)
    callback_url: str | None = Field(default=None, alias="callbackUrl", max_length=255)
    cdata: str | None = None


class CollectionResponse(BaseModel):
    model_config = ConfigDict(frozen=True, populate_by_name=True, extra="ignore")

    ptn: str
    timestamp: str
    agent_balance: float = Field(alias="agentBalance")
    receipt_number: str = Field(alias="receiptNumber")
    veri_code: str = Field(alias="veriCode")
    price_local_cur: float = Field(alias="priceLocalCur")
    price_system_cur: float = Field(alias="priceSystemCur")
    local_cur: CurrencyCode = Field(alias="localCur")
    system_cur: CurrencyCode = Field(alias="systemCur")
    trid: str | None = None
    pin: str | None = None
    status: PaymentStatusType
    pay_item_id: str | None = Field(default=None, alias="payItemId")
    pay_item_descr: str | None = Field(default=None, alias="payItemDescr")
    tag: str | None = Field(default=None, max_length=50)
