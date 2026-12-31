import contextlib
import io
import unittest
from datetime import datetime, timedelta, timezone

from blocklists.__main__ import main, may_publish, old_releases

BRISBANE = timezone(timedelta(hours=10))


class PublishingHours(unittest.TestCase):
    def test_weekdays(self):
        for hour, minute, allowed in ((5, 59, True), (6, 0, False), (12, 0, False), (19, 59, False), (20, 0, True)):
            when = datetime(2027, 1, 4, hour, minute, tzinfo=BRISBANE)  # a Monday
            self.assertEqual(may_publish(when.astimezone(timezone.utc)), allowed, when)

    def test_weekend(self):
        self.assertTrue(may_publish(datetime(2027, 1, 2, 12, tzinfo=BRISBANE)))
        self.assertTrue(may_publish(datetime(2027, 1, 3, 12, tzinfo=BRISBANE)))

    def test_day_is_counted_in_brisbane(self):
        # 20:30 on Sunday in London is already Monday 6:30 in Brisbane.
        self.assertFalse(may_publish(datetime(2027, 1, 3, 20, 30, tzinfo=timezone.utc)))

    def test_daily_run_lands_inside_the_window(self):
        for day in range(1, 8):
            start = datetime(2027, 1, day, 13, 37, tzinfo=timezone.utc)
            self.assertTrue(may_publish(start))
            self.assertTrue(may_publish(start + timedelta(hours=6)))  # even if GitHub is hours late


class OldReleases(unittest.TestCase):
    def test_keeps_the_newest_and_never_touches_other_tags(self):
        ours = [f"lists-2027010{day}1337" for day in range(1, 6)]
        others = ["v1.0", "lists-test", "lists-20270101133", "app-202701011337", "lists-2027010x1337"]
        self.assertEqual(old_releases(others + ours, 3), [ours[1], ours[0]])
        self.assertEqual(old_releases(ours, 30), [])


class Check(unittest.TestCase):
    def test_this_project_is_valid(self):
        with contextlib.redirect_stdout(io.StringIO()) as said:
            main(["check"])
        self.assertIn("Good.", said.getvalue())
