import unittest
from datetime import datetime

from app.reminder_parser import deterministic_parse
from app.reminder_store import (
    load_reminders,
    add_reminder,
    update_reminder,
    delete_reminder,
    get_due_reminders
)

class TestReminderSystem(unittest.TestCase):
    def test_deterministic_parser(self):
        """Verifies that reminder_parser processes weekly, daily, and one-time tasks deterministically offline."""
        # 1. Weekly sunday reminder
        p1 = deterministic_parse("Remind me to take Vitamin D every Sunday at 9 AM")
        self.assertEqual(p1["title"], "take Vitamin D")
        self.assertEqual(p1["type"], "weekly")
        self.assertEqual(p1["time"], "09:00")
        self.assertEqual(p1["day"], "Sunday")

        # 2. Daily reminder
        p2 = deterministic_parse("Remind me daily at 8:30 AM to take medicine")
        self.assertEqual(p2["title"], "take medicine")
        self.assertEqual(p2["type"], "daily")
        self.assertEqual(p2["time"], "08:30")
        self.assertIsNone(p2["day"])

        # 3. Tomorrow relative one-time reminder
        p3 = deterministic_parse("Remind me tomorrow at 5 PM to do coding")
        self.assertEqual(p3["title"], "do coding")
        self.assertEqual(p3["type"], "one-time")
        self.assertEqual(p3["time"], "17:00")
        self.assertEqual(p3["day"], "tomorrow")

        # 4. Specific date one-time reminder
        p4 = deterministic_parse("Remind me to submit the capstone on July 6")
        self.assertEqual(p4["title"], "submit the capstone")
        self.assertEqual(p4["type"], "one-time")
        self.assertEqual(p4["time"], "12:00")  # Default
        self.assertEqual(p4["day"], "July 6")

    def test_reminder_store_crud(self):
        """Verifies CRUD operations on data/reminders.json database."""
        rem = add_reminder("Take Vitamin D", "weekly", "09:00", "Sunday")
        self.assertIsNotNone(rem["id"])
        self.assertEqual(rem["title"], "Take Vitamin D")
        
        # Load and verify
        rems = load_reminders()
        self.assertEqual(len(rems), 1)
        self.assertEqual(rems[0]["id"], rem["id"])
        
        # Update
        updated = update_reminder(rem["id"], {"status": "completed"})
        self.assertIsNotNone(updated["done_for"])  # a weekly one is done for this week, not for good
        
        # Delete
        success = delete_reminder(rem["id"])
        self.assertTrue(success)
        self.assertEqual(len(load_reminders()), 0)

    def test_get_due_reminders_detection(self):
        """Verifies that get_due_reminders matches active tasks at system time and ignores completed ones."""
        made = datetime(2026, 6, 20, 7, 0)
        # 1. Add daily reminder
        rem_daily = add_reminder("Daily check", "daily", "08:00", now=made)
        # 2. Add weekly Sunday reminder
        rem_weekly = add_reminder("Weekly call", "weekly", "09:00", "Sunday", now=made)
        # 3. Add one-time completed reminder
        rem_completed = add_reminder("Done task", "one-time", "08:00", now=made)
        update_reminder(rem_completed["id"], {"status": "completed"})

        # Check daily at 08:00 AM on Sunday
        dt_sunday_8am = datetime(2026, 6, 21, 8, 0) # June 21, 2026 is Sunday
        due_list = get_due_reminders(dt_sunday_8am)
        # Should match daily, ignore weekly (wrong time), ignore completed (done)
        self.assertEqual(len(due_list), 1)
        self.assertEqual(due_list[0]["id"], rem_daily["id"])

        # Check weekly at 09:00 AM on Sunday
        dt_sunday_9am = datetime(2026, 6, 21, 9, 0)
        update_reminder(rem_daily["id"], {"status": "completed"}, now=dt_sunday_8am)
        due_list = get_due_reminders(dt_sunday_9am)
        self.assertEqual(len(due_list), 1)
        self.assertEqual(due_list[0]["id"], rem_weekly["id"])

        # Check the weekly one two days later (wrong day of week); the daily one is back
        due_list = get_due_reminders(datetime(2026, 6, 23, 9, 1))
        self.assertEqual([r["id"] for r in due_list], [rem_daily["id"]])
