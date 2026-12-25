from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from smobilpay.auth.oauth2 import OAuth2Token


@pytest.mark.unit
class TestOAuth2Token:
    def test_is_expired_when_now_past_expires_at(self):
        past = datetime.now(timezone.utc) - timedelta(seconds=1)
        tok = OAuth2Token(access_token="t", token_type="Bearer", expires_at=past)
        assert tok.is_expired(now=datetime.now(timezone.utc), skew_seconds=0)

    def test_is_not_expired_when_well_within_window(self):
        future = datetime.now(timezone.utc) + timedelta(hours=1)
        tok = OAuth2Token(access_token="t", token_type="Bearer", expires_at=future)
        assert not tok.is_expired(now=datetime.now(timezone.utc), skew_seconds=30)

    def test_skew_treats_near_expiry_as_expired(self):
        now = datetime.now(timezone.utc)
        almost = now + timedelta(seconds=10)
        tok = OAuth2Token(access_token="t", token_type="Bearer", expires_at=almost)
        assert tok.is_expired(now=now, skew_seconds=30)

    def test_is_frozen(self):
        future = datetime.now(timezone.utc) + timedelta(hours=1)
        tok = OAuth2Token(access_token="t", token_type="Bearer", expires_at=future)
        with pytest.raises(ValidationError, match="frozen"):
            tok.access_token = "other"  # type: ignore[misc]

    def test_rejects_naive_expires_at(self):
        with pytest.raises(ValidationError):
            OAuth2Token(
                access_token="t",
                token_type="Bearer",
                expires_at=datetime(2030, 1, 1),  # naive, no tzinfo
            )

    def test_is_expired_exactly_at_boundary(self):
        now = datetime.now(timezone.utc)
        tok = OAuth2Token(access_token="t", token_type="Bearer", expires_at=now)
        assert tok.is_expired(now=now, skew_seconds=0)

    def test_default_output_omits_access_token(self):
        from datetime import datetime, timezone

        tok = OAuth2Token(
            access_token="eyJhbGciOiSECRET_BEARER_DO_NOT_LEAK",
            token_type="Bearer",
            expires_at=datetime.now(timezone.utc),
        )
        for output in (repr(tok), str(tok), str(tok.model_dump()), tok.model_dump_json()):
            assert "eyJ" not in output
            assert "Bearer" in output
        assert tok.access_token == "eyJhbGciOiSECRET_BEARER_DO_NOT_LEAK"
