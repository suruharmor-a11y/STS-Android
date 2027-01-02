import os
import uuid
import unittest
from decimal import Decimal
from unittest.mock import patch

from fastapi.testclient import TestClient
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
        self.db.add(FareRule(vehicle_category="Car", base_fare=Decimal("80"),
                             per_km=Decimal("13"), minimum_fare=Decimal("100"),
                             waiting_per_minute=Decimal("0"), commission_percent=Decimal("10")))
        self.db.commit()
        with patch.object(prod_app, "route_distance_m", return_value=10000):
            response = self.client.post("/v1/fare-quotes", json={
                "pickup": "Udaipur", "drop": "Salumbar", "vehicle_category": "Car"})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["distance_m"], 10000)
        self.assertEqual(response.json()["fare_total"], "210.00")

    def test_booking_idempotency_and_quote_replay_protection(self):
        quote = FareQuote(customer_id=self.customer_id, pickup="Udaipur",
                          drop_location="Salumbar", vehicle_category="Car",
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
                          vehicle_category="Car", distance_m=1000, fare_total=Decimal("100"),
                          expires_at=prod_app.utcnow() + prod_app.timedelta(minutes=5))
        self.db.add(quote)
        self.db.flush()
        booking = Booking(customer_id=self.other_id, quote_id=quote.id,
                          idempotency_key="other-customer-key-001", status="requested",
                          pickup="A", drop_location="B", vehicle_category="Car",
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
        with self.assertRaises(prod_app.HTTPException) as err:
            prod_app.owner_set_user_role(
                self.customer_id, prod_app.UserRoleIn(role="driver"),
                owner=owner_user, db=self.db)
        self.assertEqual(err.exception.status_code, 422)

    def test_driver_must_be_approved_and_online_to_dispatch(self):
        self.user = {"id": self.driver_id, "profile": self.driver_profile, "claims": {"aal": "aal1"}}
        self.db.add(Driver(user_id=self.driver_id, vehicle_category="Car",
                           vehicle_registration="RJ27AB1234", approved=False,
                           online=True, available=True))
        self.db.commit()
        response = self.client.get("/v1/driver/dispatch")
        self.assertEqual(response.status_code, 403)


if __name__ == "__main__":
    unittest.main()
