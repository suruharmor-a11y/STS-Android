# STS – SATYANAAM TRANSPORT SERVICE
## Full Autonomous Development and Android APK Delivery — Working Status

Updated: 2027-01-02

### Scope and protected boundaries
- Work is limited to repository `suruharmor-a11y/STS-Android`.
- Existing `main` branch has not been changed by this release workstream.
- Changes are isolated on `work/enterprise-apk-release`.
- The user's supplied blue/gold globe-and-truck STS logo is the approved original brand asset. Do not replace it with the crown-and-wings concept logo.
- Visual direction: premium Navy Blue, Metallic Gold and White, with original STS brand identity.

### Audit findings
- Android is a native Activity hosting a bundled HTML file in a WebView.
- Customer, Partner, Staff and Owner sections are currently demo portals.
- WebView actions use localStorage; they do not call the API.
- FastAPI API is development-only, using local SQLite.
- Booking creation/lookup, partner application/pending state, support ticket creation and token-protected Owner service/application endpoints exist as prototype endpoints.
- Owner token is not a full identity/MFA/RBAC solution.
- No configured production API URL, database, OTP provider, maps credential, payment gateway account or release signing keystore was found in the checked files.
- Original logo binary asset is not present in the repository file tree at audit time. Existing wordmark has been preserved rather than substituting a different logo.

### Changes made on this branch
- Added Android debug release checklist.
- Added enterprise product roadmap and explicit production exclusion gates.
- Updated README to accurately classify the current build as a prototype/debug artifact.
- Updated Android native WebView host to harden settings, block non-file navigation in the embedded view, configure branded system bars and release WebView resources on Activity destruction.
- Updated APK CI workflow to run on this work branch and verify APK output, package archive integrity, SHA-256 and Gradle output metadata.
- Polished the bundled responsive marketplace demonstration UI and accessibility focus/reduced-motion styles; demo label explicitly marks its offline status.

### Verification and release status
- Prior branch workflow run #13 completed successfully for the documentation and base CI changes.
- Native WebView hardening and marketplace UI commits are newer than run #13; they require the active workflow run to finish before claiming the latest code built.
- GitHub Actions debug APK artifact is not the same as a signed production release.
- No physical Android device install test was available through the repository runner; installation on a real handset remains unverified.
- The previous debug artifact generated from an earlier commit is not evidence for the newest source.

### Not implemented / pending external services or further engineering
- Production OTP and identity provider.
- Server-enforced customer/partner/staff/owner authentication and RBAC.
- Managed PostgreSQL and production deployment.
- KYC upload, encrypted private document storage and review workflow.
- Fare quote engine, partner dispatch, live GPS and maps routing.
- Payment collection, webhook verification, refunds and settlements.
- Push/SMS/WhatsApp notifications.
- Production logging, monitoring, backups and restore checks.
- Signed release APK and Play Store delivery.
- Real-device QA and operational/regulatory launch reviews.

### Non-negotiable honesty gate
Do not describe the current app as a live Uber/Rapido-equivalent transport network. Do not enable real bookings, collect real KYC/customer data, take payments or display fake GPS/earnings. A capability is complete only after it is backed by the deployed service and tested end to end.
