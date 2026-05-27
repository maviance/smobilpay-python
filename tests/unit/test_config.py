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
        assert cfg.base_url == "https://api.example.invalid"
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

    def test_strips_trailing_slash_from_path_base_url(self):
        cfg = SmobilpayConfig(
            base_url="https://api.example.invalid/v3/",
            public_key="pub",
            secret_key="sec",
        )
        assert cfg.base_url == "https://api.example.invalid/v3"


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

    def test_non_http_scheme_rejected(self):
        with pytest.raises(ValidationError):
            SmobilpayConfig(
                base_url="ftp://files.example.invalid",
                public_key="p",
                secret_key="s",
            )

    def test_whitespace_only_public_key_rejected(self):
        with pytest.raises(ValidationError):
            SmobilpayConfig(
                base_url="https://api.example.invalid",
                public_key="   ",
                secret_key="sec",
            )

    def test_whitespace_only_secret_key_rejected(self):
        with pytest.raises(ValidationError):
            SmobilpayConfig(
                base_url="https://api.example.invalid",
                public_key="pub",
                secret_key="\t\n",
            )


@pytest.mark.unit
class TestSmobilpayConfigImmutability:
    def test_is_frozen(self):
        cfg = SmobilpayConfig(
            base_url="https://api.example.invalid",
            public_key="pub",
            secret_key="sec",
        )
        with pytest.raises(ValidationError, match="frozen"):
            cfg.public_key = "other"  # type: ignore[misc]


@pytest.mark.unit
class TestRepr:
    def test_repr_masks_secret_key(self):
        cfg = SmobilpayConfig(
            base_url="https://api.example.invalid",
            public_key="public123",
            secret_key="SECRET_DO_NOT_LEAK",
        )
        r = repr(cfg)
        assert "SECRET_DO_NOT_LEAK" not in r
        assert "public123" in r
        assert "SE***" in r
