import json
import os
import unittest
from unittest import mock

import analysis_release
import seo


class SeoV2Tests(unittest.TestCase):
    def test_page_head_has_hreflang_description_and_schema(self):
        html = analysis_release.page("ku", "Man City vs Chelsea", "https://yalla90.app/lang/ku/analysis/match/7", "<p>x</p>",
                                     auto_alternates=True, description="Desc", image="https://yalla90.app/share/7.png",
                                     head='<script type="application/ld+json">{}</script>').body.decode()
        self.assertIn('hreflang="en" href="https://yalla90.app/analysis/match/7"', html)
        self.assertIn('hreflang="x-default" href="https://yalla90.app/analysis/match/7"', html)
        self.assertIn('<meta name="description" content="Desc">', html)
        self.assertIn('og:image" content="https://yalla90.app/share/7.png"', html)
        self.assertIn("application/ld+json", html)

    def test_sitemap_lists_new_sections(self):
        data = {"matches": [], "past": [{"id": "p55", "league": "39", "kickoff": "2026-12-01T15:00:00Z", "hk": "a", "ak": "b",
                                         "hg": 1, "ag": 0, "tip": {"k": "H", "p": .6}}], "teams": {}, "leagues": {}}
        with mock.patch.dict(os.environ, {"YALLA90_V3_ANALYSIS_RELEASE": "1", "YALLA90_V31_COMMUNITY_RELEASE": "1"}), \
             mock.patch("auto_analysis.picked_ids", return_value={"99"}):
            groups = seo.extra_groups(data)
        urls = {url for g in groups for _, url in g}
        for url in ("/latest", "/lang/ku/leaderboard", "/analysis", "/analysis/match/99", "/lang/ar/analysis/review/55"):
            self.assertIn(url, urls)


if __name__ == "__main__":
    unittest.main()
