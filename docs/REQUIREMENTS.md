# Phase 1 — Requirements Document

**Project:** Waste Management Analytics  
**Status:** Baseline implemented with placeholder defaults (see *Inputs still needed* in `README.md`)  
**Decision-support notice:** Local service standards and human review remain necessary.

---

## 1. Objectives
1. Organize waste records by date, location, waste category, amount, unit, segregation status, and collection details.
2. Validate data definitions and units; surface missing fields, unparseable dates, negative quantities, and unknown units/categories before analysis.
3. Calculate totals, averages, trends, data completeness, segregation rates, and pickup completion server-side with visible scope and definitions.
4. Compare location types (`Residential`, `Market`, `Campus`, `Park`) and time periods with filter-aware visuals and summary tables.
5. Present transparent rule-based recommendations displaying evidence, thresholds, and caveats.
6. Gate experimental forecasting on minimum history and compare against a simple baseline using a chronological holdout.
7. Provide secure user accounts, owner-scoped workspaces, and a guided data-grounded chatbot assistant.

## 2. Out of Scope (Initial Release)
- Automated route optimization
- Live IoT / sensor ingestion
- Verified regulatory compliance reporting
- Production-grade AI forecasting

## 3. Record Data Fields

| Field | Required | Format / Allowed | Raw Preserved | Validation Rule |
|---|---|---|---|---|
| `record_date` | Yes | `YYYY-MM-DD` (ISO date) | Yes (`raw_row_json`) | Must parse cleanly; unparseable dates flagged |
| `location_type` | Yes | Configured list (`Residential`, `Market`, `Campus`, `Park`) | Yes | Must match configured workspace list |
| `location_name` | No (warning) | Text | Yes | Defaults to `location_type` if blank |
| `category` | Yes | Configured list (`Dry`, `Recyclable`, `Wet`) | Yes | Must match configured workspace list |
| `quantity` | Yes | Numeric ≥ 0 | Yes (`quantity_raw`) | Negative or non-numeric values flagged invalid |
| `unit` | Yes | Configured `unit_factors` (`kg`, `g`, `tonne`, `lb`) | Yes (`unit_raw`) | Unknown units never silently converted |
| `normalized_kg` | Computed | Float ≥ 0 | N/A | `quantity × factor` when unit is known |
| `segregation_status` | No (warning) | `Segregated` \| `Not Segregated` | Yes (`segregation_status_raw`) | Missing rows excluded from segregation denominator |
| `collected` | No (warning) | `Yes` \| `No` (stored as 1/0) | Yes (`collected_raw`) | Invalid tokens flagged |
| `collection_time` | No | `HH:MM` (24-hour local) | Yes | Invalid formats raise warning |
| `notes` | No | Free text | Yes | Stored verbatim |

## 4. User Account & Access Rules

| Rule | Implementation |
|---|---|
| Account model | Personal account with its own primary workspace (placeholder default; configurable policy in Settings) |
| Sign-up | Open sign-up enabled in local mode (`ALLOW_OPEN_SIGNUP=true`) |
| Password storage | Salted PBKDF2-SHA256 (`260,000` iterations, 16-byte random salt); constant-time verification |
| Session security | Random URL-safe token stored only as SHA-256 hash; HttpOnly cookie; configurable expiry (`SESSION_TTL_HOURS`) |
| Ownership enforcement | Every query against `waste_records`, `workspaces`, `import_logs`, `audit_events`, and `chat_messages` filters on BOTH `workspace_id` AND `owner_id` |
| Login throttling | Tracks failed attempts by email & IP within `LOGIN_WINDOW_MINUTES`; returns HTTP 429 above `MAX_LOGIN_ATTEMPTS` |
| Account recovery | Non-enumerating forgot-password endpoint; prints reset link to server console in local mode when SMTP is absent |
| Demo isolation | Demo mode (`X-Demo-Mode: true` or `?demo=true`) reads exclusively from cached synthetic records and never accesses user tables |
| Export & deletion | Owners can export their full JSON bundle (including chat history) and CSV/XLSX records, and permanently delete their account and all dependent rows |
| Retention policy | Kept until deleted by the workspace owner (placeholder default) |

## 5. Recorded Assumptions
- Default categories (`Dry`, `Recyclable`, `Wet`), unit factors (`kg`, `g`, `tonne`, `lb`), and thresholds are editable placeholders awaiting confirmation with the real data owner.
- `recyclable_within_dry` defaults to `true` so Recyclable is rolled up under Dry in comparable Dry-vs-Wet views without double counting.
- External AI/LLM provider integration is switched **OFF** by default; all numeric answers come exclusively from deterministic server-side Python functions.
