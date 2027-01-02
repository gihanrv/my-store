# Infrastructure Design

**IaC:** Terraform  
**Primary region:** `ap-southeast-1` (Singapore)  
**Layout:** `infrastructure/terraform/modules/*` + `environments/{dev,staging,prod}`  
**CI/CD:** GitHub Actions with OIDC → AWS

## AWS resources (MVP)

| Service | Use |
|---------|-----|
| Lambda (API) | FastAPI + Mangum modular monolith |
| Lambda (Worker) | Invoice PDF + SES send |
| API Gateway HTTP API | JWT authorizer, routes to API Lambda |
| Aurora PostgreSQL Serverless v2 | System of record |
| Cognito User Pool + App Clients | AuthN |
| S3 | Frontend bucket; private invoices bucket |
| CloudFront | SPA + API custom domain distribution(s) |
| SQS + DLQ | Async invoice/email |
| SES | Transactional email |
| EventBridge Scheduler | Low-stock digest, reconcilation reminders, log retention jobs |
| Secrets Manager | DB creds, origin verify secret, optional app secrets |
| KMS | CMK for invoice bucket / secrets where required |
| CloudWatch Logs/Alarms | Ops signals |
| AWS Budgets | Cost alerts |
| IAM | Least-privilege roles; GitHub OIDC providers |
| VPC | Private subnets for Lambda + Aurora; VPC endpoints |

## Explicitly excluded

EKS, ECS, EC2 always-on, ALB (unless later justified), NAT Gateway (MVP), Redis, Kafka, ElastiCache.

## Network design

```
Public subnets: none required for compute (CloudFront/API GW are public AWS managed)
Private subnets: Aurora + Lambdas
VPC endpoints: S3 (gateway), Secrets Manager, SQS, Logs, STS, (SES if available)
Security groups:
  - Lambda SG: egress to Aurora SG + endpoints
  - Aurora SG: ingress 5432 from Lambda SG only
```

## Frontend delivery

1. Vite build → S3  
2. CloudFront OAC to S3  
3. Cloudflare orange-cloud to CloudFront custom domain  
4. SPA routing: CloudFront function for `index.html` fallback  

## Database capacity guidance

| Env | Min ACU | Max ACU | Notes |
|-----|---------|---------|-------|
| dev | 0 | 1 | Auto-pause OK |
| staging | 0 or 0.5 | 2 | Perf tests may need 0.5 |
| prod | **0** (auto-pause; accept resume delay) | 2–4 | Start small; alarm on ACU high |

Engine: Aurora PostgreSQL version supporting Serverless v2 + (if used) auto-pause (e.g. ≥ 16.3 / 15.7 / 14.12 / 13.15 per AWS docs).

## Lambda guidance

- Memory: start 512–1024 MB API; measure  
- Timeout: API 29s max via HTTP API practical limit; worker 60–120s for PDF  
- Reserved concurrency: set explicitly to protect Aurora  
- No provisioned concurrency in MVP (cost)  
- Reuse DB connections on warm invoke; open ≤1 connection per concurrent execution  

## CI/CD flow

Implemented workflows (Phase 9):

- `.github/workflows/ci.yml` — PR/push gates  
- `.github/workflows/release.yml` — tag/`workflow_dispatch` release artifacts (+ optional gated AWS deploy)

### Pull request
Lint → typecheck → unit/integration → security scanners → Terraform validate/Checkov → frontend build

### Release (GitHub)
1. Push tag `vX.Y.Z` **or** run **Release** workflow manually  
2. Build `lambda-api.zip`, `lambda-worker.zip`, `frontend-dist.tgz`  
3. Publish GitHub Release with those assets  
4. Optional: set `deploy_aws=true` only after OIDC role + AWS resources exist  

### Deploy (staging auto / prod approval) — when AWS is authorized
1. OIDC auth  
2. Build backend zip + frontend assets  
3. `terraform plan` (artifact)  
4. Approval (prod)  
5. `terraform apply`  
6. Controlled Alembic migrate (forward-only in prod)  
7. Deploy Lambda versions + alias shift  
8. Sync S3 + CloudFront invalidate  
9. Smoke tests  
10. Health check  

### Rollback
- Lambda: shift alias to previous version  
- Frontend: redeploy prior artifact + invalidate  
- DB: **forward fix** preferred; restore from PITR only with runbook (never auto-destroy)

## Monitoring & alarms

- Lambda errors, throttles, duration p95  
- API Gateway 5xx, latency  
- SQS DLQ depth > 0  
- Aurora ConnectTargetLatency / ACU / CPU  
- Budget actual vs forecast  

## Cloudflare

- Zone: **`cerridwenhealing.com`**
- Hosts: `app.cerridwenhealing.com` (SPA), `api.cerridwenhealing.com` (API)
- DNS A/AAAA/CNAME proxied  
- WAF + bot protections  
- DNSSEC  
- Transform rule: inject `X-Origin-Verify`  
- Document that Cloudflare ≠ full app security  
- SES: verify sending domain `cerridwenhealing.com`  

## Backup & recovery (preview)

Full runbook in Phase 13. Minimum:

- Aurora PITR enabled  
- Quarterly restore drill to isolated cluster  
- Invoice bucket versioning  
- Document RPO/RTO targets after OD confirmation  
