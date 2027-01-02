# Phase 9 Summary — Infrastructure & CI/CD

**Date:** 2027-01-01  
**Status:** Complete (Terraform + GitHub Actions code only — **no AWS resources applied**)

## Implemented

### Terraform (`infrastructure/terraform`)
- Modules: network, aurora, cognito, storage, messaging, lambda_api, lambda_worker, apigateway, github_oidc
- Environments: `dev`, `staging`, `prod` (`enable_compute=false` by default)
- Region default: `ap-southeast-1`
- Cognito: admin-create-only + MFA ON
- Aurora Serverless v2 with min ACU 0 (prod deletion protection on)

### Packaging
- `backend/scripts/package_lambda.sh` → `backend/dist/lambda-api.zip`
- Worker entrypoint: `app.worker_handler.handler`

### GitHub Actions
- **CI** (`.github/workflows/ci.yml`): backend lint/type/test, frontend lint/test/build, Terraform fmt/validate, Checkov (soft fail)
- **Release** (`.github/workflows/release.yml`):
  - Trigger: tag `v*.*.*` or `workflow_dispatch`
  - Builds Lambda zips + frontend tarball
  - Publishes GitHub Release assets
  - Optional gated AWS deploy job (`deploy_aws=true`) via OIDC — requires secrets/vars; not enabled by default

## Explicitly not done
- No `terraform apply`
- No AWS account purchases/resources
- Cloudflare DNS/WAF cutover
- Remote state bucket bootstrap

## Next
Phase 10 — security hardening.
