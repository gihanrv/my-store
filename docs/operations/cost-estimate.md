# Cost Estimation (Provisional)

**Currency:** USD  
**Region:** `ap-southeast-1` (Singapore) — locked (OD-11)  
**Disclaimer:** Order-of-magnitude engineering estimate, not a quote. Validate with AWS Pricing Calculator before budget commitment.

## Cost drivers (ranked)

1. Aurora Serverless v2 ACU-hours (and whether min ACU is 0 vs 0.5)  
2. NAT Gateway — **avoided in MVP** via VPC endpoints (~$32+/mo saved)  
3. CloudFront + Cloudflare (Cloudflare often separate subscription)  
4. Lambda GB-seconds + request charges (usually small at this scale)  
5. Secrets Manager, KMS, SQS, SES, CloudWatch logs retention  
6. RDS Proxy — **not in MVP** (~$10–15+/mo if added later)

## Scenarios

Assumptions: single-AZ writer for MVP cost control (accept AZ trade-off for small center); invoices < 2k/month; logs 14–30 day retention.

### Low traffic (closed most hours, ~5 staff users, <50 sales/day)

| Component | Estimate |
|-----------|----------|
| Aurora min 0 ACU (pause nights) + light use | $5–25 |
| Aurora storage + I/O | $5–15 |
| Lambda + API Gateway | $1–5 |
| S3 + CloudFront | $1–5 |
| SES | <$1 |
| Secrets/KMS/SQS/CW | $3–8 |
| VPC endpoints (interface endpoints hourly) | $15–30 |
| **Total AWS** | **~$30–90 / month** |

### Moderate traffic (business hours daily, min ACU 0.5 prod)

| Component | Estimate |
|-----------|----------|
| Aurora 0.5–1 ACU average | $45–90 |
| Storage + I/O | $10–25 |
| Lambda + API GW | $5–15 |
| S3 + CloudFront | $5–15 |
| Other managed | $10–20 |
| VPC endpoints | $15–30 |
| **Total AWS** | **~$90–195 / month** |

### Peak / stress staging week (100 concurrent Locust users)

Short-duration test cost is mostly Aurora scale-up + Lambda concurrency — budget an extra **$20–100** for a dedicated test window. Do not run against prod.

## Trade-offs called out

| Choice | Cost impact |
|--------|-------------|
| Aurora min ACU 0 | Lowest idle cost; ~15s resume penalty |
| Aurora min ACU 0.5 | Predictable UX; ~$40–50/mo floor |
| Add RDS Proxy | Better connection safety; blocks auto-pause; +monthly fee |
| Add NAT Gateway | Easy egress; typically +$32+/mo + data |
| Provisioned concurrency | Lower cold start; usually unjustified for this workload |

## Cloudflare

Not included in AWS totals. Plan depends on OD-13 (Free/Pro/Business). WAF sophistication may require paid plan.

## Optimization checklist

- [x] Serverless compute  
- [x] No EKS/ECS/EC2  
- [x] No NAT in MVP design  
- [x] No Redis/Kafka  
- [x] CloudWatch retention capped  
- [x] No provisioned concurrency MVP  
- [x] Prod min ACU = 0 (OD-14; accept resume delay)  
- [x] Region `ap-southeast-1` (OD-11)  
