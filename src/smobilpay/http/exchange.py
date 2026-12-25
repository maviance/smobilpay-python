"""One time-limited HTTP exchange, shared by the token manager and `HttpTransport`."""

from __future__ import annotations

import contextvars
import threading
import time
from collections.abc import Mapping
from concurrent.futures import Future
from concurrent.futures import TimeoutError as FutureTimeoutError
from typing import Any

import httpx


def send(
    client: httpx.Client,
    method: str,
    url: str,
    *,
    headers: Mapping[str, str],
    timeout: float,
    params: Mapping[str, Any] | None = None,
    content: bytes | str | None = None,
) -> httpx.Response:
    """Send one request and read the complete response within `timeout` seconds.

    Redirects are never followed, whatever the client's own setting is.

    httpx restarts its timeouts for every phase and every read, so a slow server can
    exceed them many times over. The exchange therefore runs on a worker thread: the
    caller leaves at the deadline, and the worker closes the response at the next chunk.
    A request that is not on the wire by then is never sent.
    """
    deadline = time.monotonic() + timeout
    expired = f"no complete response within {timeout:g} seconds"
    done: Future[httpx.Response] = Future()

    def stop_when_late(event: str, _info: dict[str, Any]) -> None:
        # httpcore calls this at every step. The caller may already have looked for this
        # payment and be paying again, so a slow connect must not lead to a late request.
        if (
            event.endswith((".send_request_headers.started", ".send_request_body.started"))
            and time.monotonic() >= deadline
        ):
            raise httpx.TimeoutException(expired)

    def exchange() -> None:
        try:
            body = bytearray()
            with client.stream(
                method,
                url,
                params=params,
                content=content,
                headers=headers,
                timeout=timeout,
                follow_redirects=False,
                extensions={"trace": stop_when_late},
            ) as resp:
                try:
                    for chunk in resp.iter_bytes():
                        if time.monotonic() > deadline:
                            raise httpx.TimeoutException(expired)
                        body += chunk
                except httpx.HTTPError:
                    # For a failed call the status alone decides, a cut-off body does not.
                    if resp.is_success:
                        raise
            # Only the content type is kept: the body is already decompressed. It is passed on
            # as raw bytes, because httpx cannot encode a non-ASCII value again.
            content_type = [h for h in resp.headers.raw if h[0].lower() == b"content-type"]
            done.set_result(
                httpx.Response(resp.status_code, headers=content_type, content=bytes(body))
            )
        except BaseException as exc:  # handed to the caller, who re-raises it
            done.set_exception(exc)

    # The caller's context goes along, so tracing hooks on the client keep working.
    run = contextvars.copy_context().run
    threading.Thread(target=run, args=(exchange,), daemon=True).start()
    try:
        return done.result(timeout)
    except FutureTimeoutError as exc:
        raise httpx.TimeoutException(expired) from exc
