"""Add pickup coordinates to cargo quotes and bookings."""
from alembic import op
import sqlalchemy as sa

revision = "0003_booking_pickup_coordinates"
down_revision = "0002_driver_gps_location"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("fare_quotes", sa.Column("pickup_latitude", sa.Numeric(10, 7), nullable=True))
    op.add_column("fare_quotes", sa.Column("pickup_longitude", sa.Numeric(10, 7), nullable=True))
    op.add_column("bookings", sa.Column("pickup_latitude", sa.Numeric(10, 7), nullable=True))
    op.add_column("bookings", sa.Column("pickup_longitude", sa.Numeric(10, 7), nullable=True))


def downgrade():
    op.drop_column("bookings", "pickup_longitude")
    op.drop_column("bookings", "pickup_latitude")
    op.drop_column("fare_quotes", "pickup_longitude")
    op.drop_column("fare_quotes", "pickup_latitude")
