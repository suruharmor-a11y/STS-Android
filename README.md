# STS — SatyaNaam Transport Service

This repository contains the initial STS web/API/Android foundation. It is **not a production-ready transport platform** and must not be used with real customer, payment, identity, or KYC data yet.

## Included
- Responsive Hindi-first booking, booking lookup, and partner application interface.
- Android WebView app with the web interface bundled offline.
- FastAPI prototype endpoints for booking and partner applications.
- GitHub Actions workflow to build and publish a debug APK artifact.

## Important limitations
The API currently uses in-memory storage. OTP, secure owner authentication/RBAC, persistent database, KYC document storage, payment gateway, maps/live tracking, dispatch, fare rules, notifications, legal review, privacy policy and production hosting are not yet implemented. Partner applications remain pending until owner approval; the prototype approval endpoint is not production security. Do not enter real personal documents or payment credentials.

## Build APK
Open Actions → Build STS Android APK → Run workflow. Download the APK from the completed run's Artifacts section. This is a debug/test APK, not a Play Store release.

## Run API locally
```bash
cd backend
python -m venv .venv
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000
```
