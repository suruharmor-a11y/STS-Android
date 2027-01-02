import os
import uuid
import unittest
from decimal import Decimal
from unittest.mock import patch

from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import delete

import prod_app
from database import SessionLocal, engine
from models import Base, Booking, Driver, FareQuote, FareRule, UserProfile
from security import current_user, require_owner


class ProductionApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if engine.dialect.name != "postgresql":
            raise unittest.SkipTest("Production integration suite requires PostgreSQL")
        Base.metadata.drop_all(bind=engine)
        Base.metadata.create_all(bind=engine)

    def setUp(self):
        Base.metadata.drop_all(bind=engine)
        Base.metadata.create_all(bind=engine)
        self.db = SessionLocal()
        self.customer_id = uuid.uuid4()
        self.other_id = uuid.uuid4()
        self.driver_id = uuid.uuid4()
        self.owner_id = uuid.uuid4()
        self.customer = UserProfile(id=self.customer_id, phone="+919876543210", role="customer")
        self.other = UserProfile(id=self.other_id, phone="+919876543211", role="customer")
        self.driver_profile = UserProfile(id=self.driver_id, phone="+919876543212", role="driver")
        self.owner_profile = UserProfile(id=self.owner_id, phone="+919876543213", role="owner")
        self.db.add_all([self.customer, self.other, self.driver_profile, self.owner_profile])
        self.db.commit()
        self.user = {"id": self.customer_id, "profile": self.customer, "claims": {"aal": "aal1"}}
        prod_app.app.dependency_overrides[current_user] = lambda: self.user
        self.client = TestClient(prod_app.app)

    def tearDown(self):
        self.client.close()
        prod_app.app.dependency_overrides.clear()
        self.db.close()

    def test_liveness_and_database_readiness(self):
        self.assertEqual(self.client.get("/health/live").status_code, 200)
        self.assertIn(self.client.get("/health/ready").status_code, (200, 503))

    def test_otp_provider_missing_fails_closed(self):
        with patch.dict(os.environ, {"SUPABASE_URL": "", "SUPABASE_PUBLISHABLE_KEY": ""}):
            response = self.client.post("/v1/auth/otp/request",
                                        json={"phone": "+919876543210"})
        self.assertEqual(response.status_code, 503)

    def test_fare_quote_uses_server_route_and_database_tariff(self):
        self.db.add(FareRule(vehicle_category="pickup", base_fare=Decimal("80"),
                             per_km=Decimal("13"), minimum_fare=Decimal("100"),
                             waiting_per_minute=Decimal("0"), commission_percent=Decimal("10")))
        self.db.commit()
        with patch.object(prod_app, "route_distance_m", return_value=10000):
            response = self.client.post("/v1/fare-quotes", json={
                "pickup": "Udaipur", "drop": "Salumbar", "vehicle_category": "pickup",
                "cargo_type": "अनाज", "weight_kg": "450",
                "pickup_latitude": 24.5854, "pickup_longitude": 73.7125})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["distance_m"], 10000)
        self.assertEqual(response.json()["fare_total"], "210.00")
        quote = self.db.query(FareQuote).filter_by(id=uuid.UUID(response.json()["quote_id"])).one()
        self.assertEqual(quote.cargo_type, "अनाज")
        self.assertEqual(quote.weight_kg, Decimal("450"))
        self.assertEqual(float(quote.pickup_latitude), 24.5854)
        self.assertEqual(float(quote.pickup_longitude), 73.7125)

    def test_booking_idempotency_and_quote_replay_protection(self):
        quote = FareQuote(customer_id=self.customer_id, pickup="Udaipur",
                          drop_location="Salumbar", vehicle_category="pickup",
                          distance_m=10000, fare_total=Decimal("210"),
                          expires_at=prod_app.utcnow() + prod_app.timedelta(minutes=5))
        self.db.add(quote)
        self.db.commit()
        body = {"quote_id": str(quote.id), "idempotency_key": "stable-client-key-0001"}
        first = self.client.post("/v1/bookings", json=body)
        retry = self.client.post("/v1/bookings", json=body)
        self.assertEqual(first.status_code, 201)
        self.assertEqual(retry.status_code, 201)
        self.assertTrue(retry.json()["duplicate"])
        replay = self.client.post("/v1/bookings", json={
            "quote_id": str(quote.id), "idempotency_key": "different-client-key-0002"})
        self.assertEqual(replay.status_code, 409)

    def test_customer_cannot_read_another_customers_booking(self):
        quote = FareQuote(customer_id=self.other_id, pickup="A", drop_location="B",
                          vehicle_category="pickup", distance_m=1000, fare_total=Decimal("100"),
                          expires_at=prod_app.utcnow() + prod_app.timedelta(minutes=5))
        self.db.add(quote)
        self.db.flush()
        booking = Booking(customer_id=self.other_id, quote_id=quote.id,
                          idempotency_key="other-customer-key-001", status="requested",
                          pickup="A", drop_location="B", vehicle_category="pickup",
                          distance_m=1000, fare_total=Decimal("100"))
        self.db.add(booking)
        self.db.commit()
        response = self.client.get("/v1/bookings/" + str(booking.id))
        self.assertEqual(response.status_code, 404)

    def test_customer_cannot_access_owner_api(self):
        response = self.client.get("/v1/owner/bookings")
        self.assertEqual(response.status_code, 403)

    def test_customer_can_create_private_support_ticket(self):
        response = self.client.post("/v1/support", json={
            "subject": "Booking help", "message": "Please contact me about this trip"})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["status"], "open")
        history = self.client.get("/v1/support/me")
        self.assertEqual(history.status_code, 200)
        self.assertEqual(history.json()["items"][0]["ticket_id"], response.json()["ticket_id"])

    def test_owner_requires_configured_identity_and_aal2(self):
        owner_user = {"id": self.owner_id, "profile": self.owner_profile,
                      "claims": {"aal": "aal1"}}
        with patch.dict(os.environ, {"STS_OWNER_USER_ID": str(self.owner_id)}):
            with self.assertRaises(prod_app.HTTPException) as err:
                require_owner(owner_user)
            self.assertEqual(err.exception.status_code, 403)
            owner_user["claims"]["aal"] = "aal2"
            self.assertEqual(require_owner(owner_user), owner_user)

    def test_owner_can_assign_staff_but_not_driver_role(self):
        owner_user = {"id": self.owner_id, "profile": self.owner_profile,
                      "claims": {"aal": "aal2"}}
        result = prod_app.owner_set_user_role(
            self.customer_id, prod_app.UserRoleIn(role="staff"),
            owner=owner_user, db=self.db)
        self.assertEqual(result["role"], "staff")
        with self.assertRaises(ValidationError):
            prod_app.UserRoleIn(role="driver")

    def test_driver_must_be_approved_and_online_to_dispatch(self):
        self.user = {"id": self.driver_id, "profile": self.driver_profile, "claims": {"aal": "aal1"}}
        self.db.add(Driver(user_id=self.driver_id, vehicle_category="pickup",
                           vehicle_registration="RJ27AB1234", approved=False,
                           online=True, available=True))
        self.db.commit()
        response = self.client.get("/v1/driver/dispatch")
        self.assertEqual(response.status_code, 403)

    def test_haversine_distance_is_accurate_for_nearby_pickup(self):
        distance = prod_app.haversine_m(24.5854, 73.7125, 24.5954, 73.7125)
        self.assertGreater(distance, 1000)
        self.assertLess(distance, 1200)

    def test_driver_dispatch_returns_only_nearby_matching_cargo(self):
        self.db.add(Driver(user_id=self.driver_id, vehicle_category="pickup",
                           vehicle_registration="RJ27AB1234", approved=True,
                           online=True, available=True, latitude=Decimal("24.5854"),
                           longitude=Decimal("73.7125"), location_updated_at=prod_app.utcnow()))
        quote = FareQuote(customer_id=self.customer_id, pickup="Udaipur pickup",
                          drop_location="Salumbar", vehicle_category="pickup",
                          distance_m=12000, fare_total=Decimal("350"),
                          pickup_latitude=Decimal("24.5900"), pickup_longitude=Decimal("73.7125"),
                          expires_at=prod_app.utcnow() + prod_app.timedelta(minutes=5))
        self.db.add(quote)
        self.db.flush()
        booking = Booking(customer_id=self.customer_id, quote_id=quote.id,
                          idempotency_key="cargo-dispatch-key-0001", status="requested",
                          pickup="Udaipur pickup", drop_location="Salumbar",
                          vehicle_category="pickup", distance_m=12000, fare_total=Decimal("350"),
                          pickup_latitude=Decimal("24.5900"), pickup_longitude=Decimal("73.7125"),
                          cargo_type="Furniture", weight_kg=Decimal("250"))
        self.db.add(booking)
        self.db.commit()
        driver_user = {"id": self.driver_id, "profile": self.driver_profile, "claims": {"aal": "aal1"}}
        result = prod_app.driver_dispatch(user=driver_user, db=self.db)
        self.assertEqual(len(result["items"]), 1)
        self.assertEqual(result["items"][0]["cargo_type"], "Furniture")
        self.assertLess(result["items"][0]["pickup_distance_m"], 1000)

    def test_owner_can_list_fare_rules_and_customer_cannot(self):
        self.db.add(FareRule(vehicle_category="pickup", base_fare=Decimal("80"),
                             per_km=Decimal("13"), minimum_fare=Decimal("100"),
                             waiting_per_minute=Decimal("2"), commission_percent=Decimal("10"),
                             enabled=True))
        self.db.commit()
        owner_user = {"id": self.owner_id, "profile": self.owner_profile,
                      "claims": {"aal": "aal2"}}
        prod_app.app.dependency_overrides[current_user] = lambda: owner_user
        owner_client = TestClient(prod_app.app)
        try:
            with patch.dict(os.environ, {"STS_OWNER_USER_ID": str(self.owner_id)}):
                response = owner_client.get("/v1/owner/fare-rules")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["items"][0]["vehicle_category"], "pickup")
            self.assertEqual(response.json()["items"][0]["base_fare"], "80.00")
        finally:
            owner_client.close()
            prod_app.app.dependency_overrides[current_user] = lambda: self.user
        self.assertEqual(self.client.get("/v1/owner/fare-rules").status_code, 403)


if __name__ == "__main__":
    unittest.main()
