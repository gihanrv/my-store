# Sellable services MVP

Timed healing/session offerings as catalog items with `unit_type=SERVICE`.

## Scope (stage 1)

- Fixed LKR price + `duration_minutes` (typically 30)
- No inventory / stock adjustments
- FRONT_DESK sells services on the same invoice as products via standard sale finalize
- No booking/scheduling yet

## API

- Create via `POST /v1/products` with `unit_type: "SERVICE"`, `selling_price`, `duration_minutes`
- List via `GET /v1/services` or `GET /v1/products?unit_type=SERVICE`
- Quote: `POST /v1/sales/quotes`
- Finalize (idempotent): `POST /v1/sales/finalize` with `Idempotency-Key`

## Migration

`b7e2c91a4d10_add_service_products` adds `duration_minutes` and expands product unit-type checks.
