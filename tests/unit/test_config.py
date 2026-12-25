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

    @pytest.mark.parametrize(
        "base_url",
        [
            "http://api.example.invalid",
            "http://localhost.example.invalid",
            "https://",
            "/v2",
            "api.example.invalid",
            "https://user:hunter2@api.example.invalid",
            "https://user@api.example.invalid",
            "https://api.example.invalid?hunter2",
            "https://api.example.invalid/?",
            "https://api.example.invalid/#hunter2",
            "ftp://user:hunter2@api.example.invalid",
        ],
    )
    def test_unsafe_base_url_rejected_without_echoing_it(self, base_url):
        with pytest.raises(ValidationError) as exc:
            SmobilpayConfig(base_url=base_url, public_key="pub", secret_key="sec")
        assert "hunter2" not in str(exc.value)

    @pytest.mark.parametrize(
        "base_url", ["http://localhost:8080", "http://127.0.0.1:8080", "http://[::1]:8080"]
    )
    def test_http_allowed_for_loopback(self, base_url):
        cfg = SmobilpayConfig(base_url=base_url, public_key="pub", secret_key="sec")
        assert cfg.base_url == base_url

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

    def test_validation_error_does_not_echo_the_secret(self):
        with pytest.raises(ValidationError) as exc:
            SmobilpayConfig(
                base_url="https://api.example.invalid",
                secret_key="SECRET_DO_NOT_LEAK",
            )
        assert "SECRET" not in str(exc.value)

    @pytest.mark.parametrize(
        "fields",
        [
            {},
            {"public_key": "pub", "secretKey": "SECRET_DO_NOT_LEAK"},
            {"public_key": "pub", "base_url": "https://user:SECRET_DO_NOT_LEAK@x.invalid"},
            {"public_key": "pub", "secret_key": ["SECRET_DO_NOT_LEAK"]},
        ],
    )
    def test_error_details_do_not_contain_the_secret(self, fields):
        data = {"base_url": "https://x.invalid", "secret_key": "SECRET_DO_NOT_LEAK", **fields}
        with pytest.raises(ValidationError) as exc:
            SmobilpayConfig(**data)
        assert "SECRET" not in str(exc.value.errors())
        assert "SECRET" not in exc.value.json()
        assert exc.value.title == "SmobilpayConfig"

    def test_error_details_still_name_the_problem(self):
        with pytest.raises(ValidationError) as exc:
            SmobilpayConfig(base_url="http://x.invalid", secret_key="s", request_timeout_seconds=0)
        errors = {e["loc"]: (e["type"], e["msg"]) for e in exc.value.errors()}
        assert errors == {
            ("base_url",): (
                "value_error",
                "Value error, must use https (http only for localhost, 127.0.0.1, and ::1)",
            ),
            ("public_key",): ("missing", "Field required"),
            ("request_timeout_seconds",): ("greater_than", "Input should be greater than 0"),
        }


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
    def test_default_output_omits_secret_key(self):
        cfg = SmobilpayConfig(
            base_url="https://api.example.invalid",
            public_key="public123",
            secret_key="SECRET_DO_NOT_LEAK",
        )
        for output in (repr(cfg), str(cfg), str(cfg.model_dump()), cfg.model_dump_json()):
            assert "SE" not in output
            assert "public123" in output
        assert cfg.secret_key == "SECRET_DO_NOT_LEAK"
