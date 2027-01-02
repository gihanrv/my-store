# Phase 5 Summary — Bracelet Builder & Sales

**Date:** 2027-01-01  
**Status:** Complete (local code + tests only; no AWS resources)

## Implemented

- Bracelet quote pricing (components + assembly + optional discount)
- Atomic bracelet sale finalize with:
  - stock row locks / deductions
  - historical price snapshots on sale items + bracelet components
  - split payments (cash/card terminal reference/transfer)
  - idempotency key replay
  - invoice stub (`PENDING_GENERATION`, number `CSHA-YYYY-######`)
- Refunds with admin authorization codes (partial supported)
- Sale get/list with object-level customer denial
- Decimal money helpers; tax_total stays `0.00` (tax-inclusive prices)

## Endpoints

- `POST /v1/bracelets/quotes`
- `POST /v1/sales/bracelets/finalize` (`Idempotency-Key` required)
- `GET /v1/sales`, `GET /v1/sales/{id}`
- `POST /v1/sales/{id}/cancel` (drafts only)
- `POST /v1/sales/{id}/refunds`

## Tests

Pricing unit tests + API integration for quote/finalize, idempotency, insufficient stock, payment mismatch, discount/refund codes, cross-customer sale access denial.

## Next

Phase 6 — PDF invoice generation + async email queue (still local/mocked until infra phase). **Done** — see [phase-6-summary.md](phase-6-summary.md).
