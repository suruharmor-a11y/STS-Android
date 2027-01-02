"""Production API entrypoint.

Supabase Auth handles OTP delivery/expiry/rate limits. PostgreSQL stores roles,
partner approvals, fare rules, bookings and audit events. Configure ES256/RS256
JWT signing and enforce CAPTCHA/provider rate limits in Supabase Auth.
"""
import os
import uuid
import logging
import json
import time
import math
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP

import httpx
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database import get_db, engine
from models import Base, AuditEvent, Booking, Driver, DriverBookingDecline, FareQuote, FareRule, PartnerApplication, SupportTicket, UserProfile
from security import current_user, require_owner, require_roles

app = FastAPI(title="STS Production Transport API", version="1.0.0")
logger = logging.getLogger("sts.api")
logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"),
                    format="%(message)s")


@app.middleware("http")
async def request_logging(request: Request, call_next):
    request_id = request.headers.get("x-request-id") or str(uuid.uuid4())
    started = time.monotonic()
    try:
        response = await call_next(request)
        status = response.status_code
    except Exception:
        status = 500
        logger.exception(json.dumps({"event": "request.failed", "request_id": request_id,
                                     "method": request.method, "path": request.url.path}))
        raise
    elapsed_ms = round((time.monotonic() - started) * 1000, 2)
    logger.info(json.dumps({"event": "request.completed", "request_id": request_id,
                            "method": request.method, "path": request.url.path,
                            "status": status, "duration_ms": elapsed_ms}))
    response.headers["X-Request-ID"] = request_id
    return response
allowed_origins = [x.strip() for x in os.getenv("STS_CORS_ORIGINS", "").split(",") if x.strip()]
if allowed_origins:
    app.add_middleware(CORSMiddleware, allow_origins=allowed_origins,
                       allow_credentials=False, allow_methods=["GET", "POST", "PATCH"],
                       allow_headers=["Authorization", "Content-Type", "Idempotency-Key"])


def utcnow():
    return datetime.now(timezone.utc)


def audit(db, actor_id, action, entity_type, entity_id, details=None):
    db.add(AuditEvent(actor_id=actor_id, action=action, entity_type=entity_type,
                      entity_id=str(entity_id), details=details or {}))


def provider_config():
    url = os.getenv("SUPABASE_URL", "").rstrip("/")
    key = os.getenv("SUPABASE_PUBLISHABLE_KEY", "")
    if not url.startswith("https://") or not key:
        raise HTTPException(503, "OTP provider is not configured")
    return url, key


class OtpRequest(BaseModel):
    phone: str = Field(pattern=r"^\+[1-9][0-9]{7,14}$")
    captcha_token: str | None = Field(default=None, max_length=4096)


class OtpVerify(BaseModel):
    phone: str = Field(pattern=r"^\+[1-9][0-9]{7,14}$")
    token: str = Field(pattern=r"^[0-9]{6,8}$")
    captcha_token: str | None = Field(default=None, max_length=4096)


class PartnerApplicationIn(BaseModel):
    partner_type: str = Field(pattern=r"^(driver|vehicle_owner|fleet_owner)$")
    legal_name: str = Field(min_length=2, max_length=120)
    vehicle_category: str = Field(pattern=r"^(cargo_3w|pickup|mini_truck|light_truck|medium_truck|heavy_truck)$")
    vehicle_registration: str = Field(min_length=4, max_length=30)


class FareQuoteIn(BaseModel):
    pickup: str = Field(min_length=3, max_length=240)
    drop: str = Field(min_length=3, max_length=240)
    vehicle_category: str = Field(pattern=r"^(cargo_3w|pickup|mini_truck|light_truck|medium_truck|heavy_truck)$")
    pickup_latitude: float | None = Field(default=None, ge=-90, le=90)
    pickup_longitude: float | None = Field(default=None, ge=-180, le=180)
    cargo_type: str = Field(default="सामान", min_length=2, max_length=120)
    weight_kg: Decimal | None = Field(default=None, gt=0, le=50000)


class BookingIn(BaseModel):
    quote_id: uuid.UUID
    idempotency_key: str = Field(min_length=12, max_length=100)


class DriverStatusIn(BaseModel):
    online: bool


class DriverLocationIn(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class TripStatusIn(BaseModel):
    status: str = Field(pattern=r"^(arriving|started|completed)$")


class SupportIn(BaseModel):
    subject: str = Field(min_length=3, max_length=120)
    message: str = Field(min_length=5, max_length=2000)


class PartnerKycIn(BaseModel):
    kyc_status: str = Field(pattern=r"^(verified|rejected)$")


class UserRoleIn(BaseModel):
    role: str = Field(pattern=r"^(customer|staff)$")


class FareRuleIn(BaseModel):
    vehicle_category: str = Field(pattern=r"^(cargo_3w|pickup|mini_truck|light_truck|medium_truck|heavy_truck)$")
    base_fare: Decimal = Field(ge=0, le=100000)
    per_km: Decimal = Field(ge=0, le=10000)
    waiting_per_minute: Decimal = Field(default=Decimal("0"), ge=0, le=1000)
    minimum_fare: Decimal = Field(default=Decimal("0"), ge=0, le=100000)
    commission_percent: Decimal = Field(default=Decimal("0"), ge=0, le=100)


@app.get("/health/live")
def live():
    return {"status": "ok", "service": "sts-api"}


@app.get("/health/ready")
def ready(db: Session = Depends(get_db)):
    try:
        db.execute(select(1))
        revision = db.execute(text("SELECT version_num FROM alembic_version")).scalar_one_or_none()
    except Exception:
        raise HTTPException(503, "Database unavailable or migrations not applied")
    schema_ready = revision == "0004_cargo_details"
    identity_ready = bool(os.getenv("SUPABASE_URL") and os.getenv("SUPABASE_PUBLISHABLE_KEY"))
    maps_ready = bool(os.getenv("STS_MAPS_API_KEY"))
    owner_ready = bool(os.getenv("STS_OWNER_USER_ID"))
    configured = schema_ready and identity_ready and maps_ready and owner_ready and engine.dialect.name == "postgresql"
    return {"status": "ready" if configured else "degraded",
            "database": engine.dialect.name, "schema_migration": revision,
            "identity_provider_configured": identity_ready,
            "maps_provider_configured": maps_ready,
            "owner_identity_configured": owner_ready}


@app.post("/v1/auth/otp/request")
def request_otp(data: OtpRequest, request: Request):
    url, key = provider_config()
    payload = {"phone": data.phone, "channel": "sms"}
    if data.captcha_token:
        payload["gotrue_meta_security"] = {"captcha_token": data.captcha_token}
    try:
        response = httpx.post(url + "/auth/v1/otp", headers={"apikey": key},
                              json=payload, timeout=12)
    except httpx.RequestError:
        raise HTTPException(503, "OTP provider temporarily unavailable")
    if response.status_code >= 400:
        raise HTTPException(429 if response.status_code == 429 else 502,
                            "OTP could not be sent; verify provider and rate-limit settings")
    return {"status": "otp_requested", "message": "If the number is eligible, an OTP has been sent."}


@app.post("/v1/auth/otp/verify")
def verify_otp(data: OtpVerify):
    url, key = provider_config()
    payload = {"phone": data.phone, "token": data.token, "type": "sms"}
    if data.captcha_token:
        payload["gotrue_meta_security"] = {"captcha_token": data.captcha_token}
    try:
        response = httpx.post(url + "/auth/v1/verify", headers={"apikey": key},
                              json=payload, timeout=12)
    except httpx.RequestError:
        raise HTTPException(503, "OTP provider temporarily unavailable")
    if response.status_code >= 400:
        raise HTTPException(401, "OTP invalid or expired")
    return response.json()


@app.get("/v1/me")
def me(user=Depends(current_user)):
    p = user["profile"]
    return {"id": str(p.id), "phone": p.phone, "role": p.role, "active": p.active}


def route_distance_m(origin, destination):
    api_key = os.getenv("STS_MAPS_API_KEY", "")
    if not api_key:
        raise HTTPException(503, "Maps provider credentials are required for server-side route distance")
    try:
        response = httpx.post("https://routes.googleapis.com/directions/v2:computeRoutes",
                              headers={"X-Goog-Api-Key": api_key, "X-Goog-FieldMask": "routes.distanceMeters"},
                              json={"origin": {"address": origin}, "destination": {"address": destination},
                                    "travelMode": "DRIVE", "routingPreference": "TRAFFIC_AWARE"}, timeout=12)
        response.raise_for_status()
        payload = response.json()
        if not payload.get("routes"):
            raise HTTPException(422, "Route could not be calculated")
        return int(payload["routes"][0]["distanceMeters"])
    except httpx.HTTPStatusError:
        raise HTTPException(502, "Maps provider rejected the route request")
    except httpx.RequestError:
        raise HTTPException(503, "Maps provider temporarily unavailable")


@app.post("/v1/fare-quotes", status_code=201)
def fare_quote(data: FareQuoteIn, user=Depends(require_roles("customer", "staff", "owner")),
               db: Session = Depends(get_db)):
    rule = db.scalar(select(FareRule).where(FareRule.vehicle_category == data.vehicle_category,
                                           FareRule.enabled.is_(True)))
    if rule is None:
        raise HTTPException(503, "Fare rule is not configured for this vehicle category")
    distance_m = route_distance_m(data.pickup, data.drop)
    km = Decimal(distance_m) / Decimal(1000)
    fare = Decimal(rule.base_fare) + km * Decimal(rule.per_km)
    fare = max(fare, Decimal(rule.minimum_fare)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    quote = FareQuote(id=uuid.uuid4(), customer_id=user["id"], pickup=data.pickup, drop_location=data.drop,
                      vehicle_category=data.vehicle_category, distance_m=distance_m,
                      fare_total=fare, pickup_latitude=data.pickup_latitude, pickup_longitude=data.pickup_longitude,
                      cargo_type=data.cargo_type, weight_kg=data.weight_kg,
                      expires_at=utcnow() + timedelta(minutes=5))
    db.add(quote)
    db.commit()
    return {"quote_id": str(quote.id), "currency": "INR", "distance_m": distance_m,
            "fare_total": str(fare), "expires_at": quote.expires_at.isoformat(), "status": "server_quote"}


@app.post("/v1/bookings", status_code=201)
def create_booking(data: BookingIn, user=Depends(require_roles("customer")),
                   db: Session = Depends(get_db)):
    existing = db.scalar(select(Booking).where(Booking.customer_id == user["id"],
                                                   Booking.idempotency_key == data.idempotency_key))
    if existing:
        return {"booking_id": str(existing.id), "status": existing.status, "duplicate": True}
    quote = db.scalar(select(FareQuote).where(FareQuote.id == data.quote_id,
                                             FareQuote.customer_id == user["id"]).with_for_update())
    if quote is None or quote.expires_at <= utcnow():
        raise HTTPException(409, "Fare quote is missing, expired or not owned by this account")
    if quote.consumed:
        existing = db.scalar(select(Booking).where(Booking.customer_id == user["id"],
                                                   Booking.idempotency_key == data.idempotency_key))
        if existing:
            return {"booking_id": str(existing.id), "status": existing.status, "duplicate": True}
        raise HTTPException(409, "Fare quote has already been used")
    quote.consumed = True
    booking = Booking(id=uuid.uuid4(), customer_id=user["id"], quote_id=quote.id,
                      idempotency_key=data.idempotency_key, status="requested",
                      pickup=quote.pickup, drop_location=quote.drop_location,
                      vehicle_category=quote.vehicle_category, distance_m=quote.distance_m,
                      fare_total=quote.fare_total, pickup_latitude=quote.pickup_latitude, pickup_longitude=quote.pickup_longitude, cargo_type=quote.cargo_type, weight_kg=quote.weight_kg)
    db.add(booking)
    audit(db, user["id"], "booking.requested", "booking", booking.id,
          {"fare_quote_id": str(quote.id)})
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.scalar(select(Booking).where(Booking.customer_id == user["id"],
                                                   Booking.idempotency_key == data.idempotency_key))
        if existing:
            return {"booking_id": str(existing.id), "status": existing.status, "duplicate": True}
        raise HTTPException(409, "Booking could not be created")
    return {"booking_id": str(booking.id), "status": booking.status, "fare_total": str(booking.fare_total)}


@app.get("/v1/bookings")
def booking_history(user=Depends(current_user), db: Session = Depends(get_db)):
    if user["profile"].role == "customer":
        rows = db.scalars(select(Booking).where(Booking.customer_id == user["id"])
                          .order_by(Booking.created_at.desc()).limit(100)).all()
    elif user["profile"].role == "driver":
        rows = db.scalars(select(Booking).where(Booking.driver_id == user["id"])
                          .order_by(Booking.created_at.desc()).limit(100)).all()
    elif user["profile"].role in ("staff", "owner"):
        rows = db.scalars(select(Booking).order_by(Booking.created_at.desc()).limit(100)).all()
    else:
        raise HTTPException(403, "Booking access denied")
    return {"items": [{"booking_id": str(x.id), "status": x.status,
                       "pickup": x.pickup, "drop": x.drop_location,
                       "fare_total": str(x.fare_total)} for x in rows]}


@app.get("/v1/bookings/{booking_id}")
def booking_detail(booking_id: uuid.UUID, user=Depends(current_user), db: Session = Depends(get_db)):
    b = db.get(Booking, booking_id)
    if b is None:
        raise HTTPException(404, "Booking not found")
    if user["profile"].role == "customer" and b.customer_id != user["id"]:
        raise HTTPException(404, "Booking not found")
    if user["profile"].role == "driver" and b.driver_id != user["id"]:
        raise HTTPException(404, "Booking not found")
    if user["profile"].role not in ("customer", "driver", "staff", "owner"):
        raise HTTPException(403, "Booking access denied")
    driver = db.get(Driver, b.driver_id) if b.driver_id else None
    location_fresh = bool(driver and driver.latitude is not None and driver.longitude is not None
                          and driver.location_updated_at and driver.location_updated_at >= utcnow() - timedelta(minutes=3))
    return {"booking_id": str(b.id), "status": b.status, "pickup": b.pickup,
            "drop": b.drop_location, "vehicle_category": b.vehicle_category,
            "fare_total": str(b.fare_total),
            "driver_location": ({"latitude": float(driver.latitude), "longitude": float(driver.longitude),
                                 "updated_at": driver.location_updated_at.isoformat()} if location_fresh else None)}


@app.post("/v1/partner/applications", status_code=201)
def apply_partner(data: PartnerApplicationIn, user=Depends(require_roles("customer")),
                  db: Session = Depends(get_db)):
    existing = db.scalar(select(PartnerApplication).where(
        PartnerApplication.user_id == user["id"],
        PartnerApplication.status.in_(["pending", "approved"])))
    if existing:
        raise HTTPException(409, "An active or pending partner application already exists")
    application = PartnerApplication(id=uuid.uuid4(), user_id=user["id"], partner_type=data.partner_type,
                                     legal_name=data.legal_name, vehicle_category=data.vehicle_category,
                                     vehicle_registration=data.vehicle_registration)
    db.add(application)
    audit(db, user["id"], "partner.application_submitted", "partner_application", application.id)
    db.commit()
    return {"application_id": str(application.id), "status": application.status,
            "partner_active": False, "kyc_status": application.kyc_status}


@app.get("/v1/partner/applications/me")
def my_partner_application(user=Depends(current_user), db: Session = Depends(get_db)):
    row = db.scalar(select(PartnerApplication).where(PartnerApplication.user_id == user["id"])
                    .order_by(PartnerApplication.created_at.desc()))
    if row is None:
        raise HTTPException(404, "No partner application found")
    return {"application_id": str(row.id), "status": row.status, "kyc_status": row.kyc_status}


@app.post("/v1/driver/availability")
def driver_availability(data: DriverStatusIn, user=Depends(require_roles("driver")),
                        db: Session = Depends(get_db)):
    driver = db.get(Driver, user["id"])
    if driver is None or not driver.approved:
        raise HTTPException(403, "Driver is not approved")
    if not data.online:
        active_trip = db.scalar(select(Booking.id).where(
            Booking.driver_id == user["id"], Booking.status.in_(["accepted", "arriving", "started"])).limit(1))
        if active_trip is not None:
            raise HTTPException(409, "Complete the active trip before going offline")
    driver.online = data.online
    driver.updated_at = utcnow()
    audit(db, user["id"], "driver.availability_changed", "driver", user["id"], {"online": data.online})
    db.commit()
    return {"online": driver.online}


@app.post("/v1/driver/location")
def update_driver_location(data: DriverLocationIn, user=Depends(require_roles("driver")),
                           db: Session = Depends(get_db)):
    driver = db.get(Driver, user["id"])
    if driver is None or not driver.approved:
        raise HTTPException(403, "Approved driver required")
    if not driver.online:
        raise HTTPException(409, "Driver must be online to share location")
    driver.latitude = data.latitude
    driver.longitude = data.longitude
    driver.location_updated_at = utcnow()
    driver.updated_at = utcnow()
    db.commit()
    return {"updated": True, "location_updated_at": driver.location_updated_at.isoformat()}


@app.get("/v1/driver/dispatch")
def driver_dispatch(user=Depends(require_roles("driver")), db: Session = Depends(get_db)):
    driver = db.get(Driver, user["id"])
    if driver is None or not driver.approved or not driver.online or not driver.available:
        raise HTTPException(403, "Approved available online driver session required")
    if driver.latitude is None or driver.longitude is None or driver.location_updated_at is None or driver.location_updated_at < utcnow() - timedelta(minutes=3):
        return {"items": [], "reason": "fresh_driver_location_required"}
    declined = select(DriverBookingDecline.booking_id).where(DriverBookingDecline.driver_id == user["id"])
    rows = db.scalars(select(Booking).where(Booking.status == "requested", Booking.vehicle_category == driver.vehicle_category, Booking.pickup_latitude.is_not(None), Booking.pickup_longitude.is_not(None), ~Booking.id.in_(declined)).order_by(Booking.created_at.asc()).limit(100)).all()
    items = []
    for b in rows:
        distance = haversine_m(float(driver.latitude), float(driver.longitude), float(b.pickup_latitude), float(b.pickup_longitude))
        if distance <= 25000:
            items.append({"booking_id": str(b.id), "pickup": b.pickup, "drop": b.drop_location, "fare_total": str(b.fare_total), "pickup_distance_m": distance, "vehicle_category": b.vehicle_category, "cargo_type": b.cargo_type, "weight_kg": str(b.weight_kg) if b.weight_kg is not None else None})
    items.sort(key=lambda x: x["pickup_distance_m"])
    return {"items": items[:20], "matching": "nearest_eligible_driver_within_25km"}


def haversine_m(lat1, lon1, lat2, lon2):
    radius = 6371000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2-lat1), math.radians(lon2-lon1)
    a = math.sin(dp/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
    return int(2 * radius * math.asin(math.sqrt(a)))

@app.post("/v1/driver/bookings/{booking_id}/accept")
def accept_booking(booking_id: uuid.UUID, user=Depends(require_roles("driver")),
                  db: Session = Depends(get_db)):
    driver = db.scalar(select(Driver).where(Driver.user_id == user["id"]).with_for_update())
    if driver is None or not driver.approved or not driver.online:
        raise HTTPException(403, "Approved online driver session required")
    if driver.latitude is None or driver.longitude is None or driver.location_updated_at is None or driver.location_updated_at < utcnow() - timedelta(minutes=3):
        raise HTTPException(409, "Fresh GPS location is required to accept a booking")
    booking = db.scalar(select(Booking).where(Booking.id == booking_id).with_for_update())
    if booking is None:
        raise HTTPException(404, "Booking not found")
    if booking.status != "requested" or booking.driver_id is not None:
        raise HTTPException(409, "Booking is no longer available")
    if booking.vehicle_category != driver.vehicle_category or not driver.available:
        raise HTTPException(409, "Driver is not eligible for this booking")
    booking.driver_id = user["id"]
    booking.status = "accepted"
    booking.updated_at = utcnow()
    driver.available = False
    audit(db, user["id"], "booking.accepted", "booking", booking.id)
    db.commit()
    return {"booking_id": str(booking.id), "status": booking.status}


@app.post("/v1/driver/bookings/{booking_id}/status")
def update_trip_status(booking_id: uuid.UUID, data: TripStatusIn,
                       user=Depends(require_roles("driver")), db: Session = Depends(get_db)):
    booking = db.scalar(select(Booking).where(Booking.id == booking_id).with_for_update())
    if booking is None or booking.driver_id != user["id"]:
        raise HTTPException(404, "Assigned booking not found")
    allowed = {"accepted": "arriving", "arriving": "started", "started": "completed"}
    if allowed.get(booking.status) != data.status:
        raise HTTPException(409, "Invalid booking status transition")
    old = booking.status
    booking.status = data.status
    booking.updated_at = utcnow()
    if data.status == "completed":
        driver = db.get(Driver, user["id"])
        driver.available = True
    audit(db, user["id"], "booking.status_changed", "booking", booking.id,
          {"from": old, "to": data.status})
    db.commit()
    return {"booking_id": str(booking.id), "status": booking.status}


@app.post("/v1/owner/partners/{application_id}/decision")
def owner_partner_decision(application_id: uuid.UUID, approved: bool,
                           owner=Depends(require_owner), db: Session = Depends(get_db)):
    application = db.scalar(select(PartnerApplication).where(
        PartnerApplication.id == application_id).with_for_update())
    if application is None:
        raise HTTPException(404, "Application not found")
    if application.status != "pending":
        raise HTTPException(409, "Application already decided")
    application.status = "approved" if approved else "rejected"
    application.decided_at = utcnow()
    application.decided_by = owner["id"]
    audit(db, owner["id"], "partner.application_decided", "partner_application",
          application.id, {"approved": approved})
    db.commit()
    return {"application_id": str(application.id), "status": application.status,
            "partner_active": False, "note": "Driver activation requires a separate verified KYC and vehicle provisioning step."}


@app.post("/v1/owner/partners/{application_id}/kyc")
def owner_partner_kyc(application_id: uuid.UUID, data: PartnerKycIn, owner=Depends(require_owner), db: Session = Depends(get_db)):
    application = db.scalar(select(PartnerApplication).where(PartnerApplication.id == application_id).with_for_update())
    if application is None or application.status != "approved":
        raise HTTPException(404, "Approved partner application not found")
    application.kyc_status = data.kyc_status
    audit(db, owner["id"], "partner.kyc_reviewed", "partner_application", application.id, {"kyc_status": data.kyc_status})
    db.commit()
    return {"application_id": str(application.id), "kyc_status": application.kyc_status}


@app.post("/v1/owner/partners/{application_id}/activate-driver")
def owner_activate_driver(application_id: uuid.UUID, owner=Depends(require_owner), db: Session = Depends(get_db)):
    application = db.scalar(select(PartnerApplication).where(PartnerApplication.id == application_id).with_for_update())
    if application is None or application.status != "approved" or application.kyc_status != "verified":
        raise HTTPException(409, "Partner approval and verified KYC are required before activation")
    existing = db.get(Driver, application.user_id)
    if existing:
        raise HTTPException(409, "Driver account is already provisioned")
    driver = Driver(user_id=application.user_id, vehicle_category=application.vehicle_category,
                    vehicle_registration=application.vehicle_registration, approved=True, online=False, available=True)
    profile = db.get(UserProfile, application.user_id)
    if profile is None or not profile.active:
        raise HTTPException(409, "Active user profile is required")
    profile.role = "driver"
    db.add(driver)
    audit(db, owner["id"], "partner.driver_activated", "partner_application", application.id)
    db.commit()
    return {"application_id": str(application.id), "driver_active": True, "role": "driver"}

@app.get("/v1/owner/fare-rules")
def list_fare_rules(owner=Depends(require_owner), db: Session = Depends(get_db)):
    rules = db.scalars(select(FareRule).order_by(FareRule.vehicle_category)).all()
    return {"items": [{
        "vehicle_category": rule.vehicle_category,
        "base_fare": str(rule.base_fare),
        "per_km": str(rule.per_km),
        "minimum_fare": str(rule.minimum_fare),
        "waiting_per_minute": str(rule.waiting_per_minute),
        "commission_percent": str(rule.commission_percent),
        "enabled": rule.enabled,
        "updated_at": rule.updated_at.isoformat() if rule.updated_at else None,
    } for rule in rules]}


@app.post("/v1/owner/fare-rules")
def upsert_fare_rule(data: FareRuleIn, owner=Depends(require_owner), db: Session = Depends(get_db)):
    rule = db.scalar(select(FareRule).where(FareRule.vehicle_category == data.vehicle_category))
    if rule is None:
        rule = FareRule(id=uuid.uuid4(), vehicle_category=data.vehicle_category)
        db.add(rule)
    rule.base_fare = data.base_fare
    rule.per_km = data.per_km
    rule.waiting_per_minute = data.waiting_per_minute
    rule.minimum_fare = data.minimum_fare
    rule.commission_percent = data.commission_percent
    rule.enabled = True
    rule.updated_at = utcnow()
    audit(db, owner["id"], "fare_rule.updated", "fare_rule", rule.id,
          {"vehicle_category": data.vehicle_category})
    db.commit()
    return {"vehicle_category": rule.vehicle_category, "enabled": rule.enabled}


@app.post("/v1/owner/users/{user_id}/suspend")
def suspend_user(user_id: uuid.UUID, owner=Depends(require_owner), db: Session = Depends(get_db)):
    if user_id == owner["id"]:
        raise HTTPException(409, "Owner cannot suspend their own account")
    from models import UserProfile
    profile = db.get(UserProfile, user_id)
    if profile is None:
        raise HTTPException(404, "User not found")
    profile.active = False
    audit(db, owner["id"], "user.suspended", "user_profile", user_id)
    db.commit()
    return {"user_id": str(user_id), "active": False}



@app.post("/v1/driver/bookings/{booking_id}/reject")
def reject_booking(booking_id: uuid.UUID, user=Depends(require_roles("driver")),
                   db: Session = Depends(get_db)):
    driver = db.get(Driver, user["id"])
    if driver is None or not driver.approved or not driver.online:
        raise HTTPException(403, "Approved online driver session required")
    booking = db.get(Booking, booking_id)
    if booking is None or booking.status != "requested" or booking.vehicle_category != driver.vehicle_category:
        raise HTTPException(404, "Available booking not found")
    existing = db.scalar(select(DriverBookingDecline).where(
        DriverBookingDecline.driver_id == user["id"],
        DriverBookingDecline.booking_id == booking_id))
    if existing is None:
        db.add(DriverBookingDecline(driver_id=user["id"], booking_id=booking_id))
        audit(db, user["id"], "booking.rejected_by_driver", "booking", booking_id)
        db.commit()
    return {"booking_id": str(booking_id), "status": "rejected_by_driver"}


@app.post("/v1/bookings/{booking_id}/cancel")
def cancel_booking(booking_id: uuid.UUID, user=Depends(require_roles("customer")),
                   db: Session = Depends(get_db)):
    booking = db.scalar(select(Booking).where(Booking.id == booking_id).with_for_update())
    if booking is None or booking.customer_id != user["id"]:
        raise HTTPException(404, "Booking not found")
    if booking.status != "requested":
        raise HTTPException(409, "Only unaccepted bookings can be cancelled online")
    booking.status = "cancelled"
    booking.updated_at = utcnow()
    audit(db, user["id"], "booking.cancelled_by_customer", "booking", booking.id)
    db.commit()
    return {"booking_id": str(booking.id), "status": booking.status}


@app.get("/v1/owner/partner-applications")
def owner_partner_applications(owner=Depends(require_owner), db: Session = Depends(get_db)):
    rows = db.scalars(select(PartnerApplication).order_by(
        PartnerApplication.created_at.desc()).limit(500)).all()
    return {"items": [{"application_id": str(x.id), "user_id": str(x.user_id),
                       "partner_type": x.partner_type, "legal_name": x.legal_name,
                       "vehicle_category": x.vehicle_category,
                       "vehicle_registration": x.vehicle_registration,
                       "status": x.status, "kyc_status": x.kyc_status}
                      for x in rows]}


@app.get("/v1/owner/bookings")
def owner_bookings(owner=Depends(require_owner), db: Session = Depends(get_db)):
    rows = db.scalars(select(Booking).order_by(Booking.created_at.desc()).limit(500)).all()
    return {"items": [{"booking_id": str(x.id), "customer_id": str(x.customer_id),
                       "driver_id": str(x.driver_id) if x.driver_id else None,
                       "status": x.status, "pickup": x.pickup,
                       "drop": x.drop_location, "fare_total": str(x.fare_total)}
                      for x in rows]}


@app.get("/v1/owner/audit-events")
def owner_audit_events(owner=Depends(require_owner), db: Session = Depends(get_db)):
    rows = db.scalars(select(AuditEvent).order_by(AuditEvent.created_at.desc()).limit(500)).all()
    return {"items": [{"event_id": str(x.id), "actor_id": str(x.actor_id) if x.actor_id else None,
                       "action": x.action, "entity_type": x.entity_type,
                       "entity_id": x.entity_id, "details": x.details,
                       "created_at": x.created_at.isoformat()} for x in rows]}


@app.post("/v1/support", status_code=201)
def create_support_ticket(data: SupportIn, user=Depends(current_user), db: Session = Depends(get_db)):
    ticket = SupportTicket(id=uuid.uuid4(), user_id=user["id"], subject=data.subject, message=data.message)
    db.add(ticket)
    audit(db, user["id"], "support.ticket_created", "support_ticket", ticket.id)
    db.commit()
    return {"ticket_id": str(ticket.id), "status": ticket.status}


@app.get("/v1/support/me")
def my_support_tickets(user=Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(SupportTicket).where(SupportTicket.user_id == user["id"])
                      .order_by(SupportTicket.created_at.desc()).limit(100)).all()
    return {"items": [{"ticket_id": str(x.id), "subject": x.subject,
                       "status": x.status, "created_at": x.created_at.isoformat()}
                      for x in rows]}


@app.get("/v1/owner/support")
def owner_support_tickets(owner=Depends(require_owner), db: Session = Depends(get_db)):
    rows = db.scalars(select(SupportTicket).order_by(SupportTicket.created_at.desc()).limit(500)).all()
    return {"items": [{"ticket_id": str(x.id), "user_id": str(x.user_id),
                       "subject": x.subject, "message": x.message, "status": x.status}
                      for x in rows]}


@app.get("/v1/owner/users")
def owner_users(owner=Depends(require_owner), db: Session = Depends(get_db)):
    rows = db.scalars(select(UserProfile).order_by(UserProfile.created_at.desc()).limit(500)).all()
    return {"items": [{"user_id": str(x.id), "phone": x.phone, "display_name": x.display_name,
                       "role": x.role, "active": x.active} for x in rows]}


@app.post("/v1/owner/users/{user_id}/role")
def owner_set_user_role(user_id: uuid.UUID, data: UserRoleIn,
                        owner=Depends(require_owner), db: Session = Depends(get_db)):
    if user_id == owner["id"]:
        raise HTTPException(409, "Owner cannot change their own role")
    profile = db.scalar(select(UserProfile).where(UserProfile.id == user_id).with_for_update())
    if profile is None:
        raise HTTPException(404, "User not found")
    if profile.role in ("owner", "driver"):
        raise HTTPException(409, "Privileged role changes require a separate verified provisioning process")
    previous = profile.role
    profile.role = data.role
    audit(db, owner["id"], "user.role_changed", "user_profile", user_id,
          {"from": previous, "to": data.role})
    db.commit()
    return {"user_id": str(user_id), "role": profile.role}
