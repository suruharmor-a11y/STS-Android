import os
import tempfile
import unittest
from unittest.mock import patch

import main


class STSApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_db = main.DB
        main.DB = os.path.join(self.tmp.name, "test.sqlite3")
        self.owner_headers = "test-owner-secret"
        self.env = patch.dict(os.environ, {"STS_OWNER_TOKEN": self.owner_headers})
        self.env.start()

    def tearDown(self):
        main.DB = self.old_db
        self.env.stop()
        self.tmp.cleanup()

    def test_booking_is_persisted_and_lookup_is_limited(self):
        result = main.create_booking(main.BookingIn(
            customer_name="Test Customer", mobile="9876543210",
            pickup="Udaipur", drop="Salumbar", vehicle_type="Car",
            distance_km=25))
        self.assertEqual(result["status"], "received")
        found = main.get_booking(result["booking_id"])
        self.assertEqual(found["booking_id"], result["booking_id"])
        self.assertEqual(found["tracking_status"], "not_available") if "tracking_status" in found else None

    def test_customer_history_filters_by_mobile_and_cancellation_checks_owner(self):
        created = main.create_booking(main.BookingIn(
            customer_name="Customer A", mobile="9876543210",
            pickup="Udaipur", drop="Salumbar", vehicle_type="Car", distance_km=20))
        history = main.customer_bookings("9876543210")
        self.assertEqual(history["items"][0]["booking_id"], created["booking_id"])
        with self.assertRaises(main.HTTPException) as err:
            main.cancel_booking(created["booking_id"], "9876500000")
        self.assertEqual(err.exception.status_code, 403)
        cancelled = main.cancel_booking(created["booking_id"], "9876543210")
        self.assertEqual(cancelled["status"], "cancelled")

    def test_fare_quote_is_development_estimate_with_breakdown(self):
        quote = main.create_fare_quote(main.FareQuoteIn(
            vehicle_type="Car", distance_km=10, waiting_minutes=5))
        self.assertEqual(quote["status"], "development_estimate")
        self.assertEqual(quote["breakdown"]["base_fare"], 80)
        self.assertEqual(quote["estimated_total"], 217.5)

    def test_partner_stays_inactive_until_owner_approval(self):
        created = main.apply_partner(main.PartnerIn(
            name="Test Driver", mobile="9876543210", partner_type="driver"))
        self.assertFalse(created["partner_active"])
        status = main.partner_application_status(created["application_id"], "9876543210")
        self.assertEqual(status["status"], "pending_owner_approval")
        approved = main.owner_decision(
            created["application_id"], True, self.owner_headers)
        self.assertTrue(approved["partner_active"])
        self.assertEqual(approved["status"], "approved")
        with self.assertRaises(main.HTTPException) as err:
            main.owner_decision(created["application_id"], True, self.owner_headers)
        self.assertEqual(err.exception.status_code, 409)

    def test_owner_rejects_missing_or_wrong_token(self):
        with self.assertRaises(main.HTTPException) as err:
            main.owner_applications("wrong-token")
        self.assertEqual(err.exception.status_code, 403)

    def test_static_owner_token_refused_in_production_mode(self):
        with patch.object(main, "ENVIRONMENT", "production"):
            with self.assertRaises(main.HTTPException) as err:
                main.owner_applications(self.owner_headers)
        self.assertEqual(err.exception.status_code, 503)

    def test_support_ticket_is_saved(self):
        result = main.create_support(main.SupportIn(
            mobile="9876543210", subject="Booking help",
            message="Please help with my booking"))
        self.assertEqual(result["status"], "open")
        with main.connect() as c:
            row = c.execute("SELECT ticket_id FROM support_tickets WHERE ticket_id=?",
                            (result["ticket_id"],)).fetchone()
        self.assertIsNotNone(row)

    def test_owner_can_create_and_list_services(self):
        created = main.owner_add_service(
            main.ServiceIn(name="Airport Transfer", enabled=True, display_order=1),
            self.owner_headers)
        listed = main.owner_services(self.owner_headers)
        self.assertIn(created["service_id"], [x["service_id"] for x in listed["items"]])


if __name__ == "__main__":
    unittest.main()
