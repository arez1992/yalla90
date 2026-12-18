import datetime as dt
import unittest

import config
import premium_ads
import telegram_channel as tc

UTC = dt.timezone.utc


class PremiumAdTests(unittest.TestCase):
    def facts(self, track=None, n=0):
        return {"plans": config.PLANS, "track": track, "today": {"n": n, "free": min(n, 3), "matches": []}}

    def test_price_per_day_comes_from_the_real_plans(self):
        self.assertEqual(premium_ads.per_day(config.PLANS), (f"${99 / 365:.2f}", "year"))

    def test_proof_only_when_the_record_supports_it(self):
        days = {premium_ads.variant(self.facts(), dt.datetime(2026, 12, d, 15, tzinfo=UTC)) for d in range(1, 8)}
        self.assertEqual(days, {"value"})
        f = self.facts({"hits": 30, "n": 40, "pct": 75}, n=10)
        days = {premium_ads.variant(f, dt.datetime(2026, 12, d, 15, tzinfo=UTC)) for d in range(1, 8)}
        self.assertEqual(days, {"proof", "today", "value"})

    def test_post_once_a_day_after_17_baghdad_with_browser_link(self):
        f = self.facts({"hits": 30, "n": 40, "pct": 75}, n=10)
        self.assertIsNone(tc.premium_daily(dt.datetime(2026, 12, 18, 12, tzinfo=UTC), "https://y", {}, f))
        p = tc.premium_daily(dt.datetime(2026, 12, 18, 15, tzinfo=UTC), "https://y", {}, f)
        self.assertEqual(p["key"], "premad:2026-12-18")
        self.assertTrue(p["button"][1].endswith("#premium"))
        self.assertIn("utm_content=premium_ad", p["button"][1])


if __name__ == "__main__":
    unittest.main()
