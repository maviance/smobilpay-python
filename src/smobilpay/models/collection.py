"""Collection request + response."""

from __future__ import annotations

from enum import Enum
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field

from smobilpay.models.common import CurrencyCode


class PaymentStatusType(str, Enum):
    """Status of a payment as reported by the core system.

    PENDING, DEBITED, INPROCESS, UNDERINVESTIGATION, and UNKNOWN are not final:
    keep polling /v2/verifytx. UNKNOWN stands for any value this version of the
    library does not know.
    """

    REVERSED = "REVERSED"
    PENDING = "PENDING"
    ERRORED = "ERRORED"
    SUCCESS = "SUCCESS"
    DEBITED = "DEBITED"
    INPROCESS = "INPROCESS"
    UNDERINVESTIGATION = "UNDERINVESTIGATION"
    ERROREDREFUNDED = "ERROREDREFUNDED"
    UNKNOWN = "UNKNOWN"

    @classmethod
    def _missing_(cls, value: object) -> PaymentStatusType | None:
        return cls.UNKNOWN if isinstance(value, str) else None


def _reject_number(value: object) -> object:
    # pydantic 2.6 applies `coerce_numbers_to_str` to enums too: 1 would become UNKNOWN.
    if isinstance(value, (int, float)):
        raise ValueError("must be a string")
    return value


StatusField = Annotated[PaymentStatusType, BeforeValidator(_reject_number)]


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
    model_config = ConfigDict(
        frozen=True,
        populate_by_name=True,
        extra="ignore",
        hide_input_in_errors=True,
        coerce_numbers_to_str=True,  # the server passes some core values on as numbers
    )

    ptn: str = Field(pattern=r"\S")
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
    status: StatusField
    pay_item_id: str | None = Field(default=None, alias="payItemId")
    pay_item_descr: str | None = Field(default=None, alias="payItemDescr")
    tag: str | None = Field(default=None, max_length=50)
