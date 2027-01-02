# STS Android Debug APK Release Checklist

## Build
- [x] Android Gradle project exists.
- [x] GitHub Actions configures JDK 17 and Gradle 8.9.
- [x] Workflow builds assembleDebug.
- [x] Workflow verifies non-empty APK output.
- [x] Workflow uploads STS-Android-debug with 14-day retention.
- [ ] Verify newly generated artifact after this branch commit.
- [ ] Install and exercise on a physical Android device (not available to the remote GitHub build runner).

## Product verification boundaries
- App starts the bundled android/app/src/main/assets/index.html via WebView.
- This confirms an offline prototype shell, not API integration or ride dispatch.
- Backend unit tests cover booking persistence, partner pending/approval flow, support creation and service create/list.
- There is no configured production backend endpoint, OTP provider, database, payment account, maps key or signing keystore in this repository.

## Release classification
**Debug / internal test APK only.** Do not use it to accept live bookings, store KYC, process payments or dispatch trips.
