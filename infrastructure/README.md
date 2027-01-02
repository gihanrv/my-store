# Infrastructure (Terraform)

Cerridwen Spiritual Healing Academy — AWS serverless stack for `ap-southeast-1`.

**Important:** Do **not** run `terraform apply` (or create paid AWS resources) until explicitly authorized. This repo ships IaC + CI only.

## Layout

```
terraform/
  modules/
    network/        VPC, private subnets, SGs, S3 gateway endpoint
    aurora/         Aurora PostgreSQL Serverless v2 + Secrets Manager
    cognito/        User pool (admin-create only, MFA ON) + SPA client
    storage/        Frontend + private invoices buckets
    messaging/      Invoice SQS + DLQ
    lambda_api/     FastAPI/Mangum API Lambda
    lambda_worker/  Invoice worker Lambda + SQS mapping
    apigateway/     HTTP API + Cognito JWT authorizer
    github_oidc/    GitHub Actions OIDC deploy role
  environments/
    dev/
    staging/
    prod/
```

## Local validate

```bash
cd infrastructure/terraform/environments/dev
terraform init -backend=false
terraform validate
```

`enable_compute` defaults to `false` so validation does not require Lambda zip files.

## First AWS apply (when authorized)

1. Create remote state bucket + lock table
2. Uncomment `backend "s3"` in `versions.tf`
3. Set `github_org` / `github_repo` in tfvars
4. `terraform apply` foundation (`enable_compute=false`)
5. Build `backend/dist/lambda-api.zip` via `backend/scripts/package_lambda.sh`
6. Re-apply with `enable_compute=true`
7. Wire Cloudflare → CloudFront / custom domains
