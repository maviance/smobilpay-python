import pytest
from pydantic import ValidationError

from smobilpay.models.common import ApiError, CountryCode, CurrencyCode, I18nText, pick_localized


@pytest.mark.unit
class TestApiError:
    def test_parses_wire_aliases(self, load_fixture):
        payload = load_fixture("api_error")
        err = ApiError.model_validate(payload)
        assert err.resp_code == 40408
        assert err.dev_msg.startswith("Service")
        assert err.usr_msg == "Please contact support"
        assert err.link == "https://errors.smobilpay.invalid/40408"

    def test_optional_fields_default_to_none(self):
        err = ApiError.model_validate({"respCode": 1, "devMsg": "x"})
        assert err.usr_msg is None
        assert err.link is None

    def test_is_frozen(self):
        err = ApiError(resp_code=1, dev_msg="x")
        with pytest.raises(ValidationError):
            err.resp_code = 2  # type: ignore[misc]

    def test_resp_code_zero_is_valid(self):
        err = ApiError.model_validate({"respCode": 0, "devMsg": "ok"})
        assert err.resp_code == 0


@pytest.mark.unit
class TestI18nText:
    def test_parses_language_and_local_text(self):
        t = I18nText.model_validate({"language": "fr", "localText": "Bonjour"})
        assert t.language == "fr"
        assert t.local_text == "Bonjour"

    def test_pick_localized_returns_requested_lang(self):
        items = [
            I18nText.model_validate({"language": "en", "localText": "Hello"}),
            I18nText.model_validate({"language": "fr", "localText": "Bonjour"}),
        ]
        assert pick_localized(items, "fr") == "Bonjour"

    def test_pick_localized_falls_back(self):
        items = [I18nText.model_validate({"language": "en", "localText": "Hello"})]
        assert pick_localized(items, "fr", fallback="en") == "Hello"

    def test_pick_localized_empty_when_neither_present(self):
        assert pick_localized([], "fr") == ""

    def test_pick_localized_last_wins_on_duplicate_language(self):
        items = [
            I18nText.model_validate({"language": "en", "localText": "first"}),
            I18nText.model_validate({"language": "en", "localText": "second"}),
        ]
        assert pick_localized(items, "en") == "second"

    def test_empty_language_is_rejected(self):
        with pytest.raises(ValidationError):
            I18nText.model_validate({"language": "", "localText": "hi"})

    def test_local_text_can_be_null(self):
        t = I18nText.model_validate({"language": "fr", "localText": None})
        assert t.language == "fr"
        assert t.local_text is None

    def test_pick_localized_skips_null_entries(self):
        items = [
            I18nText.model_validate({"language": "en", "localText": None}),
            I18nText.model_validate({"language": "fr", "localText": "Bonjour"}),
        ]
        assert pick_localized(items, "en", fallback="fr") == "Bonjour"
        # No fallback that matches a non-null entry => empty string
        assert (
            pick_localized([I18nText.model_validate({"language": "en", "localText": None})], "en")
            == ""
        )


@pytest.mark.unit
class TestCurrencyAndCountry:
    def test_currency_three_chars(self):
        assert CurrencyCode("XAF") == "XAF"

    def test_currency_length_validated_via_pydantic(self):
        from pydantic import BaseModel

        class M(BaseModel):
            cur: CurrencyCode

        with pytest.raises(ValidationError):
            M(cur="EU")  # type: ignore[arg-type]

    def test_country_three_chars(self):
        assert CountryCode("CMR") == "CMR"
