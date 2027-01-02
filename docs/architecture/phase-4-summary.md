# Phase 4 Summary — Customers & Inventory

**Date:** 2027-01-01  
**Status:** Complete

## Implemented

### Customers
- Create / update / search / get with RBAC + object-level customer access
- Purchase history endpoint (reads sales; empty until Phase 5)
- CSV export (`customers:export`)
- CSV import upload → preview → commit (no silent overwrite; no Cognito user creation)
- Google Sheets stub endpoint (explicitly deferred)
- Email normalization + duplicate detection (DB + within-file)

### Products & inventory
- Categories create/list
- Products create/list/get/update/archive for UNIT_BASED and WEIGHT_BASED
- `purchase_cost` redacted unless `products:cost:read`
- Stock adjustments with `SELECT … FOR UPDATE`, immutable movements, hard ban on negative stock
- Movement listing and low-stock detection

## Tests
Unit + API integration coverage for registration, invalid email, duplicates, unauthorized export/import, cross-customer denial, stock adjust/oversell, weight products, cost redaction.

## Next
Phase 5 — bracelet builder and sales finalization (uses inventory locking + customer records).
