"""STS transport API prototype.

SQLite is supported for local development/test only. Production use requires a
managed PostgreSQL deployment, HTTPS, managed identity and server-side RBAC.
No endpoint in this module claims to provide production authentication.
"""
import hmac
import os
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Literal

from fastapi import FastAPI, Header, HTTPException, Query
from pydantic import BaseModel, Field

DB = os.getenv("STS_DB", "sts-dev.sqlite3")
ENVIRONMENT = os.getenv("STS_ENVIRONMENT", "development")
app = FastAPI(title="STS Transport API", version="0.3.0")


def now_iso():
    return datetime.now(timezone.utc).isoformat()


def connect():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    c.execute("""CREATE TABLE IF NOT EXISTS bookings (
        booking_id TEXT PRIMARY KEY, customer_name TEXT NOT NULL, mobile TEXT NOT NULL,
        pickup TEXT NOT NULL, drop_location TEXT NOT NULL, vehicle_type TEXT NOT NULL,
        status TEXT NOT NULL, created_at TEXT NOT NULL)""")
    c.execute("""CREATE TABLE IF NOT EXISTS applications (
        application_id TEXT PRIMARY KEY, name TEXT NOT NULL, mobile TEXT NOT NULL,
        partner_type TEXT NOT NULL, status TEXT NOT NULL, partner_active INTEGER NOT NULL,
        created_at TEXT NOT NULL, decision_at TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS booking_events (
        event_id TEXT PRIMARY KEY, booking_id TEXT NOT NULL, old_status TEXT,
        new_status TEXT NOT NULL, actor TEXT NOT NULL, created_at TEXT NOT NULL)""")
    return c


def _owner(token):
    expected = os.getenv("STS_OWNER_TOKEN", "")
    if not expected or not token or not hmac.compare_digest(token, expected):
        raise HTTPException(403, "Owner authorization required")
    if ENVIRONMENT == "production":
        raise HTTPException(503, "Static owner token is disabled in production; configure managed identity and RBAC")


class BookingIn(BaseModel):
    customer_name: str = Field(min_length=2, max_length=80)
    mobile: str = Field(pattern=r"^[6-9][0-9]{9}$")
    pickup: str = Field(min_length=2, max_length=160)
    drop: str = Field(min_length=2, max_length=160)
    vehicle_type: str = Field(min_length=2, max_length=60)
    distance_km: float = Field(default=1, gt=0, le=3000)


class PartnerIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    mobile: str = Field(pattern=r"^[6-9][0-9]{9}$")
    partner_type: Literal["driver", "vehicle_owner", "fleet_owner"]


class SupportIn(BaseModel):
    mobile: str = Field(pattern=r"^[6-9][0-9]{9}$")
    subject: str = Field(min_length=3, max_length=120)
    message: str = Field(min_length=5, max_length=2000)


class ServiceIn(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    enabled: bool = True
    display_order: int = Field(default=0, ge=0, le=10000)


class FareQuoteIn(BaseModel):
    vehicle_type: str = Field(min_length=2, max_length=60)
    distance_km: float = Field(gt=0, le=3000)
    waiting_minutes: int = Field(default=0, ge=0, le=1440)


# Explicitly provisional development tariff. Owner-managed versioning and taxes
# are intentionally not represented as live production fare configuration.
DEV_TARIFFS = {
    "Bike": {"base": 25, "per_km": 8},
    "Car": {"base": 80, "per_km": 13},
    "SUV": {"base": 120, "per_km": 17},
    "Tempo Traveller": {"base": 250, "per_km": 22},
    "Bus": {"base": 500, "per_km": 35},
    "Pickup": {"base": 100, "per_km": 16},
    "Truck": {"base": 350, "per_km": 28},
}


def _ensure_support(c):
    c.execute("""CREATE TABLE IF NOT EXISTS support_tickets (
        ticket_id TEXT PRIMARY KEY, mobile TEXT NOT NULL, subject TEXT NOT NULL,
        message TEXT NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL)""")


def _ensure_services(c):
    c.execute("""CREATE TABLE IF NOT EXISTS services (
        service_id TEXT PRIMARY KEY, name TEXT NOT NULL, enabled INTEGER NOT NULL,
        display_order INTEGER NOT NULL, updated_at TEXT NOT NULL)""")


@app.get("/health")
def health():
    return {
        "status": "ok",
        "service": "STS API",
        "mode": ENVIRONMENT,
        "production_ready": False if ENVIRONMENT != "production" else False,
        "integrations": {
            "otp": bool(os.getenv("STS_OTP_PROVIDER_URL") and os.getenv("STS_OTP_PROVIDER_KEY")),
            "maps": bool(os.getenv("STS_MAPS_PROVIDER_KEY")),
            "payments": bool(os.getenv("STS_PAYMENT_PROVIDER_KEY")),
            "database": "sqlite-development-only",
            "authentication": "not-configured",
        },
    }


@app.post("/api/fare-quotes", status_code=200)
def create_fare_quote(data: FareQuoteIn):
    tariff = DEV_TARIFFS.get(data.vehicle_type)
    if not tariff:
        raise HTTPException(422, "Unsupported vehicle type for development quote")
    base = tariff["base"]
    distance = round(data.distance_km * tariff["per_km"], 2)
    waiting = round(data.waiting_minutes * 1.5, 2)
    total = round(base + distance + waiting, 2)
    return {
        "quote_id": "QTE-" + uuid.uuid4().hex[:10].upper(),
        "currency": "INR",
        "vehicle_type": data.vehicle_type,
        "distance_km": data.distance_km,
        "breakdown": {"base_fare": base, "distance_fare": distance, "waiting_fare": waiting},
        "estimated_total": total,
        "status": "development_estimate",
        "disclaimer": "Provisional development tariff; not a binding/live fare. Taxes, tolls, night charges and operational rules are not configured.",
    }


@app.post("/api/bookings", status_code=201)
def create_booking(data: BookingIn):
    booking_id = "STS-" + uuid.uuid4().hex[:10].upper()
    created = now_iso()
    with connect() as c:
        c.execute("INSERT INTO bookings VALUES (?,?,?,?,?,?,?,?)",
                  (booking_id, data.customer_name, data.mobile, data.pickup,
                   data.drop, data.vehicle_type, "received", created))
        c.execute("INSERT INTO booking_events VALUES (?,?,?,?,?,?)",
                  ("EVT-" + uuid.uuid4().hex[:10], booking_id, None, "received", "system", created))
    return {"booking_id": booking_id, "status": "received", "created_at": created,
            "dispatch_status": "not_configured", "tracking_status": "not_available"}


@app.get("/api/bookings")
def customer_bookings(mobile: str = Query(pattern=r"^[6-9][0-9]{9}$")):
    # This is a development lookup by phone, NOT proof of customer identity.
    with connect() as c:
        rows = c.execute("""SELECT booking_id,customer_name,mobile,pickup,drop_location,
            vehicle_type,status,created_at FROM bookings WHERE mobile=?
            ORDER BY created_at DESC LIMIT 100""", (mobile,)).fetchall()
    return {"items": [dict(r) for r in rows], "authorization": "development_mobile_filter_only"}


@app.get("/api/bookings/{booking_id}")
def get_booking(booking_id: str):
    with connect() as c:
        row = c.execute("""SELECT booking_id,status,created_at,pickup,drop_location,
            vehicle_type FROM bookings WHERE booking_id=?""", (booking_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Booking not found")
    return dict(row)


@app.post("/api/bookings/{booking_id}/cancel")
def cancel_booking(booking_id: str, mobile: str = Query(pattern=r"^[6-9][0-9]{9}$")):
    # Ownership is only mobile-match in development. Production must derive
    # customer identity from a verified session, never from a query argument.
    with connect() as c:
        row = c.execute("SELECT mobile,status FROM bookings WHERE booking_id=?", (booking_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Booking not found")
        if row["mobile"] != mobile:
            raise HTTPException(403, "Booking does not belong to this mobile number")
        if row["status"] not in ("received", "pending"):
            raise HTTPException(409, "Booking can no longer be cancelled")
        stamp = now_iso()
        c.execute("UPDATE bookings SET status='cancelled' WHERE booking_id=?", (booking_id,))
        c.execute("INSERT INTO booking_events VALUES (?,?,?,?,?,?)",
                  ("EVT-" + uuid.uuid4().hex[:10], booking_id, row["status"], "cancelled", "customer-development", stamp))
    return {"booking_id": booking_id, "status": "cancelled", "created_at": stamp}


@app.post("/api/partner-applications", status_code=201)
def apply_partner(data: PartnerIn):
    app_id = "APP-" + uuid.uuid4().hex[:10].upper()
    created = now_iso()
    with connect() as c:
        c.execute("INSERT INTO applications VALUES (?,?,?,?,?,?,?,?)",
                  (app_id, data.name, data.mobile, data.partner_type,
                   "pending_owner_approval", 0, created, None))
    return {"application_id": app_id, "status": "pending_owner_approval",
            "partner_active": False, "created_at": created}


@app.get("/api/partner-applications/{application_id}")
def partner_application_status(application_id: str, mobile: str = Query(pattern=r"^[6-9][0-9]{9}$")):
    with connect() as c:
        row = c.execute("""SELECT application_id,name,partner_type,status,partner_active,
            created_at,decision_at FROM applications WHERE application_id=? AND mobile=?""",
                        (application_id, mobile)).fetchone()
    if not row:
        raise HTTPException(404, "Application not found for this mobile number")
    return dict(row)


@app.post("/api/owner/applications/{application_id}/decision")
def owner_decision(application_id: str, approved: bool,
                   x_sts_owner_token: str | None = Header(default=None)):
    _owner(x_sts_owner_token)
    with connect() as c:
        row = c.execute("SELECT application_id,status FROM applications WHERE application_id=?",
                        (application_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Application not found")
        if row["status"] != "pending_owner_approval":
            raise HTTPException(409, "Application already decided")
        status = "approved" if approved else "rejected"
        active = 1 if approved else 0
        decided = now_iso()
        c.execute("UPDATE applications SET status=?,partner_active=?,decision_at=? WHERE application_id=?",
                  (status, active, decided, application_id))
    return {"application_id": application_id, "status": status,
            "partner_active": bool(active), "decision_at": decided}


@app.post("/api/support", status_code=201)
def create_support(data: SupportIn):
    ticket_id = "SUP-" + uuid.uuid4().hex[:10].upper()
    created = now_iso()
    with connect() as c:
        _ensure_support(c)
        c.execute("INSERT INTO support_tickets VALUES (?,?,?,?,?,?)",
                  (ticket_id, data.mobile, data.subject, data.message, "open", created))
    return {"ticket_id": ticket_id, "status": "open", "created_at": created}


@app.get("/api/owner/applications")
def owner_applications(x_sts_owner_token: str | None = Header(default=None)):
    _owner(x_sts_owner_token)
    with connect() as c:
        rows = c.execute("""SELECT application_id,name,mobile,partner_type,status,
            partner_active,created_at,decision_at FROM applications
            ORDER BY created_at DESC LIMIT 500""").fetchall()
    return {"items": [dict(r) for r in rows]}


@app.get("/api/owner/support")
def owner_support(x_sts_owner_token: str | None = Header(default=None)):
    _owner(x_sts_owner_token)
    with connect() as c:
        _ensure_support(c)
        rows = c.execute("SELECT * FROM support_tickets ORDER BY created_at DESC LIMIT 500").fetchall()
    return {"items": [dict(r) for r in rows]}


@app.get("/api/owner/services")
def owner_services(x_sts_owner_token: str | None = Header(default=None)):
    _owner(x_sts_owner_token)
    with connect() as c:
        _ensure_services(c)
        rows = c.execute("SELECT * FROM services ORDER BY display_order,name").fetchall()
    return {"items": [dict(r) for r in rows]}


@app.post("/api/owner/services", status_code=201)
def owner_add_service(data: ServiceIn, x_sts_owner_token: str | None = Header(default=None)):
    _owner(x_sts_owner_token)
    service_id = "SVC-" + uuid.uuid4().hex[:10].upper()
    with connect() as c:
        _ensure_services(c)
        c.execute("INSERT INTO services VALUES (?,?,?,?,?)",
                  (service_id, data.name, int(data.enabled), data.display_order, now_iso()))
    return {"service_id": service_id, "name": data.name, "enabled": data.enabled}
