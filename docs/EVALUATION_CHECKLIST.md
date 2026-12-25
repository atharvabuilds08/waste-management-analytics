# Phase 5 — Evaluation Checklist

Use this checklist before promoting a pilot release to real operational data.

## 1. Usability
- [ ] First-page sign-in clearly presents Sign In, Create Account, Forgot Password, and Demo Access.
- [ ] Post-signup Workspace Setup confirms workspace name, location types, categories, units, and Dry/Recyclable definition before data entry.
- [ ] Users can complete the 6-step journey (Sign in → Workspace setup → Add records → Review analysis → Ask assistant → Save & export) without external instructions.
- [ ] Every chart provides a three-dot menu (Expand, View Data Table, Export CSV, "How is this calculated?").
- [ ] Loading, empty, and error states appear clearly across all 12 views.

## 2. Answer Quality (Chatbot & Metrics)
- [ ] Numeric answers from the assistant match the active dashboard KPIs exactly (`pytest tests/test_chatbot.py`).
- [ ] Every numeric assistant reply includes the scope line (location, date range, record count, units, real vs demo data).
- [ ] Unsupported requests (route optimization, silent record edits, compliance certification) are politely declined with safe alternatives.
- [ ] Demo data is visibly labeled in the header badge, exports, and chatbot replies.
- [ ] Forecasts are visibly labeled **Experimental** and explain minimum-history gating when unavailable.

## 3. Privacy & Security
- [ ] No plaintext passwords stored anywhere; hashes use salted PBKDF2-SHA256.
- [ ] Cross-account ownership checks verified (Account A cannot read or modify Account B's records, settings, imports, or chat history).
- [ ] Login throttling blocks brute-force bursts with generic error messages.
- [ ] Password-reset endpoint does not reveal whether an email exists.
- [ ] No secrets or AI provider keys appear in browser bundles, logs, or exported JSON/CSV/XLSX files.
- [ ] Account export includes chat history, and account deletion removes all user-owned records and chat messages.

## 4. Costs & Deployment Readiness
- [ ] External AI/LLM provider defaults to OFF (`AI_PROVIDER_API_KEY` unset) so baseline operating cost is zero.
- [ ] Rate limit (`AI_RATE_LIMIT_PER_HOUR`) configured before enabling any optional LLM provider.
- [ ] `APP_MODE=hosted` configured with durable PostgreSQL, HTTPS cookies, SMTP email delivery, and automated daily backups before storing sensitive real records.

## 5. Accessibility
- [ ] Text on lime (`#B9F54F`), orange (`#FF9B2F`), and white (`#FFFFFF`) fills uses near-black ink (`#050505`).
- [ ] Color is never the sole indicator: capsules print values, legends carry text labels, triangles include screen-reader direction text.
- [ ] Keyboard focus rings (`2px` lime outline, `2px` offset) work across icon rail, filter pills, modals, and forms.
- [ ] Charts respect `prefers-reduced-motion`.
- [ ] Mobile layout moves the left rail to a bottom bar and keeps touch targets ≥ 44px.

## 6. Failure Cases
- [ ] Uploading malformed CSV/XLSX files returns a clear inline error without crashing.
- [ ] Unknown units, negative weights, missing categories, and unparseable dates are logged in Data Quality without corrupting totals.
- [ ] Narrowing filters below 28 unique days cleanly disables Forecast with an exact explanation.
- [ ] Empty workspace displays actionable onboarding cards linking directly to Data Hub.
