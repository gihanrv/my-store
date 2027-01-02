# Testing Strategy

## Principles

- Tests before production deploy
- Never fabricate pass/fail results
- Realistic synthetic fixtures in tests; never in production data
- Critical financial & auth modules ≥ 95% coverage; overall backend ≥ 85%
- Coverage ≠ correctness — include negative and boundary cases

## Layers

| Layer | Tools | Scope |
|-------|-------|-------|
| Unit | pytest, pytest-asyncio, httpx (ASGI) | Services, pricing, authz helpers, validators |
| Integration | pytest, Testcontainers (Postgres), Alembic | API+DB transactions, migrations, idempotency |
| Contract/Security | pytest | RBAC matrix, IDOR, token validation |
| E2E | Playwright | 10 business scenarios |
| Performance | Locust | staging only; never prod |
| Static | Ruff, mypy, Bandit, Semgrep, pip-audit, Checkov | PR gates |
| Frontend | Vitest / React Testing Library (Phase 8) | Components & hooks |

## Unit test matrix (minimum)

### Customers
Valid registration; invalid email; duplicate email; updates; unauthorized access.

### Inventory
Create product; price updates; stock add/deduct; insufficient stock; concurrent updates; low-stock detection.

### Bracelets
Multi-component pricing; assembly charges; discounts; insufficient inventory; rollback.

### Sales
Create; payments; duplicate finalize prevention; refunds; partial refunds; invoice numbering.

### Security
Missing/invalid/expired tokens; wrong permissions; cross-customer access; privilege escalation.

### Financial
Daily/weekly/monthly totals; cash/card reconciliation; refund adjustments; Decimal precision.

## Integration focus

- Alembic upgrade/downgrade on Testcontainers Postgres
- Sale finalize atomicity (stock + sale + payment + invoice stub)
- Idempotent finalize replay
- CSV import preview/commit transactional behavior
- Worker retry / DLQ behavior with LocalStack or moto **plus** staging AWS verification

## E2E scenarios (Playwright)

1. Front desk registers customer  
2. Admin creates crystal product  
3. Front desk builds custom bracelet  
4. Customer purchase path (or staff-completed sale for walk-in)  
5. Inventory deducted  
6. Invoice generated  
7. Invoice email queued  
8. Accountant views transaction  
9. Front desk financial reports → **denied**  
10. Customer other-invoice access → **denied**

## Performance (Locust)

Loads: 10 / 50 / 100 concurrent users on **staging**.  
Targets (provisional): read p95 < 500 ms warm; sale finalize p95 < 1 s warm; error rate < 1%.  
Measure cold starts separately. Record Lambda, API GW, Aurora, connection, and cost signals.

## CI gates (PR)

1. Ruff + format check  
2. mypy  
3. Unit + integration + coverage thresholds  
4. Bandit, pip-audit, Semgrep  
5. Terraform fmt/validate + Checkov  
6. Frontend lint/test/build  

## Definition of done per phase

Critical tests for that phase’s modules must pass before advancing.
