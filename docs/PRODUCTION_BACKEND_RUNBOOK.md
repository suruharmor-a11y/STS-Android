# STS production backend deployment runbook

This repository now has a separate FastAPI production entrypoint at `backend/prod_app.py`.
The existing `backend/main.py` remains a development-only SQLite API for legacy tests.
Never expose the development API or its static Owner token as a production service.

## Current architecture

- FastAPI production API: `uvicorn prod_app:app` (run from `backend/`).
- Managed database: PostgreSQL via SQLAlchemy + psycopg.
- Schema lifecycle: Alembic migration `0001_prod_marketplace`.
- Identity/OTP: Supabase Auth phone OTP proxy; JWTs are verified with Supabase JWKS.
- Owner: configured by the exact Supabase Auth user UUID in `STS_OWNER_USER_ID`; Owner endpoints additionally require JWT `aal2`.
- Driver dispatch: approved online driver polls `GET /v1/driver/dispatch`, accepts or rejects, then posts trip transitions.
- API health: `/health/live` and `/health/ready`.

## Required deployment variables

Set these in the hosting provider's encrypted environment-variable manager. Do not put real values in GitHub, Android assets, or this file.

- `STS_ENVIRONMENT=production`
- `DATABASE_URL=postgresql+psycopg://...?...sslmode=require` (use the Supabase pooler connection for serverless deployments where appropriate; keep TLS enabled).
- `SUPABASE_URL=https://<project-ref>.supabase.co`
- `SUPABASE_PUBLISHABLE_KEY=<publishable key>`
- `STS_OWNER_USER_ID=<pre-provisioned owner UUID>`
- `STS_MAPS_API_KEY=<Google Routes API key>`
- `STS_CORS_ORIGINS=https://appassets.androidplatform.net,<approved web origins>`
- Optional: `LOG_LEVEL=INFO`

The API refuses production startup when the database URL is not PostgreSQL or does not request TLS. It never falls back to SQLite in production.

## Supabase Auth setup

1. Create a dedicated STS production Supabase project. Do not reuse TEZ-INFOTECH-STAGING, DailyKhata-Cloud, or an unrelated inactive project.
2. Enable phone sign-in and configure a supported SMS provider account. Supabase Auth handles OTP generation, verification, expiry, and provider rate limits.
3. Configure SMS rate limits and CAPTCHA/abuse protection in Auth settings. For India, complete applicable TRAI DLT sender/template registration with the chosen SMS provider before sending real OTPs.
4. Configure asymmetric JWT signing (ES256 or RS256). The API deliberately rejects unsigned, expired, wrong-issuer, wrong-audience, and unsupported-algorithm tokens.
5. Enable TOTP MFA for the Owner account. Owner routes reject AAL1 tokens and require AAL2.
6. Provision the Owner Auth user through a verified process, then set that exact UUID as `STS_OWNER_USER_ID`. Never allow signup metadata to grant privileged roles.
7. Configure a private KYC Storage bucket and access rules before accepting documents. KYC upload/download endpoints are not yet implemented.
8. The Android bundle currently supports first-factor phone OTP only. It does not yet implement the TOTP enrollment/challenge UI needed to obtain an AAL2 Owner session; Owner API endpoints remain blocked from this APK until that UI or a separately verified AAL2 session flow is added.

Supabase Auth phone OTP setup and country-specific SMS requirements:
https://supabase.com/docs/guides/auth/phone-login

JWT verification/JWKS and asymmetric signing guidance:
https://supabase.com/docs/guides/auth/jwts

## Database migration and backups

From `backend/` with the production environment loaded:

```bash
pip install -r requirements.txt
alembic upgrade head
```

Migration enables RLS on all marketplace tables and revokes direct `anon`/`authenticated` table grants when those Supabase roles exist. The API accesses data through its server-side database connection; never expose that connection string to the Android client.

Backup policy required before launch:
- Enable managed daily backups on the selected Supabase plan.
- Use point-in-time recovery where the selected plan supports it and the recovery objective requires it.
- Schedule encrypted off-platform logical exports for an independent copy.
- Restrict backup access to designated operators.
- Perform a restore drill into a separate non-production project and record RPO/RTO evidence before launch.

Backups are not yet configured or tested because no dedicated STS production database project has been provisioned.

## Deploy container

The backend includes `backend/Dockerfile`. Build and run it with the deployment platform of choice, setting the variables above and a health check to `/health/ready`. Expose only HTTPS publicly. The current repository does not contain a configured hosting project, domain, database URL, or provider credentials; no live deployment URL is claimed.

## API workflow currently implemented

- OTP request/verify: `POST /v1/auth/otp/request`, `POST /v1/auth/otp/verify`.
- Current identity: `GET /v1/me`.
- Fare quote: `POST /v1/fare-quotes`; server calls Google Routes API for distance and reads enabled fare rules from PostgreSQL.
- Booking: `POST /v1/bookings`; customer-owned, quote-bound, expiring, single-use quote and idempotency key.
- Booking history/detail/cancel: `GET /v1/bookings`, `GET /v1/bookings/{id}`, `POST /v1/bookings/{id}/cancel`.
- Partner application: `POST /v1/partner/applications`, `GET /v1/partner/applications/me`.
- Driver: availability, dispatch polling, accept/reject and trip status transitions.
- Owner: partner decision, fare rules, booking list, support queue, audit events, account suspension.
- Support: authenticated ticket creation and customer history.

## Explicit production blockers

- No STS production Supabase project or Postgres credentials has been selected/provisioned.
- No SMS provider account, sender ID/template/TRAi DLT setup, CAPTCHA policy or Auth provider configuration has been supplied.
- No Google Routes API key has been supplied.
- No hosting project/domain has been selected or linked; the available Vercel team currently has no STS project linked.
- Partner KYC secure upload/review, vehicle provisioning, staff granular permissions, Android Owner TOTP enrollment/challenge UI, realtime push/WebSocket updates, GPS tracking, payments, commissions/payouts and operational alerting remain incomplete.
- Driver records are not activated merely by approving an application; KYC and vehicle verification must be completed first.
- No physical handset E2E test has been performed.

Do not use this milestone for real bookings or real customer/KYC data until the deployment, provider setup, restore drill, security review and physical-device E2E tests pass.
