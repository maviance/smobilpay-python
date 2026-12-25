import pytest

from smobilpay.models import Account, Ping


@pytest.mark.unit
class TestPing:
    def test_parses_required_fields(self, load_fixture):
        p = Ping.model_validate(load_fixture("ping_response"))
        assert p.time == "2026-05-27T12:00:00Z"
        assert p.version == "3.2.0"
        assert p.nonce == "abc-123"
        assert p.key == "PARTNER_PUBLIC_KEY"

    def test_is_frozen(self):
        from pydantic import ValidationError

        p = Ping(time="t", version="v", nonce="n", key="k")
        with pytest.raises(ValidationError, match="frozen"):
            p.time = "x"  # type: ignore[misc]


@pytest.mark.unit
class TestAccount:
    def test_parses_wire_aliases(self, load_fixture):
        a = Account.model_validate(load_fixture("account_response"))
        assert a.balance == 12345.67
        assert a.currency == "XAF"
        assert a.agent_id == "AG-001"
        assert a.agent_name == "Test Agent"
        assert a.agent_phonenumber == "237699999999"
        assert a.company_name == "Maviance"
        assert a.limit_max == 1000000.0
        assert a.limit_remaining == 750000.0
