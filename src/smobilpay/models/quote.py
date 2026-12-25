"""Quote request + response."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from smobilpay.models.common import CurrencyCode


class QuoteRequest(BaseModel):
    model_config = ConfigDict(frozen=True, populate_by_name=True, extra="forbid")

    amount: int = Field(ge=1)
    pay_item_id: str = Field(alias="payItemId")


class QuoteResponse(BaseModel):
    model_config = ConfigDict(
        frozen=True, populate_by_name=True, extra="ignore", hide_input_in_errors=True
    )

    quote_id: str = Field(alias="quoteId", pattern=r"\S")
    expires_at: str = Field(alias="expiresAt")
    pay_item_id: str = Field(alias="payItemId")
    amount_local_cur: float = Field(alias="amountLocalCur")
    price_local_cur: float | None = Field(default=None, alias="priceLocalCur")
    price_system_cur: float | None = Field(default=None, alias="priceSystemCur")
    local_cur: CurrencyCode = Field(alias="localCur")
    system_cur: CurrencyCode = Field(alias="systemCur")
    promotion: str | None = None
