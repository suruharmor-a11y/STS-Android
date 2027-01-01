# STS — SATYANAAM TRANSPORT SERVICE

This repository is an **early prototype**, not the complete production STS platform. The bundled Android app currently displays a local HTML demonstration. It is not yet connected to the FastAPI backend or the original Emergent website.

## What is currently present
- Hindi-first responsive demonstration UI with Customer, Partner, Staff and Owner sections.
- Android WebView shell bundling the demonstration UI for offline display.
- FastAPI development API with SQLite persistence for booking requests, partner applications and support tickets.
- Owner-token-protected prototype endpoints for partner decisions and service listing/creation.
- GitHub Actions checks for backend tests and Android debug APK build.

## Critical limitations — not ready for real customers
- Android UI actions currently use device-local browser storage. They do not call the backend API.
- No production deployment, managed database, account login, OTP, complete server-side RBAC, KYC upload/storage, payment gateway, live GPS/maps, driver dispatch, fare engine or push/SMS/WhatsApp notifications.
- Owner-token API protection is only a development foundation. It is not a complete secure Owner login system.
- The actual Emergent project source, original logo assets and production backend have not been imported into this repository. Therefore visual parity with the Emergent site is not verified.
- Legal, privacy, transport licensing, security and operational reviews are outstanding.

**Do not use this build to accept real bookings, collect real customer information, KYC documents, or payments.** No production readiness or regulatory compliance is claimed.

## Backend development checks
From the repository root:
```bash
pip install -r backend/requirements.txt
python -m unittest discover -s backend -p 'test_*.py' -v
```

## Build Android debug APK
GitHub Actions runs backend checks and an Android debug build on pushes affecting `android/**`, `backend/**`, or the workflow. The APK is published as a short-lived Actions artifact. It is a debug/test build, not a Play Store release.
