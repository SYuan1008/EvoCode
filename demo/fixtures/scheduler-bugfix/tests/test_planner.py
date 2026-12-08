import unittest

from scheduler.planner import Interval, Planner, available_slots, merge_intervals


class MergeTests(unittest.TestCase):
    def test_overlapping_intervals_merge(self):
        self.assertEqual(merge_intervals([Interval(0, 10), Interval(5, 20)]), [Interval(0, 20)])

    def test_adjacent_intervals_merge(self):
        self.assertEqual(merge_intervals([Interval(0, 10), Interval(10, 20)]), [Interval(0, 20)])

    def test_disjoint_intervals_stay_separate(self):
        self.assertEqual(merge_intervals([Interval(0, 10), Interval(20, 30)]),
                         [Interval(0, 10), Interval(20, 30)])

    def test_invalid_interval_is_rejected(self):
        with self.assertRaises(ValueError):
            Interval(10, 10)
        with self.assertRaises(ValueError):
            Interval(10, 5)


class AvailabilityTests(unittest.TestCase):
    def test_slots_are_clipped_and_gapped(self):
        self.assertEqual(available_slots([Interval(20, 40)], 0, 60, 10),
                         [(0, 20), (40, 60)])

    def test_short_slots_are_filtered(self):
        self.assertEqual(available_slots([Interval(0, 20), Interval(45, 55)], 0, 60, 25), [(20, 45)])

    def test_minutes_must_be_positive(self):
        with self.assertRaises(ValueError):
            available_slots([], 0, 60, 0)


class PlannerCacheTests(unittest.TestCase):
    def test_add_invalidates_cache(self):
        planner = Planner()
        self.assertEqual(planner.available(0, 60, 10), [(0, 60)])
        planner.add(Interval(10, 20))
        self.assertEqual(planner.available(0, 60, 10), [(0, 10), (20, 60)])

    def test_cache_is_keyed_by_min_minutes(self):
        planner = Planner()
        planner.add(Interval(0, 20))
        planner.add(Interval(45, 50))
        self.assertEqual(planner.available(0, 60, 10), [(20, 45), (50, 60)])
        self.assertEqual(planner.available(0, 60, 25), [(20, 45)])

    def test_added_interval_is_validated(self):
        planner = Planner()
        with self.assertRaises(ValueError):
            planner.add(Interval(20, 10))


if __name__ == "__main__":
    unittest.main()
