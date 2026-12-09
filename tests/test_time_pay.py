import unittest

from services.time_pay import (
    MIN_WAGE_2026,
    format_days,
    format_work_time,
    share_of_income,
    work_time_for_price,
)


class TimePayTest(unittest.TestCase):
    def test_sneakers_example_matches_idea_mockup(self):
        work = work_time_for_price(159_000, 11_000)
        self.assertEqual((work.hours, work.minutes), (14, 27))
        self.assertEqual(format_work_time(work), "14시간 27분")
        self.assertEqual(format_days(work.days_at_5h), "2.9일")
        self.assertEqual(format_days(work.days_at_8h), "1.8일")

    def test_exact_hours_drop_minutes(self):
        work = work_time_for_price(MIN_WAGE_2026 * 3, MIN_WAGE_2026)
        self.assertEqual(format_work_time(work), "3시간")

    def test_cheap_item_shows_minutes_only(self):
        work = work_time_for_price(4_500, MIN_WAGE_2026)
        self.assertEqual(format_work_time(work), "26분")
        self.assertEqual(format_days(work.days_at_8h), "0.1일 미만")

    def test_very_cheap_item_is_at_least_one_minute(self):
        self.assertEqual(work_time_for_price(10, MIN_WAGE_2026).total_minutes, 1)

    def test_missing_price_or_wage_returns_none(self):
        self.assertIsNone(work_time_for_price(0, MIN_WAGE_2026))
        self.assertIsNone(work_time_for_price(159_000, 0))

    def test_share_of_income(self):
        self.assertAlmostEqual(share_of_income(159_000, 700_000), 22.714, places=3)
        self.assertIsNone(share_of_income(159_000, 0))


if __name__ == "__main__":
    unittest.main()
