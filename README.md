# STS — Satyanaam Transport Service

This repository is the dedicated STS application source. The new customer website and Android application share the same frontend assets and production API contract.

## New STS platform

- Customer website: `web/index.html`
- Owner portal: `web/admin.html`
- Shared design system and API client: `web/assets/`
- Android WebView bundle: `android/app/src/main/assets/`
- Production API: `backend/prod_app.py` (FastAPI + PostgreSQL + Supabase Auth)
- Production migration and operations guide: `backend/migrations/` and `docs/PRODUCTION_BACKEND_RUNBOOK.md`

The new web experience uses the navy / gold / white visual system from the approved screenshots and provides customer booking, OTP login, partner application, support tickets, owner booking review, partner application decisions, fare rules, user listing and audit history.

## Important production limitations

This is source code and a testable build target, not a deployed live transport service. No STS production database, HTTPS API host/domain, SMS provider configuration, Google Routes key or production Owner identity/MFA setup is currently provisioned. The Owner APIs require Supabase MFA AAL2; the UI currently explains that gate and does not bypass it. KYC verification, driver provisioning, GPS/realtime dispatch, payment reconciliation and WhatsApp Business Cloud API setup remain gated by provider and operational setup.

Do not collect real customer information or accept live bookings until the production deployment and all safety/security checks are complete. UPI/QR/bank-transfer collection is intended to be manually reconciled by Owner; no payment gateway is required for the initial operating model.

## Build and validation

- Android debug APK: GitHub Actions workflow `.github/workflows/android-apk.yml`
- Web validation: `.github/workflows/sts-web-validation.yml`
- Backend migration and security tests: existing production backend workflow checks.

The web app can be hosted as static files, with `web/` as the document root. Configure an approved HTTPS API Base URL in the customer login panel. Never put Supabase service-role keys, JWT signing secrets, database credentials or WhatsApp tokens in browser code.

## Repository safety

Changes for the new platform are isolated on `work/sts-full-platform-v1`. The default `main` branch is not modified. No Emergent preview project is used as a dependency.
