"""Add driver GPS coordinates for live cargo tracking."""
from alembic import op
import sqlalchemy as sa

revision = "0002_driver_gps_location"
down_revision = "0001_prod_marketplace"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("drivers", sa.Column("latitude", sa.Numeric(10, 7), nullable=True))
    op.add_column("drivers", sa.Column("longitude", sa.Numeric(10, 7), nullable=True))
    op.add_column("drivers", sa.Column("location_updated_at", sa.DateTime(timezone=True), nullable=True))
    op.create_index("ix_drivers_location_updated_at", "drivers", ["location_updated_at"])


def downgrade():
    op.drop_index("ix_drivers_location_updated_at", table_name="drivers")
    op.drop_column("drivers", "location_updated_at")
    op.drop_column("drivers", "longitude")
    op.drop_column("drivers", "latitude")
