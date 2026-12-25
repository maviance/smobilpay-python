"""Top-level SmobilpayClient facade.

Construct once per application with a SmobilpayConfig; the client owns a
single httpx.Client and lazily mints/refreshes a single OAuth2 bearer.

The facade is a context manager so the underlying httpx.Client is closed
cleanly. Thread-safe — the OAuth2TokenManager and httpx.Client both are.
"""

from __future__ import annotations

from types import TracebackType

import httpx

from smobilpay.api.account_validation import AccountValidationApi
from smobilpay.api.confirm import ConfirmApi
from smobilpay.api.initiate import InitiateApi
from smobilpay.api.masterdata import MasterdataApi
from smobilpay.api.verify import VerifyApi
from smobilpay.auth.oauth2 import OAuth2TokenManager
from smobilpay.config import SmobilpayConfig
from smobilpay.http.transport import HttpTransport


class SmobilpayClient:
    """Facade exposing every Smobilpay API operation, grouped by OpenAPI tag.

    Construct once per application; reuse for the process lifetime. The
    underlying httpx.Client is closed when the facade goes out of context.

    Example:
        with SmobilpayClient(config) as client:
            pong = client.verify.ping()
            merchants = client.masterdata.merchants()
    """

    def __init__(
        self,
        config: SmobilpayConfig,
        *,
        http_client: httpx.Client | None = None,
    ) -> None:
        self._config = config
        self._http = (
            http_client
            if http_client is not None
            else httpx.Client(timeout=config.request_timeout_seconds)
        )
        self._owns_http = http_client is None
        self._tokens = OAuth2TokenManager(config, self._http)
        transport = HttpTransport(config, self._http, self._tokens)

        self._verify = VerifyApi(transport)
        self._masterdata = MasterdataApi(transport)
        self._account_validation = AccountValidationApi(transport)
        self._initiate = InitiateApi(transport)
        self._confirm = ConfirmApi(transport)

    # --- public surface ---------------------------------------------------

    @property
    def config(self) -> SmobilpayConfig:
        return self._config

    @property
    def tokens(self) -> OAuth2TokenManager:
        return self._tokens

    @property
    def verify(self) -> VerifyApi:
        return self._verify

    @property
    def masterdata(self) -> MasterdataApi:
        return self._masterdata

    @property
    def account_validation(self) -> AccountValidationApi:
        return self._account_validation

    @property
    def initiate(self) -> InitiateApi:
        return self._initiate

    @property
    def confirm(self) -> ConfirmApi:
        return self._confirm

    # --- lifecycle --------------------------------------------------------

    def close(self) -> None:
        """Close the underlying httpx.Client if we created it ourselves."""
        if self._owns_http and not self._http.is_closed:
            self._http.close()

    def __enter__(self) -> SmobilpayClient:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.close()
