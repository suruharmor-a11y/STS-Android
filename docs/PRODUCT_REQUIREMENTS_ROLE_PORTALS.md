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


## 9. Owner control centre — full business/app administration
The Owner portal must include a dedicated **App & Business Control Centre**. The Owner is the highest-privilege business administrator and must be able to manage the app's operational configuration from the dashboard without needing a developer for routine changes.

### 9.1 Service catalogue management
- Create, edit, duplicate, publish, unpublish, pause, archive and restore services.
- Configure service name, Hindi/English descriptions, icon/image, category, vehicle type, passenger/load capacity, service areas, operating hours, availability, eligibility rules, required partner type/documents, add-ons and display order.
- Enable/disable a service globally or by city/branch/area, date range, customer segment or partner eligibility.
- Configure service-specific fare rules, minimum fare, base fare, per-km/per-hour rates, waiting, night/holiday/extra-stop/toll/parking charges, taxes and cancellation rules, with preview and effective dates.
- A paused/unpublished service must disappear from new customer booking options while preserving historical bookings and invoices.

### 9.2 App content, navigation and layout configuration
- Manage home-screen sections, service tiles, banners, announcements, FAQs, help/contact details, policies, onboarding text, labels and supported languages.
- Add/remove/reorder menu items, dashboard cards, shortcuts and service categories; control visibility separately for customer, partner and staff roles.
- Upload/replace permitted content images and icons; manage content drafts, preview changes, publish and schedule publication.
- Support safe configuration of theme tokens (brand colours, typography scale and component style) while preserving the approved original STS logo asset exactly.

### 9.3 Accounts, access and organisation control
- Search and view all customer, partner-applicant, active partner, staff and delegated-admin accounts with filters and status history.
- Suspend, reactivate, lock, unlock, revoke sessions, force password reset, require re-verification, or close an account according to policy and applicable law.
- Change staff role/permissions and branch/region scope; create and deactivate staff; manage role templates and permission sets.
- Owner can approve/reject partner applications, activate/deactivate partners, and manage partner/vehicle/fleet status. Every partner activation requires an explicit Owner approval record.
- Protect the primary Owner account: no staff or delegated admin can disable, demote, or delete the last active Owner. High-impact changes require re-authentication and confirmation.

### 9.4 Operations and platform settings
- Configure serviceable cities/regions, branches, dispatch rules, booking limits, operating hours, support escalation, notification templates/channels, payment provider settings, tax/business details, and maintenance/announcement mode.
- Configure feature flags and staged rollout (test group, percentage, region or role), with immediate rollback to the last known good configuration.
- View system health, API/integration status, queue/booking/payment exceptions, activity metrics, audit events and exportable operational reports.
- Configure integrations only through server-side secret references; never reveal or store gateway/API secrets in browser or Android app settings.

### 9.5 Safe change management and audit
- All configuration changes must be versioned with before/after values, actor, timestamp, reason, scope and effective time.
- Provide draft → preview → publish workflow, change history, rollback and an audit log that ordinary staff cannot alter.
- Destructive actions (delete/archive, disable account/service, change fare or payment configuration, enable maintenance mode) require explicit confirmation; critical actions require recent re-authentication and, where configured, a second Owner approval.
- Prefer archive/soft-delete for business records. Never cascade-delete historic bookings, payments, invoices, audit events or legally required records when a service/account is removed.
- Provide a global emergency pause for new bookings or a selected service, without destroying data or blocking Owner access to recovery controls.

### 9.6 Boundary: configurable control versus software redevelopment
The Owner should be able to change business services, screens/sections, content, ordering, visibility, pricing, operating rules, accounts, permissions and supported feature flags through the control centre. This is not an unsafe in-app source-code editor: new code-level features, database migrations, security architecture changes and major app releases still require tested developer releases. Owner configuration must never bypass server-side security, payment compliance, audit safeguards or platform rules.

### 9.7 Acceptance tests for Owner control
- Owner can add a new service, configure it, preview/publish it, reorder it, pause it and restore it; customer booking options reflect the change without an app rebuild where supported by remote configuration.
- Owner can change role-specific navigation/content and see the effective configuration on web and Android.
- Owner can suspend an account and its active sessions immediately; the affected user cannot continue API operations.
- Non-Owner attempts to call Owner control APIs are denied server-side.
- Rollback restores a previous configuration version; historical bookings/payments remain intact.
- Audit records exist for every high-impact action and cannot be edited by staff.


## 10. Premium customer experience and product design vision
The product direction is **Uber-grade user experience + Rapido-like booking simplicity + a distinct STS identity**. This is a quality and usability benchmark, not a request to copy another company's protected branding or interface assets.

### 10.1 Brand and design system
- Use the approved original STS logo exactly as supplied; do not redraw, recolour, crop or recreate it. If a production-resolution source asset is unavailable, use a clearly labelled temporary wordmark and request the original asset rather than fabricating a logo.
- Brand palette: premium Navy Blue + Metallic Gold + White, with accessible contrast and restrained gold accents.
- Build a consistent design system for typography, spacing, buttons, cards, icons, navigation, forms, map surfaces, status chips, dialogs and motion.
- Use original, properly licensed vehicle, fleet, route and service imagery. The experience should feel like a credible national transport company, not a taxi-only demo.
- Support Hindi and English, responsive layouts for phone/tablet/desktop, accessibility, reduced motion and clear loading/empty/offline/error/success states.

### 10.2 Customer home and booking journey
- Home should make pickup and destination entry prominent, with a clear primary booking action.
- Provide discoverable entry points for City Ride, Outstation, Car Rental, Bus & Coach, Truck & Logistics and other Owner-published services.
- Show recent destinations, relevant offers/promotions, service information and customer support where configured.
- Keep the booking flow short: choose service/vehicle, enter trip details, show a transparent fare estimate and terms, confirm, then show booking status and trip details.
- Do not show fabricated availability, fares, driver details, live maps or tracking. Label estimates and unavailable integrations honestly.

### 10.3 Role-specific experiences
- Customer app: simple discovery, booking, status, trip history, receipts and support.
- Driver/partner app: application status, approved vehicle/availability, assigned trips, navigation handoff and earnings records according to permissions.
- Staff portal: task-focused operations with only assigned modules and records.
- Owner dashboard: premium business overview and full App & Business Control Centre described above.

### 10.4 Functional interaction rules
- Every visible button, link, menu item and form must perform its stated action or be visibly marked unavailable/coming soon; no decorative fake controls.
- Provide validation, confirmation for destructive actions, duplicate-submit protection, useful error messages and retry paths.
- Booking status and tracking must be sourced from backend events; use real-time transport only after the backend channel is implemented and tested.
- Use secure role-based navigation, but enforce all permissions on the server for every protected operation.

### 10.5 Milestones and release gates
1. Audit the current prototype and record the actual implemented versus missing functionality.
2. Establish the STS design tokens, reusable components and responsive navigation.
3. Deliver the customer home and complete tested booking UI flow against documented API contracts.
4. Deliver partner/driver and staff role experiences with server-enforced access.
5. Deliver the Owner dashboard and configuration workflows with audit and rollback.
6. Integrate persistent production backend, authentication/OTP, GPS, notifications and payment providers only after credentials, provider accounts and secure deployment are available.
7. Run automated unit, API, authorization, integration and Android UI tests; verify signed release builds, privacy/security, monitoring, backup/restore and operational readiness before production launch.

A successful debug APK or polished screen is not proof of a production-ready transport marketplace. Each milestone must be tested and reported separately, with incomplete integrations clearly identified.
