"""Ping — authenticated round-trip probe response."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class Ping(BaseModel):
    model_config = ConfigDict(
        frozen=True, populate_by_name=True, extra="ignore", hide_input_in_errors=True
    )

    time: str
    version: str
    nonce: str
    key: str
