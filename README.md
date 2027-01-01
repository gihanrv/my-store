# Reiki Spiritual Center Management System

Secure, serverless business management application for a small Reiki Spiritual Center.

**Status:** Phase 9 complete — Terraform + GitHub Actions release pipeline (no AWS apply yet)  
**Note:** Local development/testing only so far — no AWS resources created or purchased.  
**Business:** Cerridwen Spiritual Healing Academy · Colombo · **Domain:** cerridwenhealing.com  
**Region:** `ap-southeast-1` · **Currency:** LKR · **Tax:** included in price (no breakdown)

## Purpose

Support day-to-day center operations:

- Customer management
- Product & inventory management (unit-based, weight-based, timed services)
- Custom crystal bracelet creation and sales
- Cash / card / transfer payment recording (no raw card data)
- Invoice generation and email delivery
- Accounting and financial reporting
- Role-based access control and audit logging

## Architecture (summary)

```
Browser → Cloudflare (DNS/WAF/TLS) → CloudFront
                                      ├─ S3 (React SPA)
                                      └─ API Gateway HTTP API → Lambda (FastAPI/Mangum)
                                                              ├─ Aurora PostgreSQL Serverless v2
                                                              ├─ SQS → Worker Lambda → SES
                                                              └─ S3 (private invoices)
Auth: Amazon Cognito (OIDC + PKCE; MFA for staff) — local uses AUTH_MODE=test
```

Full design: [docs/architecture/overview.md](docs/architecture/overview.md)

## Repository layout

```
online-shop/
  backend/          FastAPI modular monolith
  frontend/         React + Vite + MUI staff SPA
  infrastructure/   Terraform (Phase 9)
  tests/            E2E (Playwright) + Locust (Phase 12)
  docs/             Architecture, security, ops, testing
```

## Implementation phases

| Phase | Focus | Status |
|------:|-------|--------|
| 1 | Architecture & requirements | Done |
| 2 | Database schema & migrations | Done |
| 3 | Authentication & authorization | Done |
| 4 | Customer & inventory | Done |
| 5 | Bracelet builder & sales | Done |
| 6 | Invoices & email | Done |
| 7 | Accounting & reporting | Done |
| 8 | Frontend | Done |
| 9 | Infrastructure & CI/CD | **Done** (code only) |
| 10 | Security hardening | Next |
| 11 | Unit & integration testing | Pending |
| 12 | Performance & E2E testing | Pending |
| 13 | Production readiness | Pending |

## Local development

### Backend

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
# Postgres via Docker / local URL in .env
AUTH_MODE=test ENVIRONMENT=local uvicorn app.main:app --reload --port 8000
```

### Frontend

```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```

Bootstrap a staff user at `http://localhost:5173/login` (local test auth only).

### Release (GitHub Actions)

```bash
git tag v0.1.0
git push origin v0.1.0
```

Or run **Actions → Release → Run workflow**. That builds Lambda zips + frontend assets and publishes a GitHub Release. AWS deploy is opt-in (`deploy_aws=true`) and stays off until OIDC/AWS are configured.

## Documentation index

| Topic | Document |
|-------|----------|
| Architecture | [docs/architecture/overview.md](docs/architecture/overview.md) |
| Open decisions | [docs/architecture/open-decisions.md](docs/architecture/open-decisions.md) |
| ADRs | [docs/architecture/decisions.md](docs/architecture/decisions.md) |
| Database schema | [docs/database/schema.md](docs/database/schema.md) |
| API contracts | [docs/api/contracts.md](docs/api/contracts.md) |
| Security model | [docs/security/model.md](docs/security/model.md) |
| Testing strategy | [docs/testing/strategy.md](docs/testing/strategy.md) |
| Infrastructure | [docs/operations/infrastructure.md](docs/operations/infrastructure.md) |
| Phase 8 SPA | [docs/architecture/phase-8-summary.md](docs/architecture/phase-8-summary.md) |
| Phase 9 infra/CI | [docs/architecture/phase-9-summary.md](docs/architecture/phase-9-summary.md) |
| Terraform | [infrastructure/README.md](infrastructure/README.md) |

## Non-negotiables

- No Kubernetes / EKS / ECS / always-on EC2
- No hardcoded secrets or account IDs
- No synthetic data in production
- Monetary values use `Decimal` only
- Financial history is immutable (reversals/adjustments only)
- Authorization enforced on every protected backend endpoint

## License

Proprietary — Reiki Spiritual Center. All rights reserved.
