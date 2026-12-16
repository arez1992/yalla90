import sqlite3
import unittest
from unittest.mock import patch

import ads
import analysis_release
from tests.test_revenue import RevenueTests


class Units(unittest.TestCase):
    def setUp(self):
        self.addCleanup(ads.CONFIG.update, slots={}, off=set())

    def test_nothing_without_an_ad_unit_id(self):
        ads.CONFIG.update(slots={}, off=set())
        self.assertEqual(ads.unit("news_article", "en"), "")

    def test_labelled_lazy_unit(self):
        ads.CONFIG.update(slots={"article": "1234567890"}, off=set())
        html = ads.unit("news_article", "ar")
        self.assertIn(ads.LABEL["ar"], html)
        self.assertEqual(ads.unit("news_article", "ku"), "")      # AdSense does not support Kurdish (Sorani)
        self.assertIn('data-ad-slot="1234567890"', html)
        self.assertIn('data-ad-layout="in-article"', html)
        self.assertIn("min-height", html)                         # reserved space, no layout jump
        self.assertEqual(ads.unit("club_page", "en"), "")         # display unit not configured
        ads.CONFIG.update(off={"news_article"})
        self.assertEqual(ads.unit("news_article", "en"), "")      # switched off by the owner

    def test_save_validates_and_loads(self):
        c = sqlite3.connect(":memory:")
        c.execute("CREATE TABLE settings(key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        with self.assertRaises(ValueError):
            ads.save(c, {"slot_article": "abc"})
        ads.save(c, {"slot_article": "1234567890", "slot_display": "", "off": ["club_page", "bogus"]})
        self.assertEqual(ads.CONFIG["slots"], {"article": "1234567890"})
        self.assertEqual(ads.CONFIG["off"], {"club_page"})

    def test_premium_and_limits_in_script(self):
        self.assertIn("kp_prem", ads.SCRIPT)
        self.assertIn("IntersectionObserver", ads.SCRIPT)
        self.assertIn(str(ads.MAX_PER_PAGE), ads.SCRIPT)

    def test_shell_pages_switch_ads_on_only_when_disclosed(self):
        for on, want in ((lambda: False, "window.ADS_LIVE=0"), (lambda: True, "window.ADS_LIVE=1")):
            with patch.object(analysis_release, "ADS_ON", on):
                body = analysis_release.page("en", "t", "https://example.test/x", "<p>x</p>").body.decode()
            self.assertIn(want, body)


class Admin(RevenueTests):
    def test_ads_admin(self):
        self.assertEqual(self.client.get("/api/admin/ads").status_code, 401)
        self.assertEqual(self.client.get("/api/admin/ads", headers=self.member).status_code, 403)
        self.assertEqual(self.client.post("/api/admin/ads", headers=self.admin, json={"slot_article": "x1"}).status_code, 400)
        j = self.client.post("/api/admin/ads", headers=self.admin, json={"slot_article": "1234567890", "off": ["club_page"]}).json()
        self.assertEqual(j["slots"]["article"], "1234567890")
        self.assertEqual(j["off"], ["club_page"])
        self.assertFalse(j["live"])                                  # no published policy in the test database
        ads.CONFIG.update(slots={}, off=set())


if __name__ == "__main__":
    unittest.main()
