# STS — SATYANAAM TRANSPORT SERVICE

Premium mobility and logistics platform. This repository currently contains an Android WebView prototype, a FastAPI development API and a responsive web demonstration.

## Repository scope
Only this repository is the source of truth for STS Android prototype work. Development changes are made on `work/enterprise-apk-release`; `main` remains untouched by this workstream.

## Current verified capability
- Android app packages the local web demonstration for offline launch.
- The bundled experience contains Customer, Partner, Staff and Owner demonstration portals.
- FastAPI development API supports booking request creation/look-up, partner applications, Owner decisions, service catalogue and support tickets using SQLite.
- GitHub Actions validates Python syntax/tests and builds an Android debug APK artifact.

## Important: prototype, not production transport operation
The APK is an installable **debug/test prototype**, not a production Uber/Rapido replacement. The bundled UI still relies on local browser storage for some flows and is not fully wired to the API. SQLite and static owner-token checks are development-only. Real customer onboarding, OTP identity, production RBAC, verified KYC, dispatch, fare calculation, GPS, payments, payouts, notifications and production operations are not yet implemented.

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
