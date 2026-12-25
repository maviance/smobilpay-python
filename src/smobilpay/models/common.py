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

    model_config = ConfigDict(
        frozen=True, populate_by_name=True, extra="ignore", hide_input_in_errors=True
    )

    resp_code: int = Field(alias="respCode")
    dev_msg: str = Field(alias="devMsg")
    usr_msg: str | None = Field(default=None, alias="usrMsg")
    link: str | None = Field(default=None)


class I18nText(BaseModel):
    """A single localized text entry: one language + its localized string.

    Per the partner v3.2.0 spec, localizable fields (`Service.labelCustomerNumber`,
    `Service.labelServiceNumber`, `Service.hint`) are arrays of these entries.
    In practice the partner server sometimes returns null for `localText` on
    individual entries — we tolerate that.
    """

    model_config = ConfigDict(
        frozen=True, populate_by_name=True, extra="ignore", hide_input_in_errors=True
    )

    language: str = Field(min_length=1)
    local_text: str | None = Field(default=None, alias="localText")


def pick_localized(
    items: list[I18nText],
    lang: str,
    fallback: str = "en",
) -> str:
    """Return the localized text for `lang`, or for `fallback`, or empty string.

    Entries with a null `local_text` are ignored. If the same language appears
    more than once in `items`, the LAST entry with a non-null `local_text` wins.
    """
    by_lang: dict[str, str] = {}
    for item in items:
        if item.local_text is not None:
            by_lang[item.language] = item.local_text
    if lang in by_lang:
        return by_lang[lang]
    if fallback in by_lang:
        return by_lang[fallback]
    return ""
