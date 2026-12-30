"""STS prototype API. SQLite persistence for development only; not production-secure."""
import os, sqlite3, uuid
from datetime import datetime, timezone
from typing import Literal
from fastapi import FastAPI, HTTPException, Header
from pydantic import BaseModel, Field

DB = os.getenv("STS_DB", "sts-dev.sqlite3")
app = FastAPI(title="STS API", version="0.2.0")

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
    return c

class BookingIn(BaseModel):
    customer_name: str = Field(min_length=2, max_length=80)
    mobile: str = Field(pattern=r"^[6-9][0-9]{9}$")
    pickup: str = Field(min_length=2, max_length=160)
    drop: str = Field(min_length=2, max_length=160)
    vehicle_type: str = Field(min_length=2, max_length=60)

class PartnerIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    mobile: str = Field(pattern=r"^[6-9][0-9]{9}$")
    partner_type: Literal["driver", "vehicle_owner", "fleet_owner"]

@app.get("/health")
def health():
    return {"status": "ok", "service": "STS API", "mode": "development"}

@app.post("/api/bookings", status_code=201)
def create_booking(data: BookingIn):
    booking_id = "STS-" + uuid.uuid4().hex[:10].upper()
    created = datetime.now(timezone.utc).isoformat()
    with connect() as c:
        c.execute("INSERT INTO bookings VALUES (?,?,?,?,?,?,?,?)",
                  (booking_id, data.customer_name, data.mobile, data.pickup,
                   data.drop, data.vehicle_type, "received", created))
    return {"booking_id": booking_id, "status": "received", "created_at": created}

@app.get("/api/bookings/{booking_id}")
def get_booking(booking_id: str):
    with connect() as c:
        row = c.execute("SELECT booking_id,status,created_at FROM bookings WHERE booking_id=?",
                        (booking_id,)).fetchone()
    if not row: raise HTTPException(404, "Booking not found")
    return dict(row)

@app.post("/api/partner-applications", status_code=201)
def apply_partner(data: PartnerIn):
    app_id = "APP-" + uuid.uuid4().hex[:10].upper()
    created = datetime.now(timezone.utc).isoformat()
    with connect() as c:
        c.execute("INSERT INTO applications VALUES (?,?,?,?,?,?,?,?)",
                  (app_id, data.name, data.mobile, data.partner_type,
                   "pending_owner_approval", 0, created, None))
    return {"application_id": app_id, "status": "pending_owner_approval",
            "partner_active": False, "created_at": created}

@app.post("/api/owner/applications/{application_id}/decision")
def owner_decision(application_id: str, approved: bool,
                   x_sts_owner_token: str | None = Header(default=None)):
    expected = os.getenv("STS_OWNER_TOKEN")
    if not expected or not x_sts_owner_token or x_sts_owner_token != expected:
        raise HTTPException(403, "Owner authorization required")
    with connect() as c:
        row = c.execute("SELECT application_id FROM applications WHERE application_id=?",
                        (application_id,)).fetchone()
        if not row: raise HTTPException(404, "Application not found")
        status = "approved" if approved else "rejected"
        active = 1 if approved else 0
        decided = datetime.now(timezone.utc).isoformat()
        c.execute("UPDATE applications SET status=?,partner_active=?,decision_at=? WHERE application_id=?",
                  (status, active, decided, application_id))
    return {"application_id": application_id, "status": status,
            "partner_active": bool(active), "decision_at": decided}
