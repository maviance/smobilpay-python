"""PaymentStatus — used by /v2/verifytx and /v2/historystd responses."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, StrictStr

from smobilpay.models.collection import StatusField
from smobilpay.models.common import CurrencyCode


class Commission(BaseModel):
    """Commission earned; only present when the feature is enabled for the service."""

    model_config = ConfigDict(
        frozen=True, populate_by_name=True, extra="ignore", hide_input_in_errors=True
    )

    earnings: float
    currency: CurrencyCode


class PaymentStatus(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        populate_by_name=True,
        extra="ignore",
        hide_input_in_errors=True,
        coerce_numbers_to_str=True,  # the server passes some core values on as numbers
    )

    ptn: str
    serviceid: str
    merchant: str
    timestamp: str
    receipt_number: str = Field(alias="receiptNumber")
    veri_code: str = Field(alias="veriCode")
    clearing_date: str | None = Field(default=None, alias="clearingDate")
    trid: str | None = None
    price_local_cur: float = Field(alias="priceLocalCur")
    price_system_cur: float = Field(alias="priceSystemCur")
    local_cur: CurrencyCode = Field(alias="localCur")
    system_cur: CurrencyCode = Field(alias="systemCur")
    pin: str | None = None
    status: StatusField
    pay_item_id: str | None = Field(default=None, alias="payItemId")
    pay_item_descr: str | None = Field(default=None, alias="payItemDescr")
    error_code: int | StrictStr | None = Field(
        default=None, alias="errorCode", union_mode="left_to_right"
    )
    tag: str | None = Field(default=None, max_length=50)
    commission: Commission | None = None
