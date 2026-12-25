import json
from pathlib import Path

import pytest

from smoke_test.config import SmokeTestConfig


@pytest.mark.unit
class TestSmokeTestConfigLoad:
    def test_loads_java_example_verbatim(self):
        path = Path(__file__).parents[2] / "smoke-test.example.json"
        cfg = SmokeTestConfig.model_validate(json.loads(path.read_text()))
        assert cfg.base_url == "https://api.acceptance.example.invalid"
        assert cfg.api_version == "3.0.0"
        assert cfg.cashout is not None and cfg.cashout.service_id == 20053
        assert cfg.bill is not None and cfg.bill.merchant == "ENEO"
        assert cfg.topup is not None
        assert cfg.voucher is None  # the Java example sets it to null
        assert cfg.product is not None
        assert cfg.subscription is not None
        assert cfg.cashin is not None
        assert cfg.cashin.collect is False
        assert cfg.verify is not None
        assert cfg.validate_ is not None

    def test_missing_credentials_raise(self):
        from pydantic import ValidationError

        with pytest.raises(ValidationError):
            SmokeTestConfig.model_validate({"baseUrl": "https://x"})

    def test_secret_key_stays_out_of_output_and_errors(self):
        from pydantic import ValidationError

        data = {"baseUrl": "https://x", "secretKey": "SECRET_DO_NOT_LEAK"}
        with pytest.raises(ValidationError) as exc:
            SmokeTestConfig.model_validate(data)
        cfg = SmokeTestConfig.model_validate({**data, "publicKey": "pub"})
        for output in (str(exc.value), repr(cfg), str(cfg), cfg.model_dump_json()):
            assert "SECRET" not in output
        assert cfg.secret_key == "SECRET_DO_NOT_LEAK"

    def test_skips_fields_at_null(self):
        cfg = SmokeTestConfig.model_validate(
            {
                "baseUrl": "https://api.example.invalid",
                "publicKey": "pub",
                "secretKey": "sec",
                "cashout": None,
                "bill": None,
            }
        )
        assert cfg.cashout is None
        assert cfg.bill is None


@pytest.mark.unit
class TestCashinCollect:
    def test_collect_defaults_false(self):
        cfg = SmokeTestConfig.model_validate(
            {
                "baseUrl": "https://api.example.invalid",
                "publicKey": "pub",
                "secretKey": "sec",
                "cashin": {"serviceId": 1, "amount": 100},
            }
        )
        assert cfg.cashin is not None
        assert cfg.cashin.collect is False
        assert cfg.cashin.customer_phonenumber is None

    def test_collect_with_all_fields(self):
        cfg = SmokeTestConfig.model_validate(
            {
                "baseUrl": "https://api.example.invalid",
                "publicKey": "pub",
                "secretKey": "sec",
                "cashin": {
                    "serviceId": 50052,
                    "amount": 1000,
                    "collect": True,
                    "customerPhonenumber": "699999999",
                    "customerEmailaddress": "acceptance@maviance.test",
                    "serviceNumber": "699999999",
                },
            }
        )
        c = cfg.cashin
        assert c is not None
        assert c.collect is True
        assert c.customer_phonenumber == "699999999"
        assert c.customer_emailaddress == "acceptance@maviance.test"
        assert c.service_number == "699999999"


@pytest.mark.unit
class TestPathResolution:
    def test_first_cli_arg_wins(self, monkeypatch, tmp_path):
        from smoke_test.config import resolve_config_path

        f = tmp_path / "a.json"
        f.write_text("{}")
        monkeypatch.setenv("SMOBILPAY_SMOKE_CONFIG", str(tmp_path / "b.json"))
        assert resolve_config_path([str(f)]) == f

    def test_env_var_used_when_no_cli_arg(self, monkeypatch, tmp_path):
        from smoke_test.config import resolve_config_path

        f = tmp_path / "via-env.json"
        f.write_text("{}")
        monkeypatch.setenv("SMOBILPAY_SMOKE_CONFIG", str(f))
        assert resolve_config_path([]) == f

    def test_falls_back_to_default(self, monkeypatch):
        from smoke_test.config import resolve_config_path

        monkeypatch.delenv("SMOBILPAY_SMOKE_CONFIG", raising=False)
        assert resolve_config_path([]).name == "smoke-test.json"
