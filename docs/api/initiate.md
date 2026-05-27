# Initiate API group

`client.initiate` — lookups and quotes that prepare a payment collection.

| Method | Operation | HTTP | Path |
| --- | --- | --- | --- |
| `bills(merchant, service_id, service_number)` | `get-bills` | GET | `/v2/bill?merchant=&serviceid=&serviceNumber=` |
| `subscriptions(merchant, service_id, service_number=, customer_number=)` | `search-subscription` | GET | `/v2/subscription?merchant=&serviceid=[&serviceNumber=][&customerNumber=]` |
| `quote(QuoteRequest)` | `quote-standard` | POST | `/v2/quotestd` |

## `bills(...) -> list[Bill]`

Search for `SEARCHABLE_BILL`-type payment items for a customer's service
number. Returns at least one `Bill` per pending outstanding amount.

## `subscriptions(...) -> list[Subscription]`

Search for `SUBSCRIPTION`-type payment items. At least one of
`service_number` or `customer_number` must be provided — the wrapper
raises `ValueError` if both are omitted.

## `quote(QuoteRequest) -> QuoteResponse`

Issue a quote on a specific `pay_item_id` for the given `amount`. The
quote expires at `expires_at`; `client.confirm.collect(...)` must be called
against the quote id before that time.

Spec reference: [../partner-spec/s3p_3.2.0_openapi_specs_partner.yml](../partner-spec/s3p_3.2.0_openapi_specs_partner.yml).
