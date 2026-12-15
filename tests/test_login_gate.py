import unittest

import analysis_release


class LoggedInNeverAskedToLogIn(unittest.TestCase):
    def test_shell_hides_login_cards_for_logged_in_visitors(self):
        self.assertIn("y90-in", analysis_release.GATE_HEAD)
        self.assertIn("s===401", analysis_release.GATE_HEAD)          # only an invalid token brings the login card back
        self.assertIn("y90-retry", analysis_release.GATE_HEAD)        # anything else offers a retry

    def test_every_section_uses_the_shared_failure_handler(self):
        for f in ("market.py", "analysis_center.py", "compare.py", "stats_centre.py", "history.py"):
            src = open(f, encoding="utf-8").read()
            self.assertIn("y90fail(", src, f)


class GoogleNewsLanguage(unittest.TestCase):
    def test_kurdish_uses_iso_639_1_in_news_sitemap(self):
        import gnews
        self.assertEqual(gnews.news_language("ku"), "ku")
        self.assertEqual(gnews.news_language("ar"), "ar")

    def test_kurdish_left_out_of_google_news_sitemap(self):
        import gnews
        gnews_entries = gnews.entries
        try:
            gnews.entries = lambda c, now=None: [("/lang/ku/news/x", "ku", "t", "2026-12-16T00:00:00+00:00"), ("/news/x", "en", "t", "2026-12-16T00:00:00+00:00")]
            xml = gnews.sitemap("https://yalla90.app", None)
        finally:
            gnews.entries = gnews_entries
        self.assertNotIn("/lang/ku/", xml)
        self.assertIn("<news:language>en</news:language>", xml)
