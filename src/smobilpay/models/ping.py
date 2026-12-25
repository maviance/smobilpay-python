"""Ping — authenticated round-trip probe response."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class Ping(BaseModel):
    model_config = ConfigDict(frozen=True, populate_by_name=True, extra="ignore")

    time: str
    version: str
    nonce: str
    key: str
