# Phase 6 Summary — Invoice Generation & Email

**Date:** 2027-01-01  
**Status:** Complete (local adapters + tests; no AWS resources)

## Implemented

- PDF invoice generation (ReportLab) with OD-07 identity block, line items, payments, LKR totals, tax-inclusive notice
- Local private storage adapter + short-lived download URLs (`STORAGE_MODE=local`)
- Log email adapter for delivery (`EMAIL_MODE=log`)
- Sync invoice pipeline on sale finalize (`QUEUE_MODE=sync`) — same hooks ready for SQS later
- Notification event row for `EMAIL` / `INVOICE_DELIVERY` (unique per invoice)
- Status flow: `PENDING_GENERATION` → `GENERATED` → `EMAIL_QUEUED` → `EMAIL_SENT` (or `EMAIL_FAILED`)
- Object-level invoice access (customers: own only)
- Admin resend email (`invoices:resend`)

## Endpoints

- `GET /v1/invoices/{id}`
- `GET /v1/invoices/{id}/download`
- `GET /v1/invoices/files/{key}` (local-mode file fetch after authz)
- `POST /v1/invoices/{id}/resend-email`
- `GET /v1/me/invoices`

## Tests

Unit PDF render + API integration for generate/email, download bytes, cross-customer denial, front-desk vs admin resend.

## Next

Phase 7 — accounting and reporting. **Done** — see [phase-7-summary.md](phase-7-summary.md).
