# Phase 2 Summary — Database Schema & Migrations

**Date:** 2027-01-01  
**Status:** Complete (tests passing)

## Implemented

- SQLAlchemy 2.x models for all Phase 1 entities (24 tables)
- Alembic initial migration `4825248fccd9_initial_schema`
- PostgreSQL `citext` extension for case-insensitive emails
- Check constraints: unit/weight product columns, non-negative stock, LKR currency, money ≥ 0
- Seed data: 5 roles, permission catalog, role↔permission map, Cerridwen business settings
- Unit + integration tests (Docker Postgres)

## Design decisions

1. **Signed inventory quantities** — positive inbound, negative outbound; type classifies reason.
2. **UUID v7** when available for time-sortable IDs.
3. **Authorization codes table** created before sales/refunds FKs.
4. **No ON DELETE CASCADE** on financial FKs (`RESTRICT` / `SET NULL` only).
5. **Tax mode seed** `INCLUSIVE_NO_BREAKDOWN`; `tax_total` defaults to 0.00.

## Tests run

```
cd backend && pytest -q
# 8 passed
```

Coverage: migration table set, seeds, negative stock rejection, CITEXT uniqueness, LKR-only sales currency, RBAC seed integrity.

## Files

```
backend/pyproject.toml
backend/app/core/{config,db,enums}.py
backend/app/models/*.py
backend/app/db_seeds.py
backend/alembic.ini
backend/alembic/env.py
backend/alembic/versions/4825248fccd9_initial_schema.py
backend/tests/unit/test_seeds.py
backend/tests/integration/test_migrations.py
```

## Unresolved

- Optional company registration IDs still empty in settings
- Invoice number allocator service deferred to Phase 6
- ORM repositories/services deferred to Phase 3–5
