# Phase 1 Summary — Architecture & Requirements

**Date:** 2027-01-01  
**Repo state:** Initialized empty → documentation monorepo seed  

## 1. Business requirements (condensed)

Build a secure, low-cost AWS serverless system for a small Reiki Spiritual Center to manage customers, dual-mode inventory (unit/weight), custom crystal bracelet sales, payments (cash/card reference/transfer/split), PDF invoices + email, accounting reports, RBAC, audit logs, monitoring, IaC, and CI/CD — without Kubernetes or always-on servers.

## 2. Missing business decisions

Tracked in [open-decisions.md](open-decisions.md). **Blocking** items: currency, tax, refund/discount/negative-stock policies, invoice identity/numbering, card workflow, partial payment rules, AWS region, domains, Cloudflare readiness, Aurora min ACU, SES identity, GitHub/OIDC, customer signup & MFA bootstrap.

## 3. Proposed architecture

Cloudflare → CloudFront → (S3 SPA | API Gateway → Lambda FastAPI monolith) → Aurora + SQS/Worker/SES + private S3 invoices; Cognito auth. See [overview.md](overview.md).

## 4. Database schema

Normalized PostgreSQL design with immutable financial/inventory movements, RBAC tables, import jobs, notifications. See [../database/schema.md](../database/schema.md).

## 5. API contracts

Versioned REST `/v1` with permissioned routes, decimal strings, idempotent sale finalize. See [../api/contracts.md](../api/contracts.md).

## 6. Security model

Cognito + PKCE + staff MFA; DB RBAC deny-by-default; object-level checks; origin verify; private data stores; CI security scanners. See [../security/model.md](../security/model.md).

## 7. Testing strategy

pytest unit/integration (Testcontainers), Playwright E2E (10 scenarios), Locust on staging, static analysis gates, coverage thresholds. See [../testing/strategy.md](../testing/strategy.md).

## 8. Infrastructure design

Terraform modules for serverless stack; VPC + endpoints (no NAT MVP); GitHub OIDC; alarms & budgets. See [../operations/infrastructure.md](../operations/infrastructure.md) and [../operations/cost-estimate.md](../operations/cost-estimate.md).

## Design decisions locked (ADRs)

ADR-001…012 in [decisions.md](decisions.md), including: modular monolith, direct Postgres (not Data API), no RDS Proxy yet, Decimal money, immutable ledger, idempotent sales, private invoices, origin verify, no NAT MVP.

## Implemented files (Phase 1)

```
README.md
docs/architecture/overview.md
docs/architecture/open-decisions.md
docs/architecture/decisions.md
docs/architecture/phase-1-summary.md
docs/database/schema.md
docs/api/contracts.md
docs/security/model.md
docs/testing/strategy.md
docs/operations/infrastructure.md
docs/operations/cost-estimate.md
```

Plus empty package placeholders for the agreed monorepo layout.

## Tests run

None applicable (documentation-only phase). No application code yet — **no functionality claimed**.

## Decision update (2027-01-01)

Owner confirmed: LKR; prices already tax-inclusive (no % breakdown); discounts/refunds via admin-generated codes; never negative stock; legal name **Cerridwen Spiritual Healing Academy**; domains under **cerridwenhealing.com**; region `ap-southeast-1`; Aurora min ACU 0; staff-only signup.

## Unresolved issues

- Optional **registration IDs** for invoice footer  
- Invoice number format (default `CSHA-YYYY-######`)  
- Cloudflare/SES/GitHub account wiring  
- Exact Lambda Python runtime at scaffolding time  

## Next phase entry criteria

Phase 2 (schema + Alembic) can start now with locked decisions + assumptions.
