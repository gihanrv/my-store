# Phase 8 Summary — Frontend SPA

**Date:** 2027-01-01  
**Status:** Complete (local SPA + test/dev auth; Cognito Hosted UI deferred to infra)

## Implemented

- Vite + React + TypeScript + MUI staff console
- Brand-forward login / local bootstrap (`POST /v1/dev/bootstrap`, `POST /v1/dev/login` when `AUTH_MODE=test`)
- Role-gated navigation from `GET /v1/me` permissions
- Front desk: checkout (products + services), bracelet builder, customers, sales/invoices
- Admin: catalog create (incl. SERVICE), authorization codes
- Accountant: financial reports + CSV export, expenses
- Invoice PDF download via authenticated local file URL

## Run locally

```bash
# API (example)
cd backend
AUTH_MODE=test ENVIRONMENT=local uvicorn app.main:app --reload --port 8000

# SPA
cd frontend
cp .env.example .env
npm install
npm run dev
```

Open `http://localhost:5173`, bootstrap a `FRONT_DESK` user, then sign in.

## Deferred

- Cognito Authorization Code + PKCE (Phase 9+)
- Staff invite / Cognito admin create-user UI against live pool
- Customer self-service portal polish
- Playwright E2E (Phase 12)

## Next

Phase 9 — infrastructure and CI/CD. **Done** — see [phase-9-summary.md](phase-9-summary.md).
