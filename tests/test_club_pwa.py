import json, os, sqlite3, tempfile, unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import club_pages
import server

DATA = {"teams": {"50": ["Manchester City", "MCI", "#000", "#fff", "https://media.api-sports.io/football/teams/50.png"],
                  "40": ["Liverpool", "LIV", "#000", "#fff", "https://media.api-sports.io/football/teams/40.png"]},
        "leagues": {"39": {"name": "Premier League", "country": "England", "kind": "league"}},
        "matches": [{"id": "1001", "league": "39", "hk": "50", "ak": "40", "kickoff": "2099-01-01T15:00:00Z"}],
        "past": [{"id": "901", "league": "39", "hk": "40", "ak": "50", "hg": 1, "ag": 2, "kickoff": "2026-12-01T15:00:00Z"}]}


class ClubPwaRoutes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        env = patch.dict(os.environ, {"DISABLE_SCHEDULER": "1", "DISABLE_GEO": "1", "DISABLE_LIVE": "1",
                                      "DB_PATH": str(Path(cls.tmp.name) / "site.db")})
        env.start(); cls.addClassCleanup(env.stop)
        state = patch.multiple(server, DB_PATH=str(Path(cls.tmp.name) / "site.db"), PUBLIC_URL="https://example.test", SECRET_KEY="x"*40, ADMIN_EMAIL="admin@example.test",
                               public_snapshot=lambda: (DATA, json.dumps(DATA).encode()))
        state.start(); cls.addClassCleanup(state.stop)
        club_pages._INDEX.update(at=9e12, players={7: {"id": 7, "name": "Erling Haaland", "photo": None, "team": 50,
            "team_name": "Manchester City", "pos": "F", "no": 9, "apps": 1, "min": 90, "g": 2, "a": 0, "sh": 4, "on": 3, "kp": 1,
            "yc": 0, "rc": 0, "rating": 8.9, "fixtures": ["901"]}}, teams={"50": {7}})
        ctx = TestClient(server.app)
        cls.client = ctx.__enter__()
        cls.addClassCleanup(ctx.__exit__, None, None, None)

    def test_team_page(self):
        r = self.client.get("/team/50", follow_redirects=False)
        self.assertEqual((r.status_code, r.headers["location"]), (308, "/team/50-manchester-city"))
        r = self.client.get("/lang/ku/team/50-manchester-city")
        self.assertEqual(r.status_code, 200)
        self.assertIn("Manchester City", r.text)
        self.assertIn('"@type":"SportsTeam"', r.text.replace(" ", ""))
        self.assertIn('data-follow="50"', r.text)
        self.assertIn("/lang/ku/player/7-erling-haaland", r.text)
        self.assertEqual(self.client.get("/team/999-x").status_code, 404)

    def test_player_page_and_sitemaps(self):
        r = self.client.get("/player/7-erling-haaland")
        self.assertEqual(r.status_code, 200)
        self.assertIn("8.9", r.text)
        self.assertEqual(self.client.get("/player/8-nobody").status_code, 404)
        self.assertIn("/team/50-manchester-city", self.client.get("/sitemap-teams.xml").text)
        self.assertIn("/player/7-erling-haaland", self.client.get("/sitemap-players.xml").text)

    def test_pwa_assets(self):
        m = self.client.get("/manifest.webmanifest").json()
        self.assertEqual(m["display"], "standalone")
        for icon in m["icons"]:
            self.assertEqual(self.client.get(icon["src"]).status_code, 200)
        self.assertIn("showNotification", self.client.get("/sw.js").text)
        self.assertIn("beforeinstallprompt", self.client.get("/pwa.js").text)
        self.assertEqual(self.client.get("/offline").status_code, 200)
        self.assertEqual(self.client.get("/pwa/../server.py").status_code, 404)
        self.assertIn('rel="manifest"', self.client.get("/team/50-manchester-city").text)

    def test_push_subscription_api(self):
        key = self.client.get("/api/push/key").json()["key"]
        self.assertGreater(len(key), 80)
        self.assertEqual(self.client.post("/api/push/subscribe", content=b'{"subscription":{"endpoint":"http://x"}}').status_code, 400)
        self.assertNotIn("PRIVATE", json.dumps(self.client.get("/api/push/key").json()))

    def test_news_sitemap_and_editorial(self):
        r = self.client.get("/news-sitemap.xml")
        self.assertEqual(r.status_code, 200)
        self.assertIn("sitemap-news/0.9", r.text)
        r = self.client.get("/about")
        self.assertIn("NewsMediaOrganization", r.text)
        self.assertIn("/legal/contact", r.text)
        self.assertEqual(self.client.get("/news/round/nope-1").status_code, 404)


if __name__ == "__main__":
    unittest.main()


class PlayerLinks(unittest.TestCase):
    def test_lineup_and_injury_players_get_profiles_and_links(self):
        import zlib, match_data, match_center
        with tempfile.TemporaryDirectory() as d:
            dbp = Path(d) / "m.sqlite"
            with closing(sqlite3.connect(dbp)) as c, c:
                c.execute("CREATE TABLE responses(key TEXT PRIMARY KEY, data BLOB)")
                put = lambda k, v: c.execute("INSERT INTO responses VALUES(?,?)", (k, zlib.compress(json.dumps(v).encode())))
                put("fixtures/lineups?fixture=5", [{"team": {"id": 50, "name": "Manchester City"},
                    "startXI": [{"player": {"id": 11, "name": "Rodri", "number": 16, "pos": "M"}}], "substitutes": []}])
                put("injuries?fixture=5", [{"player": {"id": 12, "name": "J. Gvardiol", "type": "Missing Fixture", "reason": "Knee Injury"},
                                            "team": {"id": 50, "name": "Manchester City"}, "fixture": {"date": "2026-12-14T20:00:00+00:00"}}])
            with patch.object(match_data, "path", lambda: dbp):
                players, teams = club_pages.build_index()
            self.assertEqual(players[11]["pos"], "M")
            self.assertEqual(players[12]["injury"][1], "Knee Injury")
            with patch.dict(club_pages._INDEX, {"at": 9e12, "players": players, "teams": teams}):
                self.assertIn('href="/lang/ku/player/11-rodri"', club_pages.player_link("ku", 11, "Rodri"))
                self.assertEqual(club_pages.player_link("en", 99, "X"), "X")
                html = match_center.timeline([{"time": {"elapsed": 10}, "team": {"id": 50}, "type": "Goal", "detail": "Normal Goal",
                                               "player": {"id": 11, "name": "Rodri"}, "assist": {"id": None, "name": None}}],
                                             {"hk": "50", "ak": "40"}, language="en")
                self.assertIn('/player/11-rodri', html)
                body, p = club_pages.player_page({"teams": {}}, "en", "12")
                self.assertIn("Knee Injury", body)
                self.assertNotIn('class="cp-kpis"', body)


class LatestAndIcons(ClubPwaRoutes):
    def test_latest_page_keeps_its_own_view(self):
        r = self.client.get("/latest")
        self.assertEqual(r.status_code, 200)
        self.assertIn('data-view="latest"', r.text)
        self.assertIn("body[data-view=latest] main", r.text)

    def test_apple_touch_icons(self):
        for u in ("/apple-touch-icon.png", "/apple-touch-icon-precomposed.png", "/apple-touch-icon-167x167.png"):
            self.assertEqual(self.client.get(u).status_code, 200)


class PageCounting(ClubPwaRoutes):
    def test_every_html_page_is_counted_by_section_and_language(self):
        self.client.get("/lang/ku/team/50-manchester-city", headers={"user-agent": "Mozilla/5.0 (iPhone)"})
        self.client.get("/api/push/key", headers={"user-agent": "Mozilla/5.0 (iPhone)"})
        with closing(sqlite3.connect(server.DB_PATH)) as c:
            rows = dict(c.execute("SELECT kind||':'||key,SUM(n) FROM metric_counts GROUP BY kind,key").fetchall())
        self.assertGreaterEqual(rows.get("section:team", 0), 1)
        self.assertGreaterEqual(rows.get("site_lang:ku", 0), 1)
        self.assertNotIn("section:api", rows)


class QaChecksAreNotVisitors(ClubPwaRoutes):
    def test_manager_page_checks_do_not_count(self):
        self.client.get("/team/50-manchester-city", headers={"user-agent": "YALLA90-QA/1"})
        with closing(sqlite3.connect(server.DB_PATH)) as c:
            c.execute("CREATE TABLE IF NOT EXISTS metric_counts(kind TEXT, key TEXT, day TEXT, n INTEGER)")
            n = c.execute("SELECT COALESCE(SUM(n),0) FROM metric_counts WHERE kind='section'").fetchone()[0]
        self.assertEqual(n, 0)


class BackupDrill(ClubPwaRoutes):
    def test_restore_drill_proves_backup_opens(self):
        import os
        bdir = os.path.join(self.tmp.name, "backups")
        with patch.object(server, "BACKUP_DIR", bdir):
            server.daily_backup()
            with closing(sqlite3.connect(server.DB_PATH)) as c:
                chk = json.loads(c.execute("SELECT value FROM settings WHERE key='backup_check'").fetchone()[0])
        self.assertTrue(chk["ok"], chk)
        self.assertEqual(chk["integrity"], "ok")


class RewardsPolicy(unittest.TestCase):
    def test_switch_and_monthly_cap(self):
        import rewards_policy
        from datetime import datetime, timezone
        c = sqlite3.connect(":memory:")
        c.executescript("CREATE TABLE settings(key TEXT PRIMARY KEY, value TEXT);"
                        "CREATE TABLE fan_reward_ledger(days INT, granted_at TEXT);CREATE TABLE referral_rewards(days INT, granted TEXT);")
        now = datetime(2026, 12, 14, tzinfo=timezone.utc)
        self.assertTrue(rewards_policy.allow(c, "fan", 7, now))
        c.execute("INSERT INTO fan_reward_ledger VALUES(115,'2026-12-10')")
        self.assertFalse(rewards_policy.allow(c, "referral", 7, now))
        c.execute("DELETE FROM fan_reward_ledger")
        c.execute("INSERT INTO settings VALUES('premium_rewards','0')")
        self.assertFalse(rewards_policy.allow(c, "fan", 7, now))


class LegalPoliciesApi(ClubPwaRoutes):
    def test_policies_endpoint(self):
        r = self.client.get("/api/legal/policies?lang=ckb")
        self.assertEqual(r.status_code, 200)
        j = r.json()
        self.assertIn("renew_notice", j)
        self.assertIn("links", j)
        self.assertIn("window.POLICIES=policies", self.client.get("/team/50-manchester-city").text + open("template.html").read())


class GermanItalian(ClubPwaRoutes):
    def test_pages_in_german_and_italian(self):
        r = self.client.get("/lang/de/team/50-manchester-city")
        self.assertEqual(r.status_code, 200)
        self.assertIn("Nächstes Spiel", r.text)
        self.assertIn('hreflang="it"', r.text)
        r = self.client.get("/lang/it/team/50-manchester-city")
        self.assertIn("Prossima partita", r.text)
        self.assertEqual(self.client.get("/api/legal/policies?lang=de").status_code, 200)
        self.assertIn("Spielberichte", self.client.get("/lang/de/news").text)

    def test_browser_copy(self):
        import seo
        self.assertIn("window.I18N.de=", seo.TRANSLATIONS)
        js = self.client.get("/assets/fan.js").text
        self.assertIn("fanExtra.it=", js)
        self.assertLess(js.index("fanExtra.it="), js.index("(() => {"))
