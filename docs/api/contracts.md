# API Contracts (Draft)

**Style:** REST JSON over HTTPS  
**Gateway:** API Gateway HTTP API  
**Auth:** `Authorization: Bearer <Cognito access or ID token>`  
**Money:** JSON strings for decimals, e.g. `"1200.00"`  
**IDs:** UUID strings  
**Errors:** RFC 7807-inspired `{ "type", "title", "status", "detail", "instance", "request_id" }`  
**Idempotency:** header `Idempotency-Key` on create/finalize money mutations  

Base path: `/v1`

OpenAPI artifact will be generated from FastAPI in later phases (`/openapi.json`).

## Auth & session

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/v1/me` | Required | Current user profile + roles + permissions |
| POST | `/v1/auth/exchange` | Optional | If using cookie bridge — **likely unused**; SPA talks to Cognito directly |
| POST | `/v1/dev/bootstrap` | Local only | Create staff user + mint HS256 token (`AUTH_MODE=test`) |
| POST | `/v1/dev/login` | Local only | Mint token for existing staff email (`AUTH_MODE=test`) |

Login/logout/password/MFA are Cognito Hosted UI or Amplify/oidc-client — not custom password endpoints.

## Users & admin

| Method | Path | Permission |
|--------|------|------------|
| GET | `/v1/users` | `users:read` |
| POST | `/v1/users` | `users:write` (SYSTEM_OWNER/ADMIN scoped) |
| PATCH | `/v1/users/{id}` | `users:write` |
| PUT | `/v1/users/{id}/roles` | `roles:assign` (SYSTEM_OWNER) |
| GET | `/v1/audit-logs` | `audit:read` |
| GET/PATCH | `/v1/settings` | `settings:read` / `settings:write` |

## Customers

| Method | Path | Permission |
|--------|------|------------|
| POST | `/v1/customers` | `customers:write` |
| GET | `/v1/customers` | `customers:read` (search/filter/page) |
| GET | `/v1/customers/{id}` | `customers:read` or own |
| PATCH | `/v1/customers/{id}` | `customers:write` or own limited fields |
| GET | `/v1/customers/{id}/purchases` | `customers:read` or own |
| POST | `/v1/customers/imports` | `customers:import` |
| POST | `/v1/customers/imports/{job_id}/preview` | `customers:import` |
| POST | `/v1/customers/imports/{job_id}/commit` | `customers:import` |
| GET | `/v1/customers/export` | `customers:export` |

## Products & inventory

| Method | Path | Permission |
|--------|------|------------|
| POST | `/v1/products` | `products:write` | Supports `UNIT_BASED`, `WEIGHT_BASED`, `SERVICE` |
| GET | `/v1/products` | `products:read` | Optional `unit_type` filter |
| GET | `/v1/services` | `products:read` | Active timed services convenience list |
| GET | `/v1/products/{id}` | `products:read` |
| PATCH | `/v1/products/{id}` | `products:write` |
| POST | `/v1/products/{id}/archive` | `products:write` |
| POST | `/v1/inventory/adjustments` | `inventory:adjust` | Rejects `SERVICE` offerings |
| GET | `/v1/inventory/movements` | `inventory:read` |
| GET | `/v1/inventory/low-stock` | `inventory:read` |

Cost fields (`purchase_cost`) omitted unless `products:cost:read`.

## Bracelets & sales

| Method | Path | Permission |
|--------|------|------------|
| POST | `/v1/bracelets/quotes` | `sales:write` | Bracelet price preview; no stock mutation |
| POST | `/v1/sales/bracelets/finalize` | `sales:write` | Bracelet finalize; **Idempotency-Key required** |
| POST | `/v1/sales/quotes` | `sales:write` | Standard/mixed product+service quote |
| POST | `/v1/sales/finalize` | `sales:write` | Mixed catalog finalize on one invoice; **Idempotency-Key required** |
| GET | `/v1/sales` | `sales:read` |
| GET | `/v1/sales/{id}` | `sales:read` (object-level) |
| POST | `/v1/sales/{id}/refunds` | `refunds:write` + valid admin auth code |
| POST | `/v1/sales/{id}/cancel` | `sales:cancel` |
| POST | `/v1/authorization-codes` | `auth_codes:generate` (ADMIN/SYSTEM_OWNER) |
| GET | `/v1/authorization-codes` | `auth_codes:read` (metadata only; never plaintext reuse) |

### Example: bracelet quote request

```json
{
  "customer_id": "018f...",
  "components": [
    { "product_id": "018f...", "quantity_units": 5 },
    { "product_id": "018f...", "quantity_units": 4 },
    { "product_id": "018f...", "quantity_units": 3 }
  ],
  "assembly_product_id": "018f...",
  "discount": { "type": "AMOUNT", "value": "0.00", "reason": null }
}
```

### Example: mixed product + service finalize (idempotent)

```http
POST /v1/sales/finalize
Idempotency-Key: 7c9e6679-7425-40de-944b-e07fc1f90ae7
Content-Type: application/json

{
  "customer_id": "018f...",
  "lines": [
    { "product_id": "018f...", "quantity_units": 2 },
    { "product_id": "018f...", "quantity_units": 1 }
  ],
  "payments": [
    { "method": "CASH", "amount": "3600.00" }
  ]
}
```

`SERVICE` lines use `quantity_units` (sessions) at fixed LKR `selling_price` and do not deduct stock. Product lines on the same invoice deduct inventory as usual.

## Invoices

| Method | Path | Permission |
|--------|------|------------|
| GET | `/v1/me/invoices` | own only |
| GET | `/v1/invoices/{id}` | `invoices:read` or own |
| GET | `/v1/invoices/{id}/download` | returns short-lived URL after authz |
| GET | `/v1/invoices/files/{key}` | local storage file fetch after authz + expiry |
| POST | `/v1/invoices/{id}/resend-email` | `invoices:resend` |

Sale finalize enqueues PDF generation + email (sync locally; SQS in infra phase).

## Accounting & reporting

| Method | Path | Permission |
|--------|------|------------|
| GET | `/v1/reports/financial/summary` | `reports:financial:read` | Today’s daily report (Asia/Colombo) |
| GET | `/v1/reports/daily` | `reports:financial:read` | Query `date=` |
| GET | `/v1/reports/weekly` | `reports:financial:read` | Query `week_start=` or `anchor=` |
| GET | `/v1/reports/monthly` | `reports:financial:read` | Query `year=` & `month=` |
| GET | `/v1/reports/export` | `reports:export` (+ financial read) | CSV; `period=daily\|weekly\|monthly` |
| GET/POST | `/v1/expenses` | `expenses:read` / `expenses:write` |
| POST | `/v1/payments/reconcile` | `payments:reconcile` | Status only: `RECONCILED` / `DISPUTED` |

Reports are labeled operational/management — not audited financial statements.  
FRONT_DESK must receive **403** on financial report routes (E2E scenario 9).

## Customer self-service

| Method | Path | Permission |
|--------|------|------------|
| GET | `/v1/me/customer` | CUSTOMER linked profile |
| PATCH | `/v1/me/customer` | limited fields |
| GET | `/v1/me/purchases` | own only |
| GET | `/v1/me/invoices` | own only |

Cross-customer access → **403/404** per security policy (prefer 404 to avoid enumeration where safe).

## Pagination & filtering

Query params: `page` (1-based), `page_size` (max 100), `q`, `status`, `from`, `to`, `sort`.  
Response envelope:

```json
{
  "data": [],
  "page": 1,
  "page_size": 25,
  "total": 0
}
```

## Rate limiting

API Gateway stage throttling + Cloudflare rate rules. Stricter limits on auth-adjacent and import endpoints.
