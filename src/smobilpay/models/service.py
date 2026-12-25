"""Service model + ServiceType + ServiceStatus enums."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field

from smobilpay.models.common import CountryCode, CurrencyCode, I18nText


class ServiceStatus(str, Enum):
    ACTIVE = "Active"
    INACTIVE = "Inactive"


class ServiceType(str, Enum):
    SEARCHABLE_BILL = "SEARCHABLE_BILL"
    NON_SEARCHABLE_BILL = "NON_SEARCHABLE_BILL"
    PRODUCT = "PRODUCT"
    TOPUP = "TOPUP"
    SUBSCRIPTION = "SUBSCRIPTION"
    CASHIN = "CASHIN"
    CASHOUT = "CASHOUT"
    VOUCHER = "VOUCHER"


class Service(BaseModel):
    model_config = ConfigDict(
        frozen=True, populate_by_name=True, extra="ignore", hide_input_in_errors=True
    )

    serviceid: int
    merchant: str
    title: str
    description: str
    category: str
    country: CountryCode
    local_cur: CurrencyCode = Field(alias="localCur")
    type: ServiceType
    status: ServiceStatus
    is_req_customer_name: bool = Field(alias="isReqCustomerName")
    is_req_customer_address: bool = Field(alias="isReqCustomerAddress")
    is_req_customer_number: bool = Field(alias="isReqCustomerNumber")
    is_req_service_number: bool = Field(alias="isReqServiceNumber")
    is_verifiable: bool = Field(alias="isVerifiable")
    label_customer_number: list[I18nText] | None = Field(default=None, alias="labelCustomerNumber")
    label_service_number: list[I18nText] | None = Field(default=None, alias="labelServiceNumber")
    validation_mask: str | None = Field(default=None, alias="validationMask")
    hint: list[I18nText] | None = None
    denomination: int | None = None
