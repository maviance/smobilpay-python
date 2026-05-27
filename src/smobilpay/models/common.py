"""Common models shared across endpoint responses: error envelope, I18n, codes."""
from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

# ISO 4217 (currency) and ISO 3166-1 alpha-3 (country) — exactly 3 chars, no
# closed enumeration: we trust the server and only enforce shape.
CurrencyCode = Annotated[str, StringConstraints(min_length=3, max_length=3)]
CountryCode = Annotated[str, StringConstraints(min_length=3, max_length=3)]


class ApiError(BaseModel):
    """Standard `{respCode, devMsg, usrMsg, link}` envelope returned on 4xx/5xx."""

    model_config = ConfigDict(frozen=True, populate_by_name=True, extra="ignore")

    resp_code: int = Field(alias="respCode")
    dev_msg: str = Field(alias="devMsg")
    usr_msg: str | None = Field(default=None, alias="usrMsg")
    link: str | None = Field(default=None)


class I18nText(BaseModel):
    """A single localized text entry: one language + its localized string.

    Per the partner v3.2.0 spec, localizable fields (`Service.labelCustomerNumber`,
    `Service.labelServiceNumber`, `Service.hint`) are arrays of these entries.
    Use `pick_localized` below to select one from a list.
    """

    model_config = ConfigDict(frozen=True, populate_by_name=True, extra="ignore")

    language: str = Field(min_length=1)
    local_text: str = Field(alias="localText")


def pick_localized(
    items: list[I18nText],
    lang: str,
    fallback: str = "en",
) -> str:
    """Return the localized text for `lang`, or for `fallback`, or empty string.

    If the same language appears more than once in `items`, the LAST entry
    wins (a deterministic but partner-dependent behavior — the partner spec
    does not forbid duplicate entries, so we don't either).
    """
    by_lang = {item.language: item.local_text for item in items}
    if lang in by_lang:
        return by_lang[lang]
    if fallback in by_lang:
        return by_lang[fallback]
    return ""
