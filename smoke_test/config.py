"""Configuration model for the smoke-test harness.

Field names mirror the Java client's smoke-test.json shape so one file
drives both clients. Per-flow blocks (cashout, bill, ...) are optional —
a `null` or missing block simply skips the corresponding scenario.
"""
from __future__ import annotations

import os
from collections.abc import Sequence
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field


class _Block(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)


class CashoutCfg(_Block):
    service_id: int = Field(alias="serviceId")
    amount: int


class BillCfg(_Block):
    merchant: str
    service_id: int = Field(alias="serviceId")
    service_number: str = Field(alias="serviceNumber")


class TopupCfg(_Block):
    service_id: int = Field(alias="serviceId")
    amount: int


class VoucherCfg(_Block):
    service_id: int = Field(alias="serviceId")
    amount: int | None = None


class ProductCfg(_Block):
    service_id: int = Field(alias="serviceId")
    amount: int | None = None


class SubscriptionCfg(_Block):
    merchant: str
    service_id: int = Field(alias="serviceId")
    service_number: str | None = Field(default=None, alias="serviceNumber")
    customer_number: str | None = Field(default=None, alias="customerNumber")
    amount: int | None = None


class CashinCfg(_Block):
    service_id: int = Field(alias="serviceId")
    amount: int
    collect: bool = False
    customer_phonenumber: str | None = Field(default=None, alias="customerPhonenumber")
    customer_emailaddress: str | None = Field(default=None, alias="customerEmailaddress")
    service_number: str | None = Field(default=None, alias="serviceNumber")


class VerifyCfg(_Block):
    merchant: str
    service_id: int = Field(alias="serviceId")
    service_number: str = Field(alias="serviceNumber")


class ValidateCfg(_Block):
    destination: str
    service_id: int = Field(alias="serviceId")


class SmokeTestConfig(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    base_url: str = Field(alias="baseUrl")
    public_key: str = Field(alias="publicKey")
    secret_key: str = Field(alias="secretKey")
    api_version: str = Field(default="3.0.0", alias="apiVersion")

    cashout: CashoutCfg | None = None
    bill: BillCfg | None = None
    topup: TopupCfg | None = None
    voucher: VoucherCfg | None = None
    product: ProductCfg | None = None
    subscription: SubscriptionCfg | None = None
    cashin: CashinCfg | None = None
    verify: VerifyCfg | None = None
    # `validate` is reserved on pydantic models, so we rename the Python
    # attribute and keep the wire alias.
    validate_: ValidateCfg | None = Field(default=None, alias="validate")


def resolve_config_path(argv: Sequence[str]) -> Path:
    """Match the Java harness's resolution order: CLI arg -> env var -> ./smoke-test.json."""
    if argv:
        first = argv[0].strip()
        if first:
            return Path(first)
    env = os.environ.get("SMOBILPAY_SMOKE_CONFIG", "").strip()
    if env:
        return Path(env)
    return Path("smoke-test.json")
