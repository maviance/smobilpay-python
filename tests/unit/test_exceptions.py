import pytest

from smobilpay.exceptions import SmobilpayApiError, SmobilpayAuthError, SmobilpayError


@pytest.mark.unit
class TestExceptionHierarchy:
    def test_base_is_exception(self):
        assert issubclass(SmobilpayError, Exception)

    def test_auth_is_smobilpay_error(self):
        assert issubclass(SmobilpayAuthError, SmobilpayError)

    def test_api_is_smobilpay_error(self):
        assert issubclass(SmobilpayApiError, SmobilpayError)


@pytest.mark.unit
class TestSmobilpayAuthError:
    def test_carries_status_and_oauth_error(self):
        err = SmobilpayAuthError(401, "invalid_client", "creds rejected")
        assert err.http_status == 401
        assert err.oauth_error == "invalid_client"
        assert "creds rejected" in str(err)

    def test_oauth_error_optional(self):
        err = SmobilpayAuthError(0, None, "network down")
        assert err.oauth_error is None


@pytest.mark.unit
class TestSmobilpayApiError:
    def test_carries_status_error_envelope_and_body(self):
        err = SmobilpayApiError(http_status=404, error=None, body='{"raw":"unparseable"}')
        assert err.http_status == 404
        assert err.error is None
        assert err.body == '{"raw":"unparseable"}'

    def test_error_field_accepts_api_error_model(self):
        # ApiError model is defined in Task 6; this just asserts the attribute exists.
        err = SmobilpayApiError(http_status=400, error=object(), body=None)
        assert err.error is not None
