# Deployment & Architecture Guide

## Dual-Mode Configuration

Waste Management Analytics supports two deployment modes controlled by `APP_MODE`:

### 1. Local Prototype Mode (`APP_MODE=local` — default)
- **Database:** Local SQLite file (`./data/waste_analytics.db`) with WAL mode and foreign keys enabled.
- **Auth:** Salted PBKDF2-SHA256 user records + HttpOnly session cookies (`COOKIE_SECURE=false` for local HTTP).
- **Password Reset:** No email service configured; reset links print directly to the server console.
- **Backups:** Manual/scripted online SQLite backups stored in `./data/backups/` (also triggerable from Settings).
- **Durability warning:** Account sign-in alone does **not** make local file storage durable on ephemeral cloud hosts. Use local mode for development, evaluation, or classroom demonstrations only.

### 2. Hosted Mode (`APP_MODE=hosted`)
- **Database:** Managed PostgreSQL via `DATABASE_URL` (e.g., Neon, RDS, Supabase Postgres, Cloud SQL).
- **Auth:** HTTPS enforced (`COOKIE_SECURE=true`), strong `SECRET_KEY` required via deployment secrets, optional managed identity provider hooks (`OIDC_ISSUER`, `OIDC_CLIENT_ID`).
- **Password Reset:** Configure `SMTP_HOST`, `SMTP_PORT`, and `SMTP_FROM` to send verified reset emails.
- **Secrets:** Never commit `.env` files or expose `SECRET_KEY` / `AI_PROVIDER_API_KEY` to browser code or exports.
- **Backups:** Enable automated daily PostgreSQL snapshots and point-in-time recovery (PITR); test restore quarterly.

> **Implementation note:** The repository includes the SQLite repository, schema migrations (`backend/migrations/versions.py`), and `APP_MODE=hosted` guardrails. Before connecting a live PostgreSQL instance in production, wire a `psycopg` connection pool inside `Database.connect()` matching the SQL tables in `versions.py` and verify parameterized `%s` placeholders.

## Required Environment Variables

| Variable | Local Default | Hosted Requirement | Purpose |
|---|---|---|---|
| `APP_MODE` | `local` | `hosted` | Switches active persistence/security label |
| `SECRET_KEY` | Auto-generated in `data/.local_secret_key` | **Required** | Server secret signing key |
| `DATABASE_URL` | `sqlite:///./data/waste_analytics.db` | **Required** (Postgres URI) | Durable database target |
| `COOKIE_SECURE` | `false` | `true` | Restrict session cookies to HTTPS |
| `ALLOWED_ORIGINS` | localhost origins | Exact HTTPS domain | CORS policy |
| `SMTP_HOST` / `SMTP_FROM` | Unset (console log) | **Required** | Verified password-reset email delivery |
| `AI_PROVIDER` / `AI_PROVIDER_API_KEY` | Unset (OFF) | Optional | Enables optional server-side LLM layer |
| `AI_RATE_LIMIT_PER_HOUR` | `30` | Recommended | Cost/rate guardrail for optional LLM |

## Running Locally (One Command)
```bash
python start.py
```
This runs schema migrations, seeds `sample_data/` CSV & XLSX files if missing, and serves both `/api/*` and the built React frontend at `http://127.0.0.1:8000`.

## Migrating Existing App-Local SQLite Data
1. Inspect without modifying:
   ```bash
   python scripts/migrate_legacy_sqlite.py --source path/to/legacy.db --email owner@example.com --dry-run
   ```
2. Run migration (automatically takes a pre-migration backup):
   ```bash
   python scripts/migrate_legacy_sqlite.py --source path/to/legacy.db --email owner@example.com --workspace "City Ops"
   ```

## Schema Migrations & Backup Plan
- Migrations live in `backend/migrations/versions.py` and execute idempotently at startup via `schema_migrations`.
- Local backup trigger: **Settings → Create Local Backup** or `db.create_backup()` (SQLite online backup API).
- Hosted backup plan: Automated daily Postgres dumps + WAL archiving retained 30 days, encrypted at rest, with documented restore rehearsal before onboarding real users.
