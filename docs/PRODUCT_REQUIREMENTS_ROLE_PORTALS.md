# STS Product Requirements — Role Portals, Staff and Partner Operations

Status: required product scope; implementation and security verification are pending. This document is not a claim that these features are already implemented.

## 1. Separate role portals
The web app and Android app must use the same backend, identity service, database and authorization rules. Provide clearly separated entry points:
- Customer: sign up/sign in, profile, request quotes/bookings, fare estimate, booking history/status, trip details, support, invoices/receipts and account/data deletion.
- Partner: apply/register, sign in to an application account, view application status, respond to document re-upload requests, and—only after Owner approval and activation—manage permitted vehicles/availability, receive/accept/decline assigned trips, navigate and view earnings/statements.
- Staff/Employee: sign in using an account created by the Owner or an authorized delegated admin; see only assigned work and permitted modules; update task/work status; submit notes/proofs where needed.
- Owner/Admin: secure owner sign-in, dashboard, partner application decisions, staff account and role management, task assignment, customer/booking/vehicle/fare operations, payment reconciliation, reports, audit log and configuration.

## 2. Partner onboarding and activation
1. Applicant chooses driver, vehicle owner or fleet owner.
2. Applicant verifies mobile by OTP and submits only the role-appropriate legally required information/documents.
3. Application receives a tracking ID and remains Pending.
4. Owner reviews each application and may approve, reject with reason, or request re-upload.
5. No partner ID, booking/dispatch access, or payout activation before an explicit Owner approval action.
6. Enforce this on the server/API and database, not only by hiding buttons in the UI.
7. Record reviewer, decision, timestamp, reason and changes in an immutable audit trail. Owner can suspend/deactivate/reactivate with reason and audit history.

## 3. Owner-managed staff accounts
- Owner can create employee/staff accounts with unique staff ID, name, verified contact, role, branch/region and employment status.
- Owner sets an initial one-time password or sends a secure invitation/reset link. Never display or store plaintext passwords; force password change on first sign-in.
- Owner can assign granular permissions and a role template (e.g. customer support, booking operator, dispatcher, accounts, fleet manager, regional manager). Apply least privilege and deny by default.
- Owner assigns tasks/work orders with title, description, priority, due date, branch/region, linked booking/partner/vehicle if applicable, attachments, and assigned employee(s).
- Staff can accept/acknowledge, update status (open/in progress/blocked/completed), add timestamped notes/evidence, and request reassignment. Owner/supervisor can review, comment, reassign, close or reopen.
- Owner can edit staff profile/role/permissions, reset access, deactivate/reactivate, revoke sessions and see last login/activity. Deactivation must immediately block API access and revoke active sessions/tokens.
- Prevent staff from creating or promoting Owner accounts, changing their own permissions, approving partners unless explicitly granted by Owner (default: no), or viewing data outside their assigned scope.
- Maintain staff activity/task history and auditable records for account creation, permission changes, task assignment, status changes and administrative actions.

## 4. Authorization matrix (minimum)
- Customer: own profile and own bookings only.
- Partner applicant: own application/status only.
- Active partner: own profile, approved vehicles, assigned/eligible trips, own earnings only.
- Staff: only modules and records explicitly granted/assigned.
- Owner: all tenant/company operations, approval decisions and staff/role management.
- No user may grant themselves privileges. Owner-only actions require server-side authorization and strong authentication.

## 5. Security and operations
- Use a proven identity/authentication service, secure password hashing (Argon2id or bcrypt with suitable parameters), short-lived access tokens, rotating/revocable refresh tokens, OTP rate limits, lockout/risk controls and MFA for Owner/admin.
- Store secrets in a managed secret store; never commit secrets or embed privileged credentials in Android/web clients.
- Enforce authorization on every API request and object-level access (IDOR protection); validate inputs; rate-limit sensitive endpoints; use HTTPS only.
- Encrypt sensitive documents at rest and in transit, use private object storage and expiring authorized access URLs, log access, minimize retention, and collect only necessary documents.
- Separate development, staging and production; backups and restore tests; monitoring/alerts; audit log tamper resistance.
- Provide privacy notice, consent, retention/deletion workflow, grievance/support contact and applicable regulatory review before launch.

## 6. UX and brand quality
- Enterprise-grade, responsive, accessible and consistent web/mobile experience; polished loading, empty, validation, offline, error and success states.
- Navy Blue + Metallic Gold brand system. Use the approved original STS logo asset exactly as supplied—never redraw, recolor, crop, or recreate it. Until the original file is provided, use a clearly marked temporary text wordmark rather than inventing a logo.
- Hindi-first with a path to English and other locales; consistent navigation, typography, spacing, icons and role-specific dashboards.
- Do not show controls or data the current role cannot access.

## 7. Release acceptance criteria
- End-to-end tests prove customer, partner, staff and Owner login isolation.
- A partner remains inactive until an Owner approval event is recorded; non-Owner approval attempts return 403.
- Staff cannot access unassigned records, elevate permissions, approve partners by default, or use sessions after deactivation.
- Owner can create staff, force first-login password change, assign/reassign tasks, and inspect audit history.
- Test account recovery, OTP abuse limits, MFA, API authorization, IDOR, session revocation, backup/restore and mobile/web parity.
- Production launch is blocked until persistent production database, secure auth, KYC storage, monitoring, legal/privacy review and release signing are complete.

## 8. Current implementation note
The repository currently contains an early prototype. This specification describes required future work; it does not mean the role portals, secure authentication, staff management, task workflow, KYC, payments, tracking or production controls are already implemented.
