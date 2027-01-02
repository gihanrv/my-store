# Phase 3 Summary — Authentication & Authorization

**Date:** 2027-01-01  
**Status:** Complete (tests passing)

## Implemented

- FastAPI app + Mangum Lambda handler (`app/main.py`)
- Cognito JWT verification (issuer, signature via JWKS, token_use, client_id/aud, exp)
- Local/test HS256 auth mode (blocked in staging/production)
- Principal resolution from `users` + RBAC permissions (deny by default)
- Object-level customer access helper (`Principal.require_customer_access`)
- Endpoints:
  - `GET /health`
  - `GET /v1/me`
  - `POST/GET /v1/authorization-codes`
  - `GET /v1/reports/financial/summary` (authz guard for Phase 7)
- Origin-verify middleware (optional enforce), security headers, CORS allowlist
- Problem+JSON error responses

## Design decisions

1. Application RBAC is authoritative; Cognito only authenticates identity (`sub`).
2. Staff users must be provisioned in DB before API access (no auto-create on first login in MVP).
3. Auth codes are hashed (SHA-256); plaintext returned once on create.
4. `auth_mode=test` cannot run when `environment` is staging/production.

## Tests

```
cd backend && pytest -q
```

Includes missing/invalid/expired tokens, unprovisioned identity, FRONT_DESK financial 403,
ACCOUNTANT financial 200, auth-code generate permissions, single-use redeem.

## Unresolved / next

- Terraform Cognito pool + MFA (Phase 9)
- Staff invite / Cognito admin create-user workflow UI (Phase 8)
- Full customer/invoice IDOR route matrix expands in Phases 4–6
