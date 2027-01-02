# Architecture Overview

**Project:** Reiki Spiritual Center Management System  
**Phase:** 1  
**Style:** Modular monolith on AWS serverless  
**Last updated:** 2027-01-01

## 1. Business requirements summary

The center needs a low-maintenance system for staff to manage customers, crystal inventory, custom bracelet builds, sales, payments, invoices, and accounting — with customers able to view their own purchase history and invoices.

### In scope (MVP)

| Domain | Capabilities |
|--------|----------------|
| Identity | Cognito login; staff MFA; customer self-registration |
| Customers | CRUD, search, purchase history, CSV import with preview, export |
| Products | Unit-based and weight-based products, categories, suppliers |
| Inventory | Stock adjust, movements, low-stock alerts, concurrency-safe deductions |
| Bracelets | Multi-component builder, assembly charges, discounts, atomic sale |
| Sales | Cash/card/transfer/split payments; refunds; idempotent finalize |
| Invoices | PDF generation, private S3 storage, SES email via async queue |
| Accounting | Daily/weekly/monthly reports, expenses, CSV/Excel export |
| Admin | Roles/permissions, business settings, audit log viewing |
| Ops | IaC, CI/CD, monitoring, budgets, automated tests |

### Explicitly out of scope (MVP)

- Processing or storing raw payment-card PANs / CVV
- Live payment gateway charge capture (card terminal is external; we store reference only)
- Google Sheets live sync (interface stub only)
- Creating login credentials from CSV-imported customers
- Microservices, Redis, Kafka, EKS/ECS/EC2
- Audited statutory financial statements (reports are operational, not audit-certified)

## 2. Logical architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     Customer / Staff Browser                 │
└───────────────────────────────┬─────────────────────────────┘
                                │
                                v
┌─────────────────────────────────────────────────────────────┐
│  Cloudflare: DNS · WAF · DDoS · HTTPS · DNSSEC · Bot Mgmt   │
└───────────────────────────────┬─────────────────────────────┘
                                │
                                v
┌─────────────────────────────────────────────────────────────┐
│                     Amazon CloudFront                        │
│         Origin secret header validation + caching            │
└───────────────┬─────────────────────────────┬───────────────┘
                │                             │
                v                             v
        ┌───────────────┐           ┌─────────────────────┐
        │  S3 Frontend  │           │ API Gateway HTTP API│
        │  (React SPA)  │           │  JWT authorizer     │
        └───────────────┘           └──────────┬──────────┘
                                               │
                                               v
                                    ┌─────────────────────┐
                                    │  Lambda: API app    │
                                    │  FastAPI + Mangum   │
                                    │  Modular monolith   │
                                    └──────────┬──────────┘
                         ┌─────────────────────┼─────────────────────┐
                         v                     v                     v
              ┌──────────────────┐   ┌─────────────────┐   ┌─────────────────┐
              │ Aurora PostgreSQL│   │ SQS (+ DLQ)     │   │ S3 Invoices     │
              │ Serverless v2    │   │ invoice/email   │   │ private + KMS   │
              │ (private subnets)│   └────────┬────────┘   └─────────────────┘
              └──────────────────┘            │
                                              v
                                   ┌─────────────────────┐
                                   │ Lambda: Worker      │
                                   │ PDF + SES send      │
                                   └─────────────────────┘

Cross-cutting: Cognito · Secrets Manager · EventBridge Scheduler ·
CloudWatch · AWS Budgets · CloudTrail · IAM (OIDC CI/CD)
```

## 3. Application structure (modular monolith)

Single FastAPI deployable with module packages. Routes stay thin; business logic lives in services; persistence in repositories.

```
backend/app/modules/
  auth/
  users/
  customers/
  products/
  inventory/
  bracelets/
  sales/
  payments/
  invoices/
  accounting/
  reporting/
  notifications/
  audit/
  admin/
```

Shared cross-cutting code:

```
backend/app/core/          config, security, db, logging, errors
backend/app/integrations/  s3, ses, sqs, cognito
```

## 4. Database connectivity decision

| Option | Pros | Cons | Verdict |
|--------|------|------|---------|
| **Direct PostgreSQL (psycopg)** | Full SQLAlchemy 2 + Alembic; `SELECT FOR UPDATE`; real transactions | Lambda must be in VPC; manage connection reuse / concurrency | **Selected** |
| Aurora Data API | No VPC/NAT for DB access; works with auto-pause well | Weak ORM fit; 1 MiB payload cap; awkward for row locks & complex txns | Rejected for MVP |
| RDS Proxy | Connection multiplexing; surge handling | Extra cost; **prevents Aurora auto-pause to 0 ACU** | Deferred (scale path) |

**Selected approach**

1. Lambda functions in private VPC subnets.
2. Aurora Serverless v2 in private subnets (no public access).
3. Direct TLS connections via SQLAlchemy 2 + `psycopg` (v3), with connection reuse on warm Lambdas and **NullPool** (or max 1 connection per invocation) to avoid pool pile-up.
4. **Reserved concurrency** on API + worker Lambdas sized below Aurora `max_connections` for the chosen ACU.
5. VPC interface/gateway endpoints for S3, Secrets Manager, SQS, CloudWatch Logs, STS — **no NAT Gateway** in MVP (major cost saver).
6. SES via VPC endpoint where region supports it; otherwise route email through worker design that uses approved egress pattern documented in ops runbook.
7. Dev/staging: consider Aurora min ACU `0` (auto-pause). Production: prefer min ACU `0.5` unless the business accepts ~15s resume latency after idle.

## 5. Origin security (Cloudflare → AWS)

Cloudflare does **not** automatically block direct origin access. Controls:

| Layer | Control |
|-------|---------|
| DNS | Only Cloudflare-proxied hostnames published |
| CloudFront | Origin Access Control (OAC) for S3; custom origin for API |
| Shared secret | Cloudflare Transform Rule adds `X-Origin-Verify` header; CloudFront Function / Lambda@Edge or API Gateway middleware rejects missing/wrong value |
| API Gateway | JWT authorizer (Cognito); throttle; optional WAF on CloudFront |
| Secrets rotation | Origin verify secret in Secrets Manager; dual-secret rotate window |
| Hardening | Do not publish raw `*.cloudfront.net` or API Gateway default URLs; custom domains only |

## 6. Async invoice / email flow

1. Sale finalizes → `invoices` row `PENDING_GENERATION` + SQS message (idempotent message id = invoice id).
2. Worker generates PDF (ReportLab in MVP; WeasyPrint optional later), stores in private S3 (local dir in `STORAGE_MODE=local`), updates invoice status.
3. Worker sends email via SES; records `notification_events`.
4. Failures → retry with backoff → DLQ → CloudWatch alarm.
5. Duplicate send prevention via notification event unique constraint on `(invoice_id, channel, purpose)`.

## 7. Environments

| Env | Purpose |
|-----|---------|
| `dev` | Developer sandbox; Aurora may scale to 0 |
| `staging` | Pre-prod; parity with prod config; perf/E2E target |
| `prod` | Live; change management + manual approval in CI |

## 8. Related documents

- [Open decisions](open-decisions.md) — **requires business input**
- [Architecture decisions (ADRs)](decisions.md)
- [Database schema](../database/schema.md)
- [API contracts](../api/contracts.md)
- [Security model](../security/model.md)
- [Infrastructure](../operations/infrastructure.md)
- [Cost estimate](../operations/cost-estimate.md)
- [Testing strategy](../testing/strategy.md)
