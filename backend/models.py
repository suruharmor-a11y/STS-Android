from datetime import datetime, timezone
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
import uuid


def utcnow():
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class UserProfile(Base):
    __tablename__ = "user_profiles"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    phone: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(100), default="")
    role: Mapped[str] = mapped_column(String(20), default="customer", index=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PartnerApplication(Base):
    __tablename__ = "partner_applications"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("user_profiles.id"), index=True)
    partner_type: Mapped[str] = mapped_column(String(24))
    legal_name: Mapped[str] = mapped_column(String(120))
    vehicle_category: Mapped[str] = mapped_column(String(40))
    vehicle_registration: Mapped[str] = mapped_column(String(30), unique=True)
    status: Mapped[str] = mapped_column(String(24), default="pending", index=True)
    kyc_status: Mapped[str] = mapped_column(String(24), default="not_submitted")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    decided_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("user_profiles.id"), nullable=True)


class Driver(Base):
    __tablename__ = "drivers"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("user_profiles.id"), primary_key=True)
    vehicle_category: Mapped[str] = mapped_column(String(40))
    vehicle_registration: Mapped[str] = mapped_column(String(30), unique=True)
    approved: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    online: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    available: Mapped[bool] = mapped_column(Boolean, default=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    latitude: Mapped[float | None] = mapped_column(Numeric(10, 7), nullable=True)
    longitude: Mapped[float | None] = mapped_column(Numeric(10, 7), nullable=True)
    location_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class FareRule(Base):
    __tablename__ = "fare_rules"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    vehicle_category: Mapped[str] = mapped_column(String(40), unique=True)
    base_fare: Mapped[float] = mapped_column(Numeric(10, 2))
    per_km: Mapped[float] = mapped_column(Numeric(10, 2))
    waiting_per_minute: Mapped[float] = mapped_column(Numeric(10, 2), default=0)
    minimum_fare: Mapped[float] = mapped_column(Numeric(10, 2), default=0)
    commission_percent: Mapped[float] = mapped_column(Numeric(5, 2), default=0)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class FareQuote(Base):
    __tablename__ = "fare_quotes"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("user_profiles.id"), index=True)
    pickup: Mapped[str] = mapped_column(String(240))
    drop_location: Mapped[str] = mapped_column(String(240))
    vehicle_category: Mapped[str] = mapped_column(String(40))
    distance_m: Mapped[int] = mapped_column(Integer)
    fare_total: Mapped[float] = mapped_column(Numeric(10, 2))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    consumed: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    pickup_latitude: Mapped[float | None] = mapped_column(Numeric(10, 7), nullable=True)
    pickup_longitude: Mapped[float | None] = mapped_column(Numeric(10, 7), nullable=True)
    cargo_type: Mapped[str] = mapped_column(String(120), default="सामान")
    weight_kg: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)


class Booking(Base):
    __tablename__ = "bookings"
    __table_args__ = (UniqueConstraint("customer_id", "idempotency_key", name="uq_booking_idempotency"),)
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("user_profiles.id"), index=True)
    driver_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("drivers.user_id"), nullable=True, index=True)
    quote_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("fare_quotes.id"))
    idempotency_key: Mapped[str] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(String(24), default="requested", index=True)
    pickup: Mapped[str] = mapped_column(String(240))
    drop_location: Mapped[str] = mapped_column(String(240))
    vehicle_category: Mapped[str] = mapped_column(String(40))
    distance_m: Mapped[int] = mapped_column(Integer)
    fare_total: Mapped[float] = mapped_column(Numeric(10, 2))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    pickup_latitude: Mapped[float | None] = mapped_column(Numeric(10, 7), nullable=True)
    pickup_longitude: Mapped[float | None] = mapped_column(Numeric(10, 7), nullable=True)
    cargo_type: Mapped[str] = mapped_column(String(120), default="सामान")
    weight_kg: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)


class AuditEvent(Base):
    __tablename__ = "audit_events"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    actor_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("user_profiles.id"), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(80))
    entity_type: Mapped[str] = mapped_column(String(40))
    entity_id: Mapped[str] = mapped_column(String(80))
    details: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

class DriverBookingDecline(Base):
    __tablename__ = "driver_booking_declines"
    __table_args__ = (UniqueConstraint("driver_id", "booking_id", name="uq_driver_booking_decline"),)
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    driver_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("drivers.user_id"), index=True)
    booking_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("bookings.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

class SupportTicket(Base):
    __tablename__ = "support_tickets"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("user_profiles.id"), index=True)
    subject: Mapped[str] = mapped_column(String(120))
    message: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(24), default="open", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
