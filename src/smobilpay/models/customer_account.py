"""CustomerAccount — returned by the restricted GET /v2/validate endpoint."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, ConfigDict


class AccountStatus(str, Enum):
    UNKNOWN = "UNKNOWN"
    VALIDATED = "VALIDATED"
    VERIFIED = "VERIFIED"


class CustomerAccount(BaseModel):
    model_config = ConfigDict(frozen=True, populate_by_name=True, extra="ignore")

    destination: str
    status: AccountStatus
    name: str | None = None
