"""Persist cargo type and declared weight."""
from alembic import op
import sqlalchemy as sa

revision = "0004_cargo_details"
down_revision = "0003_booking_pickup_coordinates"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("fare_quotes", sa.Column("cargo_type", sa.String(120), nullable=False, server_default="सामान"))
    op.add_column("fare_quotes", sa.Column("weight_kg", sa.Numeric(10, 2), nullable=True))
    op.add_column("bookings", sa.Column("cargo_type", sa.String(120), nullable=False, server_default="सामान"))
    op.add_column("bookings", sa.Column("weight_kg", sa.Numeric(10, 2), nullable=True))


def downgrade():
    op.drop_column("bookings", "weight_kg")
    op.drop_column("bookings", "cargo_type")
    op.drop_column("fare_quotes", "weight_kg")
    op.drop_column("fare_quotes", "cargo_type")
