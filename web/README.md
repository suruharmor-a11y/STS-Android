# STS Web Platform

The customer website and Owner Control Centre are static HTML/CSS/JavaScript assets under this directory.

## Pages
- `index.html`: customer-facing transport site, OTP login, fare quote, booking request, partner application and support ticket.
- `admin.html`: Owner Control Centre with booking, partner, support, fare, user and audit views.
- `assets/sts.css`: shared responsive navy/gold/white design system.
- `assets/sts.js`: shared API client and page workflows.

## Local preview
Serve this directory with any static HTTP server. Do not open pages through `file://`; browser fetch and WebView origin security require an HTTP(S) origin.

Configure the approved HTTPS API Base URL in the page's Secure STS Connection panel. OTP and API access are unavailable until the production identity provider and backend are configured.

## Security and production
Access tokens remain in page memory. The API base URL is a public endpoint and may be saved locally. Owner APIs require server-verified Supabase MFA AAL2. Do not add secrets to these assets. No demo booking or fake success record is created. If the backend is unavailable, the UI shows the actual API error.

The current production API does not yet provide every screen operation: route directory CRUD, payment ledger/reconciliation, ticket status/replies, vehicle/driver provisioning and GPS dispatch need additional backend work. The page labels these gaps rather than fabricating live data.
