import unittest

import ads


class AdLanguages(unittest.TestCase):
    def test_no_ad_code_in_unsupported_languages(self):
        for lang in ("ku", "ckb", "fa"):
            self.assertFalse(ads.allowed(lang))
            self.assertEqual(ads.unit("article_mid", lang), "")
        for lang in ("en", "ar", "tr", "hi", "id", "es"):
            self.assertTrue(ads.allowed(lang))

    def test_release_page_keeps_ads_off_for_kurdish_and_persian(self):
        import analysis_release
        old = analysis_release.ADS_ON
        analysis_release.ADS_ON = lambda: True
        try:
            for lang, live in (("ku", False), ("fa", False), ("en", True), ("ar", True)):
                html = analysis_release.page(lang, "t", "https://yalla90.app/x", "<p>x</p>", [], show_title=False).body.decode()
                self.assertEqual("window.ADS_LIVE=1" in html, live, lang)
        finally:
            analysis_release.ADS_ON = old
