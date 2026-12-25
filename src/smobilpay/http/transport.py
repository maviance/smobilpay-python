"""Single HTTP transport layer used by every API group.

Owns: bearer attach via the OAuth2TokenManager, x-api-version header,
JSON body serialisation, 2xx -> pydantic response parsing, 401 retry-once,
and `{respCode,devMsg,usrMsg,link}` error envelope parsing.

API methods are one-liners on top of `HttpTransport.request`.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from smobilpay.auth.oauth2 import OAuth2TokenManager
from smobilpay.config import SmobilpayConfig
from smobilpay.exceptions import SmobilpayApiError, SmobilpayAuthError, SmobilpayError
from smobilpay.models.common import ApiError

T = TypeVar("T", bound=BaseModel)


class HttpTransport:
    """Wraps a single `httpx.Client` and an `OAuth2TokenManager`."""

    def __init__(
        self,
        config: SmobilpayConfig,
        http_client: httpx.Client,
        token_manager: OAuth2TokenManager,
    ) -> None:
        self._config = config
        self._client = http_client
        self._tokens = token_manager

    def request(
        self,
        method: str,
        path: str,
        *,
        query: Mapping[str, Any] | None = None,
        body: BaseModel | Mapping[str, Any] | None = None,
        response_model: type[T] | None = None,
    ) -> T | list[T] | None:
        """Issue a request and return the parsed body.

        - For an array-typed response, returns `list[T]`.
        - For an object-typed response, returns `T`.
        - For 2xx with no `response_model`, returns `None`.
        """
        url = f"{self._config.base_url}{path}"
        clean_query = (
            {k: v for k, v in query.items() if v is not None} if query is not None else None
        )
        raw_body, content_type = self._serialize_body(body)

        resp = self._send(method, url, clean_query, raw_body, content_type)
        if resp.status_code == 401:
            self._tokens.invalidate()
            resp = self._send(method, url, clean_query, raw_body, content_type)
            if resp.status_code == 401:
                err_body = resp.text
                if err_body and len(err_body) > 200:
                    err_body = err_body[:200] + "..."
                raise SmobilpayAuthError(
                    401,
                    self._try_read_oauth_error(resp),
                    f"Authentication rejected after token refresh: {err_body}",
                )

        if not 200 <= resp.status_code < 300:
            self._raise_api_error(resp)

        return self._parse_2xx(resp, response_model)

    # --- internals --------------------------------------------------------

    def _send(
        self,
        method: str,
        url: str,
        query: Mapping[str, Any] | None,
        body: bytes | None,
        content_type: str | None,
    ) -> httpx.Response:
        headers: dict[str, str] = {
            "Authorization": f"Bearer {self._tokens.access_token()}",
            "x-api-version": self._config.api_version,
            "Accept": "application/json",
        }
        if content_type is not None:
            headers["Content-Type"] = content_type

        try:
            return self._client.request(
                method,
                url,
                params=query,
                content=body,
                headers=headers,
                timeout=self._config.request_timeout_seconds,
            )
        except httpx.HTTPError as exc:
            raise SmobilpayError(f"HTTP transport failure on {method} {url}: {exc}") from exc

    @staticmethod
    def _serialize_body(
        body: BaseModel | Mapping[str, Any] | None,
    ) -> tuple[bytes | None, str | None]:
        if body is None:
            return None, None
        if isinstance(body, BaseModel):
            return body.model_dump_json(by_alias=True).encode(), "application/json"
        return json.dumps(body).encode(), "application/json"

    def _raise_api_error(self, resp: httpx.Response) -> None:
        parsed: ApiError | None
        try:
            parsed = ApiError.model_validate_json(resp.content)
        except (ValueError, ValidationError):
            parsed = None
        raise SmobilpayApiError(resp.status_code, parsed, resp.text)

    def _parse_2xx(
        self, resp: httpx.Response, response_model: type[T] | None
    ) -> T | list[T] | None:
        if response_model is None:
            return None
        try:
            payload = resp.json()
        except ValueError as exc:
            raise SmobilpayError(f"response was not JSON: {exc}") from exc

        try:
            if isinstance(payload, list):
                return [response_model.model_validate(item) for item in payload]
            return response_model.model_validate(payload)
        except ValidationError as exc:
            raise SmobilpayError(
                f"response did not match {response_model.__name__}: {exc}"
            ) from exc

    @staticmethod
    def _try_read_oauth_error(resp: httpx.Response) -> str | None:
        try:
            payload = resp.json()
        except ValueError:
            return None
        if isinstance(payload, dict):
            err = payload.get("error")
            if isinstance(err, str):
                return err
        return None
