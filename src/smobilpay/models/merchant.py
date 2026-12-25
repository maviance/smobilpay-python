"""Merchant model + status enum."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field

from smobilpay.models.common import CountryCode


class MerchantStatus(str, Enum):
    ACTIVE = "Active"
    INACTIVE = "Inactive"


class Merchant(BaseModel):
    model_config = ConfigDict(
        frozen=True, populate_by_name=True, extra="ignore", hide_input_in_errors=True
    )

    merchant: str
    name: str
    description: str | None = None  # server returns null in practice
    country: CountryCode
    status: MerchantStatus
    category: str | None = None  # deprecated per spec
    logo: str | None = None
    logo_hash: str | None = Field(default=None, alias="logoHash")
