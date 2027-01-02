# Database Schema Design

**Engine:** Aurora PostgreSQL Serverless v2  
**ORM:** SQLAlchemy 2.x  
**Migrations:** Alembic  
**Money type:** `NUMERIC(14, 2)` (adjust scale if OD-01 requires minor units beyond cents)  
**Quantity (unit):** `INTEGER`  
**Quantity (weight grams):** `NUMERIC(12, 3)`  
**IDs:** UUID v7 preferred when available; else UUID v4  

## Entity-relationship overview

```mermaid
erDiagram
  users ||--o{ user_roles : has
  roles ||--o{ user_roles : grants
  roles ||--o{ role_permissions : includes
  permissions ||--o{ role_permissions : granted_by
  users ||--o| customers : "may link"
  customers ||--o{ sales : places
  customers ||--o{ import_job_rows : "matched in"
  categories ||--o{ products : contains
  suppliers ||--o{ products : supplies
  products ||--o{ inventory_movements : moves
  products ||--o{ sale_items : sold_as
  products ||--o{ bracelet_components : used_in
  sales ||--o{ sale_items : contains
  sales ||--o{ payments : paid_by
  sales ||--o{ refunds : refunded_by
  sales ||--o| invoices : billed_as
  sales ||--o{ bracelet_components : "custom build"
  invoices ||--o{ notification_events : notifies
  import_jobs ||--o{ import_job_rows : has
  users ||--o{ audit_logs : performs
  users ||--o{ expenses : records
```

## Tables

### Identity & RBAC

#### `users`
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| cognito_sub | TEXT UNIQUE NOT NULL | Cognito subject |
| email | CITEXT UNIQUE NOT NULL | normalized |
| full_name | TEXT NOT NULL | |
| phone | TEXT NULL | |
| status | TEXT NOT NULL | `ACTIVE`, `DISABLED` |
| is_staff | BOOLEAN NOT NULL DEFAULT false | |
| last_login_at | TIMESTAMPTZ NULL | |
| created_at / updated_at | TIMESTAMPTZ | |

#### `roles`
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| code | TEXT UNIQUE NOT NULL | `SYSTEM_OWNER`, `ADMIN`, `FRONT_DESK`, `ACCOUNTANT`, `CUSTOMER` |
| name | TEXT NOT NULL | |
| description | TEXT | |

#### `permissions`
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| code | TEXT UNIQUE NOT NULL | e.g. `customers:read`, `reports:financial:read` |
| description | TEXT | |

#### `user_roles` / `role_permissions`
Composite unique `(user_id, role_id)` / `(role_id, permission_id)` with FKs.  
No cascade delete from roles that would orphan audit history — restrict deletes.

### Customers

#### `customers`
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | internal |
| customer_number | TEXT UNIQUE NOT NULL | human-facing Customer ID |
| full_name | TEXT NOT NULL | |
| email | CITEXT NULL | normalized; unique when not null |
| phone | TEXT NULL | E.164 preferred |
| address_line1/line2/city/region/postal_code/country | TEXT NULL | |
| status | TEXT NOT NULL | `ACTIVE`, `INACTIVE`, `ARCHIVED` |
| marketing_opt_in | BOOLEAN NOT NULL DEFAULT false | |
| user_id | UUID NULL FK → users | login link; null for walk-ins / imports |
| registered_at | TIMESTAMPTZ NOT NULL | |
| created_at / updated_at | TIMESTAMPTZ | |
| created_by / updated_by | UUID NULL FK → users | |

**Duplicate detection:** configurable; default match on normalized email when present. Never silent overwrite on import.

### Catalog & inventory

#### `categories` / `suppliers`
Standard id, name, status, timestamps.

#### `products`
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| sku | TEXT UNIQUE NOT NULL | |
| name | TEXT NOT NULL | |
| description | TEXT | |
| category_id | UUID FK | |
| supplier_id | UUID NULL FK | |
| unit_type | TEXT NOT NULL | `UNIT_BASED`, `WEIGHT_BASED`, `SERVICE` |
| purchase_cost | NUMERIC(14,2) NOT NULL | restricted read |
| selling_price | NUMERIC(14,2) NULL | unit items and services (fixed LKR) |
| price_per_gram | NUMERIC(14,2) NULL | weight items |
| stock_on_hand_units | INTEGER NULL | unit items |
| stock_on_hand_grams | NUMERIC(12,3) NULL | weight items |
| min_stock_units / min_stock_grams | same types NULL | thresholds |
| duration_minutes | INTEGER NULL | timed services (e.g. 30) |
| status | TEXT NOT NULL | `ACTIVE`, `ARCHIVED` |
| version | INTEGER NOT NULL DEFAULT 1 | optimistic concurrency aid |
| created_at / updated_at | TIMESTAMPTZ | |

**Checks:**  
- `UNIT_BASED` ⇒ unit stock/price columns required; weight + duration null  
- `WEIGHT_BASED` ⇒ gram stock/price_per_gram required; unit + duration null  
- `SERVICE` ⇒ selling_price + duration_minutes required; no inventory columns  
- stock quantities always `>= 0` (**OD-05: never negative; no override**)

#### `inventory_movements` (immutable)
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| product_id | UUID FK | |
| movement_type | TEXT | `RECEIPT`, `SALE`, `ADJUSTMENT`, `REVERSAL` |
| quantity_units / quantity_grams | | signed direction via type or signed qty — pick one convention and stick to it |
| unit_cost_snapshot | NUMERIC(14,2) NULL | |
| reference_type / reference_id | TEXT/UUID | sale, adjustment, etc. |
| reason | TEXT | |
| created_at | TIMESTAMPTZ | |
| created_by | UUID FK | |

No `UPDATE` of quantity after insert. Corrections = new reversal rows.

### Sales, bracelets, payments

#### `sales`
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| sale_number | TEXT UNIQUE | optional human id |
| customer_id | UUID FK | |
| status | TEXT | `DRAFT`, `COMPLETED`, `CANCELLED`, `PENDING_PAYMENT` (if OD-10 allows) |
| sale_type | TEXT | `STANDARD`, `CUSTOM_BRACELET` |
| subtotal / discount_total / tax_total / total | NUMERIC(14,2) | stored snapshots |
| currency_code | CHAR(3) | from OD-01 |
| idempotency_key | TEXT UNIQUE NULL | per actor/scope |
| created_by | UUID FK | |
| completed_at | TIMESTAMPTZ NULL | |
| created_at / updated_at | TIMESTAMPTZ | |

#### `sale_items`
Line snapshots: product_id (nullable if fully denormalized), sku, name, qty, unit_price, line_discount, line_tax, line_total — all NUMERIC where money.

#### `bracelet_components`
Links custom bracelet sale to component products with qty/weight and price snapshots + assembly charge lines.

#### `payments` (immutable)
method: `CASH`, `CARD_TERMINAL`, `BANK_TRANSFER`, `OTHER`  
amount, currency, external_reference, paid_at, reconciliation_status (`UNRECONCILED`, `RECONCILED`, `DISPUTED`), recorded_by.

#### `refunds` (immutable)
sale_id, amount, reason, status, approved_by, created_at. Partial refunds allowed as multiple rows totaling ≤ refundable amount (enforced in service + DB check where practical).

### Invoices & notifications

#### `invoices`
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| invoice_number | TEXT UNIQUE NOT NULL | concurrency-safe sequence |
| sale_id | UUID UNIQUE FK | |
| status | TEXT | `PENDING_GENERATION`, `GENERATED`, `EMAIL_QUEUED`, `EMAIL_SENT`, `EMAIL_FAILED` |
| s3_bucket / s3_key | TEXT NULL | |
| pdf_sha256 | TEXT NULL | |
| issued_at | TIMESTAMPTZ | |
| total_snapshot | NUMERIC(14,2) | |

#### `invoice_number_sequences`
Table or advisory-lock-backed counter for safe concurrent issuance (year-scoped if OD-06 requires).

#### `notification_events`
Unique `(invoice_id, channel, purpose)` where purpose e.g. `INVOICE_DELIVERY` to prevent duplicate emails.

### Accounting & ops

#### `expenses`
amount, category, incurred_on, notes, recorded_by, attachment_s3_key optional.

#### `audit_logs`
actor_user_id, action, entity_type, entity_id, before/after JSONB (redacted), ip, user_agent, request_id, created_at. Append-only.

#### `import_jobs` / `import_job_rows`
CSV import workflow: upload metadata, column mapping JSON, status, preview stats, error reports, row-level decisions (`CREATE`, `SKIP_DUPLICATE`, `ERROR`). Never auto-create Cognito users.

#### `business_settings`
Keyed settings (assembly default SKU, duplicate rules, invoice footer, low-stock email recipients, tax display mode, legal business name/address/registration IDs). Changes audited.

Default seeds:
- `business_legal_name` = `Cerridwen Spiritual Healing Academy`
- `business_address` = `112 Bernard Soysa Mawatha, Colombo 00500`
- `business_phone` = `076 728 0424`
- `business_phone_alt` = `+94 112 368 805`
- `business_email` = `cerridwenhealing@gmail.com`
- `tax_mode` = `INCLUSIVE_NO_BREAKDOWN` (prices already include tax; no % extraction)
- public app/api hosts under `cerridwenhealing.com`

#### `authorization_codes`
Admin-generated single-use codes for discounts/refunds (ADR-013).

| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| code_hash | TEXT NOT NULL | store hash only |
| purpose | TEXT NOT NULL | `DISCOUNT`, `REFUND` |
| max_amount | NUMERIC(14,2) NULL | optional cap in LKR |
| max_percent | NUMERIC(5,2) NULL | optional cap |
| expires_at | TIMESTAMPTZ NOT NULL | |
| created_by | UUID FK → users | ADMIN/SYSTEM_OWNER |
| redeemed_at | TIMESTAMPTZ NULL | |
| redeemed_by | UUID NULL FK → users | |
| redeemed_for_type / redeemed_for_id | TEXT/UUID NULL | sale/refund link |
| created_at | TIMESTAMPTZ | |

#### Invoice content requirements (OD-07)
PDF must show **Cerridwen Spiritual Healing Academy**, **112 Bernard Soysa Mawatha, Colombo 00500**, phones **076 728 0424** / **+94 112 368 805**, email **cerridwenhealing@gmail.com**, optional registration IDs, issue date/time; if customer is registered/linked, also customer name, email, phone. Currency **LKR**. Prices are **tax-inclusive** (stated on invoice); no tax % breakdown in MVP.

## Indexing (initial)

- `customers(email)`, `customers(phone)`, `customers(full_name)` trigram/GIN optional later  
- `products(sku)`, `products(category_id)`, `products(status)`  
- `sales(customer_id, completed_at DESC)`, `sales(idempotency_key)`  
- `payments(paid_at)`, `payments(reconciliation_status)`  
- `inventory_movements(product_id, created_at)`  
- `audit_logs(created_at)`, `audit_logs(entity_type, entity_id)`  
- `invoices(invoice_number)`

## Concurrency & integrity patterns

1. **Stock deduction:** `SELECT … FOR UPDATE` on product row inside transaction; verify qty; insert movement; update stock; commit.  
2. **Sale finalize:** same transaction as stock + sale_items + payments + invoice stub.  
3. **Idempotency:** unique idempotency key before side effects.  
4. **Invoice numbers:** transactional sequence allocation.  
5. **No ON DELETE CASCADE** from financial tables to erase history; use `RESTRICT` / `ON DELETE RESTRICT`.

## Migrations

Alembic migrations live in `backend/alembic/versions/`.  
Phase 2 delivers initial migration matching this schema (adjusted for resolved ODs).
