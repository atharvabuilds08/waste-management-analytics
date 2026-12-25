# Waste Management Analytics

A full-stack, decision-support web application for organizing waste records, validating units and definitions, comparing locations and time periods, inspecting segregation and collection patterns, evaluating gated experimental forecasts, and querying a data-grounded assistant — all inside owner-scoped workspaces with an isolated synthetic demo sandbox.

> **Decision-support notice:** Local service standards and human review remain necessary. This release does not include automated route optimization, live sensor/IoT ingestion, verified regulatory reporting, or production-grade AI forecasting.

---

## Active Deployment Mode

- **Default (`APP_MODE=local`):** Local prototype mode using SQLite (`data/waste_analytics.db`), salted PBKDF2-SHA256 user accounts, HttpOnly session cookies, and console-printed password-reset links.
- **Hosted (`APP_MODE=hosted`):** Environment-switched configuration expecting durable PostgreSQL (`DATABASE_URL`), HTTPS cookies (`COOKIE_SECURE=true`), `SECRET_KEY` in deployment secrets, SMTP email delivery, and automated backups.

See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for full hosted setup, secrets, backups, and migration details.

### Google Sign-In

Google sign-in is available when `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` are set. Create a Web OAuth client in Google Cloud Console, add `${APP_BASE_URL}/api/auth/google/callback` as an authorized redirect URI, and set both values in the server environment. New Google accounts create a private workspace; an existing account with the same verified Google email signs into its existing workspace.

## One-Command Startup

```bash
python start.py
```

On first run this initializes schema migrations, generates CSV & XLSX samples under `sample_data/`, and serves both the FastAPI backend and the built React frontend at **http://127.0.0.1:8000**.

### Development Mode (Frontend + Backend)
```bash
# Terminal 1: backend
python start.py

# Terminal 2: frontend dev server
cd frontend
npm run dev
```

## Features Included
- **First-page Sign In / Create Account / Password Recovery / Demo Sandbox** (never mixes synthetic demo data into user accounts)
- **Post-signup Workspace Setup** confirming organization name, location types, categories, units, and Dry/Recyclable definition
- **12 Views + Docked Assistant:**
  - `Overview`, `Compare`, `Data Hub`, `Data Quality`, `Segregation`, `Collection Planning`, `Forecast` (experimental + baseline holdout), `Recommendations` (evidence + thresholds + caveats), `Methodology`, `About`, `Settings`, and the docked `Assistant` panel
- **Custom Dark Analytics Design System** (`#050505` canvas, `#1D1D1D` flat cards, `#B9F54F` lime, `#FF9B2F` orange, condensed Oswald KPIs, Inter body, hand-built animated SVG charts: KPI dual-line, Line, Dot-matrix, Capsule range, Capsule timeline)
- **Deterministic Grounded Chatbot** with 6 quick-start chips, scope line under every numeric answer, navigation action buttons, clear-history, and zero silent data mutation (optional server-side LLM hook OFF by default)
- **Full Auditability & Portability:** CSV/XLSX import with column-mapping preview & pre-save validation, append/replace import audit log, CSV/XLSX template & sample downloads, single-record entry/correction, full JSON account export (including chat history), and cascading account deletion

## Tests
```bash
pytest -v
```
Covers validation, unit normalization, Dry/Recyclable anti-double-counting, core KPIs, forecast gating & holdout baseline, ownership enforcement, login throttling, password reset, account export/deletion, legacy SQLite migration, and chatbot numeric parity with dashboard metrics.

## Documentation
- [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md) — Phase 1 data fields, access rules, assumptions
- [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) — Dual-mode config, secrets, storage, backups, migration plan
- [docs/TRACEABILITY.md](docs/TRACEABILITY.md) — Requirement → calculation → code → test matrix
- [docs/EVALUATION_CHECKLIST.md](docs/EVALUATION_CHECKLIST.md) — Phase 5 pilot review checklist

## Local Prototype Password Reset Note
When `SMTP_HOST` / `SMTP_FROM` are not configured in local mode, requesting **Forgot password** prints the reset URL directly to the server console (without revealing in the UI whether an email address exists). Hosted mode must configure verified SMTP delivery.

## Sample Files
Generated automatically in `sample_data/` (also downloadable inside **Data Hub**):
- `blank_template.csv` / `.xlsx`
- `clean_sample_synthetic.csv` / `.xlsx`
- `issues_sample_synthetic.csv` / `.xlsx` (contains deliberate unknown unit, missing segregation, negative quantity, unparseable date, missing category, and outlier rows)

## Inputs Still Needed (Placeholders to Confirm)
1. **Real operational dataset** with confirmed source, collection period, named locations, category definitions, units, and data owner *(default: 180-day synthetic demo data)*.
2. **Confirmed data dictionary** defining segregation status, collection timestamps, and whether Recyclable is counted inside Dry *(default: editable placeholder marked "confirm with data owner")*.
3. **Representative real CSV/XLSX samples** including edge cases from actual field logs *(default: synthetic clean & issue samples in `sample_data/`)*.
4. **User/account retention policy** (personal vs org-wide accounts, sign-up restrictions, retention duration) *(default: personal accounts, open local sign-up, kept until owner deletes)*.
5. **Production hosting decision** (target cloud, managed PostgreSQL, backup retention, SMTP/OIDC provider) *(default: dual-mode config ready; local SQLite active)*.
6. **Chatbot content & AI provider decision** (approved FAQ wording, optional external AI vendor review & privacy notice) *(default: editable `backend/data/faq.json`, deterministic queries only, external AI OFF)*.

## Recorded Assumptions
- Python 3.11+ with FastAPI, Pandas, NumPy, and `openpyxl` serves both REST endpoints and the compiled React SPA so the app runs with one command.
- PBKDF2-SHA256 (`260,000` iterations) from Python's stdlib `hashlib` is used for salted password hashing with zero native C-compiler dependencies on Windows.
- `recyclable_within_dry` defaults to `true` and can be toggled in Workspace Setup or Settings, triggering immediate server-side recalculation.
