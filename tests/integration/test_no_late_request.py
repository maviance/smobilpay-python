"""A request must never go out after its caller was told that it timed out.

The partner would find nothing under the trid and pay again. Runs against a real local
server, because only real connections have a phase before the request is sent.
"""

from __future__ import annotations

import json
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx
import pytest

from smobilpay import SmobilpayClient, SmobilpayConfig, SmobilpayError
from smobilpay.models import CollectionRequest

TIMEOUT = 0.3
DELAY = 0.6


@pytest.fixture
def partner():
    """Local partner API; yields its base URL and the paths of all complete requests."""
    received: list[str] = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            self.rfile.read(int(self.headers["Content-Length"]))
            received.append(self.path)
            body = json.dumps({"access_token": "BEARER", "expires_in": 3600}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args: object) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}", received
    server.shutdown()
    server.server_close()


def _collect_times_out(base_url: str, http_client: httpx.Client | None = None) -> None:
    cfg = SmobilpayConfig(
        base_url=base_url,
        public_key="pub",
        secret_key="sec",
        request_timeout_seconds=TIMEOUT,
    )
    with SmobilpayClient(cfg, http_client=http_client) as client:
        client.tokens.access_token()
        with pytest.raises(SmobilpayError, match="no complete response"):
            client.confirm.collect(
                CollectionRequest(
                    quote_id="Q1",
                    customer_phonenumber="237699999999",
                    customer_emailaddress="c@example.invalid",
                    trid="my-tx-1",
                )
            )
        time.sleep(2 * DELAY)  # time for the abandoned exchange to go on


@pytest.mark.integration
def test_collect_is_not_sent_after_a_slow_connect(partner, monkeypatch) -> None:
    base_url, received = partner
    connect = socket.create_connection

    def slow_connect(*args, **kwargs):
        if received:  # the token call goes through at once
            time.sleep(DELAY)
        return connect(*args, **kwargs)

    monkeypatch.setattr(socket, "create_connection", slow_connect)
    _collect_times_out(base_url)
    assert received == ["/oauth/token"]


@pytest.mark.integration
def test_collect_is_not_sent_after_a_slow_event_hook(partner) -> None:
    base_url, received = partner

    def slow_hook(request: httpx.Request) -> None:
        if request.url.path == "/v2/collectstd":
            time.sleep(DELAY)

    with httpx.Client(event_hooks={"request": [slow_hook]}) as http_client:
        _collect_times_out(base_url, http_client)
    assert received == ["/oauth/token"]
