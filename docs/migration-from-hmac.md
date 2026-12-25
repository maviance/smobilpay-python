# Migrating from the HMAC-based Python client

The previous version of this client signed every request with `s3pAuth`
HMAC-SHA1. The partner v3.2.0 spec **drops HMAC entirely** in favour of
OAuth 2.0 `client_credentials`. There is no transition window; the new
client cannot speak the old protocol.

## What changed

- `s3_api_auth.py`, `configuration.py`, `services/*`, `models/*` are gone.
- All endpoints sit under one facade: `SmobilpayClient`. See the README for
  the new surface.
- Credentials are still issued by Maviance support as a `publicKey` /
  `secretKey` pair. They are now used as **HTTP Basic** at
  `POST /oauth/token` instead of as an HMAC key.
- Required environment variables:
  - `SMOBILPAY_BASE_URL` (must be `https`; `http` works only for localhost,
    127.0.0.1, and ::1)
  - `SMOBILPAY_PUBLIC_KEY`
  - `SMOBILPAY_SECRET_KEY`
  - `SMOBILPAY_API_VERSION` (optional, defaults to `3.0.0`)
- Python 3.10 or newer is required.
- `client.verify.verify_transaction(ptn=None, trid=None)` returns a list of
  `PaymentStatus`, because `/v2/verifytx` answers with an array.
- `PaymentStatusType` also knows `DEBITED`, `INPROCESS`, `UNDERINVESTIGATION`,
  `ERROREDREFUNDED`, and the fallback `UNKNOWN`. See
  [api/verify.md](api/verify.md) for the ones that are not final.
- Errors are typed: `SmobilpayAuthError` for `/oauth/token`,
  `SmobilpayApiError` for every non-2xx answer from `/v2/*` including a second
  401, and their base class `SmobilpayError` for everything else.

## Calling site changes

Before:

```python
from services.account_service import AccountService

account_service = AccountService()
account = account_service.fetch_account_info()
```

After:

```python
import os

from smobilpay import SmobilpayClient, SmobilpayConfig

config = SmobilpayConfig(
    base_url=os.environ["SMOBILPAY_BASE_URL"],
    public_key=os.environ["SMOBILPAY_PUBLIC_KEY"],
    secret_key=os.environ["SMOBILPAY_SECRET_KEY"],
)
with SmobilpayClient(config) as client:
    account = client.verify.account()
```

Field names on the returned model are now `snake_case` (e.g. `agent_name`
instead of `agentName`); pydantic still accepts both through aliasing, so
JSON parsed via `model_validate({...})` works on either casing.

## Getting credentials

Same process as before — talk to your Maviance integration manager. The
same `publicKey` / `secretKey` pair you had for HMAC will work for OAuth
2.0 against the v3.2.0 partner API. If you need a fresh pair, contact
your Maviance integration manager.
