import pytest
from pydantic import ValidationError

from smobilpay.config import SmobilpayConfig


@pytest.mark.unit
class TestSmobilpayConfigDefaults:
    def test_minimum_required_fields(self):
        cfg = SmobilpayConfig(
            base_url="https://api.example.invalid",
            public_key="pub",
            secret_key="sec",
        )
        assert str(cfg.base_url).rstrip("/") == "https://api.example.invalid"
        assert cfg.public_key == "pub"
        assert cfg.secret_key == "sec"
        assert cfg.api_version == "3.0.0"
        assert cfg.request_timeout_seconds == 30.0
        assert cfg.token_refresh_skew_seconds == 30.0

    def test_strips_trailing_slash_from_base_url(self):
        cfg = SmobilpayConfig(
            base_url="https://api.example.invalid/",
            public_key="pub",
            secret_key="sec",
        )
        assert not str(cfg.base_url).endswith("/")


@pytest.mark.unit
class TestSmobilpayConfigValidation:
    def test_missing_base_url_raises(self):
        with pytest.raises(ValidationError):
            SmobilpayConfig(public_key="pub", secret_key="sec")  # type: ignore[call-arg]

    def test_missing_credentials_raise(self):
        with pytest.raises(ValidationError):
            SmobilpayConfig(base_url="https://api.example.invalid")  # type: ignore[call-arg]

    def test_negative_timeout_rejected(self):
        with pytest.raises(ValidationError):
            SmobilpayConfig(
                base_url="https://api.example.invalid",
                public_key="pub",
                secret_key="sec",
                request_timeout_seconds=-1,
            )


@pytest.mark.unit
class TestSmobilpayConfigImmutability:
    def test_is_frozen(self):
        cfg = SmobilpayConfig(
            base_url="https://api.example.invalid",
            public_key="pub",
            secret_key="sec",
        )
        with pytest.raises(ValidationError):
            cfg.public_key = "other"  # type: ignore[misc]
