# Masterdata API group

`client.masterdata` — discovery endpoints used to populate a payment UI.

| Method | Operation | HTTP | Path |
| --- | --- | --- | --- |
| `merchants()` | `get-merchant-data` | GET | `/v2/merchant` |
| `services()` | `get-all-services-data` | GET | `/v2/service` |
| `products(service_id=None)` | `get-generic-products` | GET | `/v2/product[?serviceid=]` |
| `vouchers(service_id)` | `get-voucher-products` | GET | `/v2/voucher?serviceid=` |
| `topups(service_id)` | `get-topup-products` | GET | `/v2/topup?serviceid=` |
| `cashins(service_id)` | `get-cashin-products` | GET | `/v2/cashin?serviceid=` |
| `cashouts(service_id)` | `get-cashout-products` | GET | `/v2/cashout?serviceid=` |

`products()` is the only one with an optional `service_id` — the others
require it. Each method returns a list of the corresponding model
(`Product`, `Voucher`, `Topup`, `Cashin`, `Cashout`); all share the
`PaymentItem` shape (`pay_item_id`, `amount_type`, `local_cur`, `name`,
`amount_local_cur`, ...).

**Common error code**: `respCode 41004` on `/v2/voucher` when the service id
is not actually a `VOUCHER` type — the smoke test treats this as a SKIP
rather than a FAIL.

Spec reference: [../partner-spec/s3p_3.2.0_openapi_specs_partner.yml](../partner-spec/s3p_3.2.0_openapi_specs_partner.yml).
