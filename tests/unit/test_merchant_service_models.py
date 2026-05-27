import pytest

from smobilpay.models import (
    Merchant,
    MerchantStatus,
    Service,
    ServiceStatus,
    ServiceType,
    pick_localized,
)


@pytest.mark.unit
class TestMerchant:
    def test_parses(self, load_fixture):
        m = Merchant.model_validate(load_fixture("merchant_response"))
        assert m.merchant == "ENEO"
        assert m.country == "CMR"
        assert m.status is MerchantStatus.ACTIVE
        assert m.logo_hash == "deadbeef12345678"

    def test_optional_logo_can_be_absent(self):
        m = Merchant.model_validate(
            {
                "merchant": "X",
                "name": "X",
                "description": "x",
                "country": "CMR",
                "status": "Inactive",
            }
        )
        assert m.logo is None
        assert m.status is MerchantStatus.INACTIVE

    def test_null_description_accepted(self):
        m = Merchant.model_validate(
            {
                "merchant": "X",
                "name": "X",
                "description": None,
                "country": "CMR",
                "status": "Active",
            }
        )
        assert m.description is None


@pytest.mark.unit
class TestService:
    def test_parses(self, load_fixture):
        s = Service.model_validate(load_fixture("service_response"))
        assert s.serviceid == 10039
        assert s.type is ServiceType.SEARCHABLE_BILL
        assert s.status is ServiceStatus.ACTIVE
        assert s.is_req_service_number is True
        assert s.is_verifiable is True
        assert s.denomination == 50
        assert pick_localized(s.label_service_number or [], "fr") == "Numéro de contrat"

    def test_unknown_type_rejected(self):
        from pydantic import ValidationError

        with pytest.raises(ValidationError):
            Service.model_validate(
                {
                    "serviceid": 1,
                    "merchant": "X",
                    "title": "t",
                    "description": "d",
                    "category": "C",
                    "country": "CMR",
                    "localCur": "XAF",
                    "type": "NEW_THING_NOT_IN_ENUM",
                    "status": "Active",
                    "isReqCustomerName": False,
                    "isReqCustomerAddress": False,
                    "isReqCustomerNumber": False,
                    "isReqServiceNumber": False,
                    "isVerifiable": False,
                }
            )
