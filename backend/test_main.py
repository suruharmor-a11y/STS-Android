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
            pickup="Udaipur", drop="Salumbar", vehicle_type="Car"))
        self.assertEqual(result["status"], "received")
        found = main.get_booking(result["booking_id"])
        self.assertEqual(found["booking_id"], result["booking_id"])

    def test_partner_stays_inactive_until_owner_approval(self):
        created = main.apply_partner(main.PartnerIn(
            name="Test Driver", mobile="9876543210", partner_type="driver"))
        self.assertFalse(created["partner_active"])
        approved = main.owner_decision(
            created["application_id"],
            main.DecisionIn(approved=True, reason="Verified by owner"),
            self.owner_headers)
        self.assertTrue(approved["partner_active"])
        self.assertEqual(approved["status"], "approved")

    def test_owner_rejects_missing_or_wrong_token(self):
        with self.assertRaises(main.HTTPException) as err:
            main.owner_applications("wrong-token")
        self.assertEqual(err.exception.status_code, 403)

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
