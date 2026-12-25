# Confirm API group

`client.confirm` — executes a payment collection against a quote.

| Method | Operation | HTTP | Path |
| --- | --- | --- | --- |
| `collect(CollectionRequest)` | `confirm-transaction` | POST | `/v2/collectstd` |

## `collect(CollectionRequest) -> CollectionResponse`

Executes the collection. **This is the only endpoint that moves money.**
The smoke harness intentionally never calls it from the quote-only
scenarios; the cash-in scenario can opt into a real call by setting
`cashin.collect: true` in `smoke-test.json`.

Required `CollectionRequest` fields:

- `quote_id` — from a prior `client.initiate.quote(...)` call.
- `customer_phonenumber` — international format, digits only, no leading
  `+`. E.g. `237699999999`.
- `customer_emailaddress` — for regulatory compliance.

Conditionally required (per the originating `Service` definition):

- `customer_name` when `service.is_req_customer_name`.
- `customer_address` when `service.is_req_customer_address`.
- `customer_number` when `service.is_req_customer_number`.
- `service_number` when `service.is_req_service_number`.

Optional:

- `trid`: your own external transaction reference. The API does **not**
  enforce uniqueness; you do. Always pass one and store it before sending:
  it is the only way to find the payment when the response is lost.
- `tag` — free-form, max 50 chars, echoed in `PaymentStatus`.
- `callback_url`, `cdata` — webhook URL / extended payload.

**Status semantics**: when `x-api-version: 3.0.0` is set (the library
default), a server-side `SUCCESS` is rewritten to `PENDING`. Use
`client.verify.verify_transaction(ptn)` or your registered callback to
observe the final status. [verify.md](verify.md) lists the statuses that are not final.

**Unknown outcome**: after a lost response, a timeout, a 408, or a 5xx the
payment may have been executed. Look it up with
`client.verify.verify_transaction(trid=...)` before paying again. Any other
4xx is a definite rejection.
