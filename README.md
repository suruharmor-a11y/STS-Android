# STS — SATYANAAM TRANSPORT SERVICE

Premium mobility and logistics platform. This repository currently contains an Android WebView prototype, a FastAPI development API and a responsive web demonstration.

## Repository scope
Only this repository is the source of truth for STS Android prototype work. Development changes are made on `work/enterprise-apk-release`; `main` remains untouched by this workstream.

## Current verified capability
- Android app packages the local web demonstration for offline launch.
- The bundled experience contains Customer, Partner, Staff and Owner demonstration portals.
- FastAPI development API remains SQLite-only; production API is a separate PostgreSQL/Supabase-authenticated entrypoint under `backend/prod_app.py`.
- GitHub Actions validates Python syntax/tests and builds an Android debug APK artifact.

## Production API work in progress

A separate production-oriented API entrypoint now exists at `backend/prod_app.py` with SQLAlchemy/PostgreSQL models, an Alembic schema migration, Supabase Auth OTP proxy/JWKS verification, Owner AAL2 enforcement, server-side fare quotes, idempotent booking creation, partner application review, driver dispatch endpoints, support tickets and audit events. The Dockerfile and deployment runbook are in `backend/` and `docs/PRODUCTION_BACKEND_RUNBOOK.md`.

This is deployable source code, **not a deployed service**. There is no STS production database, configured SMS provider, Maps API key, hosting project/domain or live HTTPS API URL yet. The production readiness endpoint reports degraded until the required integrations are configured. No live booking should be accepted.

## Important: prototype, not production transport operation
The APK is an installable **debug/test prototype**, not a production transport marketplace. Customer/partner/support flows now call the production API contract after an HTTPS URL and OTP session are configured, but no live API has been deployed. Staff/Owner demonstration surfaces remain incomplete. SQLite and static owner-token checks are development-only. Verified KYC, driver provisioning, GPS, payment, payout, realtime updates and production operations remain gated.

Do not collect real customer data, KYC documents or payments using this build; do not accept real transport bookings based on this prototype.

## Local backend checks
```bash
pip install -r backend/requirements.txt
python -m py_compile backend/main.py backend/test_main.py
python -m unittest discover -s backend -p 'test_*.py' -v
```

## Android debug APK
GitHub Actions workflow: [Build STS Android APK](.github/workflows/android-apk.yml)

On a successful run, download the `STS-Android-debug` artifact from the workflow run's Artifacts section. This is an unsigned Android debug APK intended for testing and direct installation where Android permits it; it is not a Play Store-signed production release.

## Delivery gates
1. Audit and preserve existing code/assets.
2. Establish design tokens and separate role-based experiences.
3. Replace local-only demo actions with authenticated API contracts.
4. Add proper managed identity, server-side authorization and persistent managed database.
5. Add dispatch, fare, GPS, payments and notifications using approved providers.
6. Complete security, privacy, accessibility, device and operational testing before real-world launch.
