import unittest
from datetime import datetime, timedelta

from quotagate.windows import FIVE_HOURS, ONE_WEEK, anchored_windows, rolling_windows, window_containing


class RollingWindowTests(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(rolling_windows([], FIVE_HOURS), [])

    def test_single_call_opens_one_window(self):
        t = datetime(2026, 12, 18, 9, 0)
        windows = rolling_windows([t], FIVE_HOURS)
        self.assertEqual(len(windows), 1)
        self.assertEqual(windows[0].start, t)
        self.assertEqual(windows[0].end, t + FIVE_HOURS)

    def test_calls_inside_one_window_stay_together(self):
        t = datetime(2026, 12, 18, 9, 0)
        stamps = [t, t + timedelta(hours=1), t + timedelta(hours=4, minutes=59)]
        self.assertEqual(len(rolling_windows(stamps, FIVE_HOURS)), 1)

    def test_next_window_opens_at_first_call_after_close(self):
        t = datetime(2026, 12, 18, 9, 0)
        stamps = [t, t + timedelta(hours=5, minutes=30)]
        windows = rolling_windows(stamps, FIVE_HOURS)
        self.assertEqual(len(windows), 2)
        self.assertEqual(windows[1].start, t + timedelta(hours=5, minutes=30))

    def test_idle_time_inside_a_window_still_burns_it(self):
        t = datetime(2026, 12, 18, 9, 0)
        stamps = [t, t + timedelta(hours=4, minutes=59), t + timedelta(hours=5, minutes=1)]
        windows = rolling_windows(stamps, FIVE_HOURS)
        self.assertEqual(len(windows), 2)
        self.assertIn(stamps[1], [s for s in stamps if windows[0].contains(s)])

    def test_unsorted_input_is_sorted(self):
        a = datetime(2026, 12, 18, 9, 0)
        b = a + timedelta(hours=6)
        self.assertEqual(rolling_windows([b, a], FIVE_HOURS)[0].start, a)

    def test_window_containing(self):
        t = datetime(2026, 12, 18, 9, 0)
        stamps = [t, t + timedelta(hours=6)]
        window = window_containing(stamps, t + timedelta(hours=6, minutes=1), FIVE_HOURS)
        self.assertEqual(window.start, t + timedelta(hours=6))


class AnchoredWindowTests(unittest.TestCase):
    def test_weekly_boundary(self):
        anchor = datetime(2026, 12, 17, 11, 0)
        stamps = [anchor + timedelta(hours=1), anchor + timedelta(days=6, hours=23)]
        windows = anchored_windows(stamps, ONE_WEEK, anchor)
        self.assertEqual(len(windows), 1)
        self.assertEqual(windows[0].start, anchor)

    def test_crossing_the_boundary_makes_a_new_window(self):
        anchor = datetime(2026, 12, 17, 11, 0)
        stamps = [anchor + timedelta(hours=1), anchor + timedelta(days=7, hours=1)]
        windows = anchored_windows(stamps, ONE_WEEK, anchor)
        self.assertEqual(len(windows), 2)


if __name__ == "__main__":
    unittest.main()
