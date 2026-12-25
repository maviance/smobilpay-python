"""PaymentStatus — used by /v2/verifytx and /v2/historystd responses."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from smobilpay.models.collection import PaymentStatusType
from smobilpay.models.common import CurrencyCode


class PaymentStatus(BaseModel):
    model_config = ConfigDict(frozen=True, populate_by_name=True, extra="ignore")

    ptn: str
    serviceid: str
    merchant: str
    timestamp: str
    receipt_number: str = Field(alias="receiptNumber")
    veri_code: str = Field(alias="veriCode")
    clearing_date: str | None = Field(default=None, alias="clearingDate")
    trid: str
    price_local_cur: float = Field(alias="priceLocalCur")
    price_system_cur: float = Field(alias="priceSystemCur")
    local_cur: CurrencyCode = Field(alias="localCur")
    system_cur: CurrencyCode = Field(alias="systemCur")
    pin: str | None = None
    status: PaymentStatusType
    pay_item_id: str | None = Field(default=None, alias="payItemId")
    pay_item_descr: str | None = Field(default=None, alias="payItemDescr")
    error_code: int | None = Field(default=None, alias="errorCode")
    tag: str | None = Field(default=None, max_length=50)
