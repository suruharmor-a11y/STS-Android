# STS Enterprise Product Roadmap

## Product principles
- Premium Navy Blue, Metallic Gold and White; preserve supplied original STS logo unchanged.
- Simple, fast ride-hailing experience, differentiated STS product and original interface.
- Customer, Driver/Partner, Staff and Owner portals share stable API contracts and authorization rules.
- Hiding controls in the UI is not security: enforce all access server-side.
- Never show a real-time state, booking, payment, GPS position or approval that did not come from the backend.

## Current architecture (audited)
- Android: native Activity hosting bundled HTML in a WebView.
- Web: responsive HTML demo.
- API: FastAPI with SQLite development persistence.
- Build: GitHub Actions backend check + Android debug APK.
- No production API/database/identity/provider secrets or original-logo file was found in the repository tree at audit time.

## Target architecture
- Customer Android and iOS apps.
- Driver Android and iOS apps with foreground/background trip location permissions and safety controls.
- Responsive Owner, Staff and Partner web portals.
- Versioned HTTPS API; PostgreSQL managed database; managed object storage for private documents.
- Authentication provider with OTP, short-lived sessions, refresh rotation, MFA for privileged accounts.
- Server-enforced RBAC and record-level authorization.
- Booking state machine and immutable status/audit event history.
- Dispatch service with manual and automatic assignment.
- Fare engine with versioned rate tables, quote expiry and explicit add-on breakdown.
- GPS tracking with consent, accuracy, update interval, retention and access controls.
- Payment provider with signed webhook verification, idempotency, refunds and reconciliation.
- Notification provider abstraction for push, SMS and WhatsApp.
- Observability, alerting, backups and restore drills.

## Delivery phases
1. Prototype hardening and API contracts.
2. Real identity, customer/partner/staff/owner access boundaries.
3. Booking lifecycle, partner approval, staff dispatch and audit.
4. Pricing, payments, invoices, refunds and settlement ledger.
5. GPS, navigation and notifications.
6. iOS, Windows/PWA and web production rollout.
7. Security, privacy, accessibility, load, transport-compliance and operational launch gates.

## Current release exclusion
The current Android debug build is not production-ready. Do not use it to accept live bookings, collect KYC, process payment or dispatch trips.
