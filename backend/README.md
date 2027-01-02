# Backend — Reiki / Cerridwen Management API

FastAPI modular monolith (Phase 2: database schema & migrations).

## Requirements

- Python 3.13+
- Docker (for integration tests via Testcontainers)

## Setup

```bash
cd backend
python3.13 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Migrations

```bash
# Apply (requires DATABASE_URL)
export DATABASE_URL=postgresql+psycopg://user:pass@localhost:5432/reiki
alembic upgrade head

# Autogenerate after model changes (review carefully)
alembic revision --autogenerate -m "describe change"
```

## Auth configuration

See `.env.example`.

- Production/staging: `AUTH_MODE=cognito` with Cognito pool/client IDs
- Automated tests: `AUTH_MODE=test` (HS256). Blocked when `ENVIRONMENT` is staging/production
- Staff users must exist in `users` with `cognito_sub` + roles before API access

## Run API locally

```bash
export AUTH_MODE=test ENVIRONMENT=local
export DATABASE_URL=postgresql+psycopg://reiki:reiki@localhost:5432/reiki
uvicorn app.main:app --reload --app-dir .
```

## Tests

```bash
pytest
# Integration tests need Docker:
pytest -m integration
```
