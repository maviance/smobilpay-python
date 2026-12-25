"""Account — agent profile, balance, daily collection limits."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from smobilpay.models.common import CurrencyCode


class Account(BaseModel):
    model_config = ConfigDict(
        frozen=True, populate_by_name=True, extra="ignore", hide_input_in_errors=True
    )

    balance: float
    currency: CurrencyCode
    key: str
    agent_id: str = Field(alias="agentId")
    agent_name: str = Field(alias="agentName")
    agent_address: str = Field(alias="agentAddress")
    agent_phonenumber: str = Field(alias="agentPhonenumber")
    company_name: str = Field(alias="companyName")
    company_address: str = Field(alias="companyAddress")
    company_phonenumber: str = Field(alias="companyPhonenumber")
    limit_max: float = Field(alias="limitMax")
    limit_remaining: float = Field(alias="limitRemaining")
