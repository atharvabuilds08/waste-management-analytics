# Traceability Matrix

Maps prompt requirements and calculations to their written definitions, implementation modules, and automated tests.

| ID | Requirement / Calculation | Definition / Rule | Code Module | Automated Test |
|---|---|---|---|---|
| REQ-01 | Record model & raw preservation | Keeps original uploaded values alongside normalized `normalized_kg` | `backend/database.py`, `backend/analytics/validation.py` | `tests/test_validation.py::test_preserves_raw_and_normalizes_units` |
| REQ-02 | Unit normalization without silent guessing | Converts `kg`, `g`, `tonne`, `lb`; flags unknown units invalid | `backend/analytics/validation.py` | `tests/test_validation.py::test_unknown_unit_not_converted` |
| REQ-03 | Row-level validation | Checks required fields, dates, non-negative qty, categories, segregation, outliers | `backend/analytics/validation.py` | `tests/test_validation.py::test_flawed_rows_flagged` |
| REQ-04 | Total kg & Avg daily kg | Sum valid `normalized_kg`; divide by distinct valid dates | `backend/analytics/metrics.py` | `tests/test_metrics.py::test_core_kpis_and_avg_daily` |
| REQ-05 | Segregation rate & Dry/Recyclable guard | `Segregated / (Segregated + Not Segregated)`; no double counting when `recyclable_within_dry=True` | `backend/analytics/metrics.py` | `tests/test_metrics.py::test_recyclable_within_dry_no_double_counting` |
| REQ-06 | Data completeness & collected share | Complete valid rows / total rows; collected Yes / known collected rows | `backend/analytics/metrics.py` | `tests/test_metrics.py::test_completeness_and_collection_rate` |
| REQ-07 | Compare & period-over-period delta | Triangle direction = change; color = favorability (rising waste = orange, rising segregation = lime) | `backend/analytics/metrics.py` | `tests/test_metrics.py::test_delta_favorability_semantics` |
| REQ-08 | Experimental forecast gating | Requires ≥ `forecast_min_days` (28); compares against 7-day naive baseline on chronological holdout | `backend/analytics/forecasting.py` | `tests/test_forecasting.py::test_forecast_gating_and_holdout` |
| REQ-09 | Transparent recommendations | Rule-based cards with evidence, threshold, caveat, deep-link | `backend/analytics/recommendations.py` | `tests/test_metrics.py::test_recommendations_include_evidence` |
| REQ-10 | Salted password auth & throttling | PBKDF2-SHA256; generic errors; 429 throttle after max attempts | `backend/security.py`, `backend/main.py` | `tests/test_auth_and_ownership.py::test_login_throttling_and_generic_errors` |
| REQ-11 | Strict ownership isolation | Account A cannot read, edit, delete, or chat-query Account B's workspace | `backend/database.py`, `backend/main.py` | `tests/test_auth_and_ownership.py::test_cross_account_isolation` |
| REQ-12 | Account recovery (no enumeration) | Identical response whether email exists; local console link | `backend/main.py`, `backend/security.py` | `tests/test_auth_and_ownership.py::test_password_reset_flow` |
| REQ-13 | Export, import audit & deletion | Append/replace audit log; JSON account export incl. chat; cascading deletion | `backend/database.py`, `backend/main.py` | `tests/test_auth_and_ownership.py::test_export_and_account_deletion` |
| REQ-14 | CSV/XLSX templates & upload preview | Blank/clean/issue samples; column auto-mapping; pre-save validation | `backend/analytics/io_utils.py`, `backend/main.py` | `tests/test_validation.py::test_xlsx_and_csv_roundtrip` |
| REQ-15 | Chatbot numeric parity & scope | Matches dashboard KPIs exactly; labels demo vs workspace; no silent mutation | `backend/analytics/chatbot.py` | `tests/test_chatbot.py::test_chatbot_parity_with_dashboard` |
| REQ-16 | Legacy SQLite migration | Dry-run & append migration with pre-migration backup | `scripts/migrate_legacy_sqlite.py` | `tests/test_auth_and_ownership.py::test_legacy_sqlite_migration` |
