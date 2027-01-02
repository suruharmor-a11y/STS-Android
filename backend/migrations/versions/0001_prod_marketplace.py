"""Initial production transport marketplace schema."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0001_prod_marketplace"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "user_profiles",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("phone", sa.String(20), nullable=False),
        sa.Column("display_name", sa.String(100), nullable=False, server_default=""),
        sa.Column("role", sa.String(20), nullable=False, server_default="customer"),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_user_profiles_phone", "user_profiles", ["phone"], unique=True)
    op.create_index("ix_user_profiles_role", "user_profiles", ["role"])

    op.create_table(
        "partner_applications",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("user_profiles.id"), nullable=False),
        sa.Column("partner_type", sa.String(24), nullable=False),
        sa.Column("legal_name", sa.String(120), nullable=False),
        sa.Column("vehicle_category", sa.String(40), nullable=False),
        sa.Column("vehicle_registration", sa.String(30), nullable=False, unique=True),
        sa.Column("status", sa.String(24), nullable=False, server_default="pending"),
        sa.Column("kyc_status", sa.String(24), nullable=False, server_default="not_submitted"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("decided_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("user_profiles.id"), nullable=True),
    )
    op.create_index("ix_partner_applications_user_id", "partner_applications", ["user_id"])
    op.create_index("ix_partner_applications_status", "partner_applications", ["status"])

    op.create_table(
        "drivers",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("user_profiles.id"), primary_key=True),
        sa.Column("vehicle_category", sa.String(40), nullable=False),
        sa.Column("vehicle_registration", sa.String(30), nullable=False, unique=True),
        sa.Column("approved", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("online", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("available", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_drivers_approved", "drivers", ["approved"])
    op.create_index("ix_drivers_online", "drivers", ["online"])

    op.create_table(
        "fare_rules",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("vehicle_category", sa.String(40), nullable=False, unique=True),
        sa.Column("base_fare", sa.Numeric(10, 2), nullable=False),
        sa.Column("per_km", sa.Numeric(10, 2), nullable=False),
        sa.Column("waiting_per_minute", sa.Numeric(10, 2), nullable=False, server_default="0"),
        sa.Column("minimum_fare", sa.Numeric(10, 2), nullable=False, server_default="0"),
        sa.Column("commission_percent", sa.Numeric(5, 2), nullable=False, server_default="0"),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )

    op.create_table(
        "fare_quotes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("customer_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("user_profiles.id"), nullable=False),
        sa.Column("pickup", sa.String(240), nullable=False),
        sa.Column("drop_location", sa.String(240), nullable=False),
        sa.Column("vehicle_category", sa.String(40), nullable=False),
        sa.Column("distance_m", sa.Integer(), nullable=False),
        sa.Column("fare_total", sa.Numeric(10, 2), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_fare_quotes_customer_id", "fare_quotes", ["customer_id"])
    op.create_index("ix_fare_quotes_expires_at", "fare_quotes", ["expires_at"])

    op.create_table(
        "bookings",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("customer_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("user_profiles.id"), nullable=False),
        sa.Column("driver_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("drivers.user_id"), nullable=True),
        sa.Column("quote_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("fare_quotes.id"), nullable=False),
        sa.Column("idempotency_key", sa.String(100), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="requested"),
        sa.Column("pickup", sa.String(240), nullable=False),
        sa.Column("drop_location", sa.String(240), nullable=False),
        sa.Column("vehicle_category", sa.String(40), nullable=False),
        sa.Column("distance_m", sa.Integer(), nullable=False),
        sa.Column("fare_total", sa.Numeric(10, 2), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("customer_id", "idempotency_key", name="uq_booking_idempotency"),
    )
    op.create_index("ix_bookings_customer_id", "bookings", ["customer_id"])
    op.create_index("ix_bookings_driver_id", "bookings", ["driver_id"])
    op.create_index("ix_bookings_status", "bookings", ["status"])

    op.create_table(
        "audit_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("actor_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("user_profiles.id"), nullable=True),
        sa.Column("action", sa.String(80), nullable=False),
        sa.Column("entity_type", sa.String(40), nullable=False),
        sa.Column("entity_id", sa.String(80), nullable=False),
        sa.Column("details", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_audit_events_actor_id", "audit_events", ["actor_id"])
    op.create_index("ix_audit_events_created_at", "audit_events", ["created_at"])

    op.create_table(
        "support_tickets",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("user_profiles.id"), nullable=False),
        sa.Column("subject", sa.String(120), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="open"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_support_tickets_user_id", "support_tickets", ["user_id"])
    op.create_index("ix_support_tickets_status", "support_tickets", ["status"])

    op.create_table(
        "driver_booking_declines",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("driver_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("drivers.user_id"), nullable=False),
        sa.Column("booking_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("bookings.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("driver_id", "booking_id", name="uq_driver_booking_decline"),
    )
    op.create_index("ix_driver_booking_declines_driver_id", "driver_booking_declines", ["driver_id"])
    op.create_index("ix_driver_booking_declines_booking_id", "driver_booking_declines", ["booking_id"])

    for table in ("user_profiles", "partner_applications", "drivers", "fare_rules", "fare_quotes", "bookings", "audit_events", "driver_booking_declines", "support_tickets"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"DO $body$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='anon') THEN EXECUTE 'REVOKE ALL ON TABLE {table} FROM anon'; END IF; IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN EXECUTE 'REVOKE ALL ON TABLE {table} FROM authenticated'; END IF; END; $body$")


def downgrade():
    op.drop_table("driver_booking_declines")
    op.drop_table("support_tickets")
    op.drop_table("audit_events")
    op.drop_table("bookings")
    op.drop_table("fare_quotes")
    op.drop_table("fare_rules")
    op.drop_table("drivers")
    op.drop_table("partner_applications")
    op.drop_table("user_profiles")
