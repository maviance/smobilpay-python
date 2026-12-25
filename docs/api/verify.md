# Verify API group

`client.verify` — operations grouped under the partner spec's `Verify` tag.

| Method | Operation | HTTP | Path |
| --- | --- | --- | --- |
| `ping()` | `get-ping` | GET | `/v2/ping` |
| `account()` | `get-agent-account` | GET | `/v2/account` |
| `history_by_date_range(date_from, date_to)` | `payment-history` | GET | `/v2/historystd?timestamp_from=&timestamp_to=` |
| `history_by_ptn(ptn)` | `payment-history` | GET | `/v2/historystd?ptn=` |
| `history_by_trid(trid)` | `payment-history` | GET | `/v2/historystd?trid=` |
| `verify_transaction(ptn=None, trid=None)` | `verify-transaction` | GET | `/v2/verifytx[?ptn=][&trid=]` |

## `ping() -> Ping`

Authenticated round-trip probe. Returns the server time, server-emitted
protocol version, the nonce echoed from the request, and the public key of
the caller. Useful for verifying credential setup end to end.

## `account() -> Account`

Returns the agent profile: agent identity (id, name, address, phone),
collector company info, current balance, and the daily collection limit
(max + remaining; remaining resets at 00:00 UTC).

## history methods

Three convenience wrappers over the same `/v2/historystd` endpoint with
different query parameters. All return `list[PaymentStatus]`.

For `history_by_date_range`, the partner server expects **ISO 8601 datetime**
strings for `timestamp_from`/`timestamp_to` (e.g. `2026-05-20T00:00:00Z`),
not bare dates. The method accepts any string and forwards it verbatim — the
caller is responsible for the format.

## `verify_transaction(ptn=None, trid=None) -> list[PaymentStatus]`

Look up the live status of a previously issued collection by `ptn` or by your
own `trid`. At least one is required, otherwise the method raises
`ValueError`.

## `PaymentStatus`

`status` is one of `SUCCESS`, `ERRORED`, `REVERSED`, `ERROREDREFUNDED`,
`PENDING`, `DEBITED`, `INPROCESS`, `UNDERINVESTIGATION`, or `UNKNOWN`. The
last five are not final: keep polling `verify_transaction`. `UNKNOWN` stands
for any status this version of the library does not know.

`trid` is `None` for payments made without one. `error_code` is an `int`, or a
`str` when the provider's code is not numeric. `commission` (`earnings`,
`currency`) is set only when the feature is enabled for the service.
