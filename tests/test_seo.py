"""Run with python -m unittest discover -s tests (requires httpx2)."""
import gzip
import hashlib
import hmac
import json
import os
import tempfile
from urllib.parse import urlencode
import unittest
from html.parser import HTMLParser
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree

from fastapi.testclient import TestClient

import legal
import archive_policy
import predict
import sources
import league_seo
import seo
import server

SECRET = "isolated-test-key-not-for-deployment"
ORIGIN = "https://yalla90.test"
MARKER = "PRIVATE_PREDICTION_TEST_MARKER"


LEGAL_FIELDS = {
    "operator_type": "individual", "operator_name": "Test Operator", "controller_name": "Test Controller",
    "address": "Test service address", "country": "Test country", "support_email": "help@example.test",
    "effective_date": "2026-01-01",
}


def seed_admin():
    with server.closing(server.db()) as c, c:
        row = c.execute("INSERT INTO users(email,pw,created,is_admin) VALUES(?,?,?,1)",
                        ("admin@example.test", server.hash_pw("synthetic-password"), server.iso(server.now_utc())))
        return {"Authorization": "Bearer " + server.make_token(row.lastrowid)}


def save_publish(client, admin, fields, revision=0, renewal=False):
    saved = client.put("/api/admin/legal", headers=admin, json={"fields": fields, "revision": revision})
    assert saved.status_code == 200, saved.text
    return client.post("/api/admin/legal/publish", headers=admin, json={
        "revision": saved.json()["revision"], "approved": True, "renewal_required": renewal,
    })


class Page(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.tags = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def select(self, element, **attrs):
        return [a for tag, a in self.tags if tag == element and all(a.get(k) == v for k, v in attrs.items())]


class IntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.scratch.cleanup)
        directory = Path(cls.scratch.name)
        cls.data = json.loads(Path(server.DOCS, "data.json").read_text())
        for row in cls.data["past"]:
            # Explicit terminal evidence for the isolated regression fixture.
            archive_policy.settle(row, row["kickoff"], "FT", (row["hg"], row["ag"]), server.now_utc())
        cls.public = directory / "data.json"
        cls.public.write_text(json.dumps(cls.data))
        private = directory / "premium.json"
        private.write_text(json.dumps({"matches": {"123": {"secret": MARKER}}}))
        cls.match_id = str(cls.data["matches"][0]["id"])
        env = patch.dict(os.environ, {
            "DISABLE_SCHEDULER": "1", "DISABLE_GEO": "1", "DISABLE_LIVE": "1",
            "NOWPAYMENTS_API_KEY": "mock-only", "NOWPAYMENTS_IPN_SECRET": SECRET,
            "GOOGLE_SITE_VERIFICATION": "test-token", "SEO_NOINDEX": "0",
        })
        cls.addClassCleanup(env.stop)
        env.start()
        state = patch.multiple(server, DB_PATH=str(directory / "test.db"),
                               PUBLIC_INDEX=str(directory / "index.html"), PREMIUM_FILE=str(private),
                               SECRET_KEY=SECRET, PUBLIC_URL=ORIGIN,
                               ADMIN_EMAIL="admin@example.test")
        state.start()
        cls.addClassCleanup(state.stop)
        context = TestClient(server.app, headers={"user-agent": "headless-integration-test"})
        cls.client = context.__enter__()
        cls.addClassCleanup(context.__exit__, None, None, None)
        cls.admin = seed_admin()
        published = save_publish(cls.client, cls.admin, LEGAL_FIELDS)
        assert published.status_code == 200, published.text
        cls.version = published.json()["version"]

    def test_google_signin_requires_verified_token_and_consent(self):
        import google_auth
        self.assertEqual(self.client.post("/api/google", json={"credential": "x" * 40}).status_code, 404)
        claims = {"aud": "cid.apps.googleusercontent.com", "iss": "https://accounts.google.com", "exp": "9999999999",
                  "email_verified": "true", "email": "Fan.Google@Example.test"}
        with patch.dict(os.environ, {"GOOGLE_CLIENT_ID": "cid.apps.googleusercontent.com"}), \
             patch.object(google_auth, "_fetch", lambda cred: claims if cred == "g" * 40 else {**claims, "aud": "other"}):
            self.assertEqual(self.client.get("/api/plans").json()["google"], "cid.apps.googleusercontent.com")
            self.assertEqual(self.client.post("/api/google", json={"credential": "h" * 40}).status_code, 401)
            refused = self.client.post("/api/google", json={"credential": "g" * 40})
            self.assertEqual((refused.status_code, refused.json()["detail"]), (400, "consent_required"))
            consent = {"accepted": True, "version": self.version, "language": "en"}
            made = self.client.post("/api/google", json={"credential": "g" * 40, "consent": consent})
            self.assertEqual(made.status_code, 200, made.text)
            self.assertTrue(made.json()["created"])
            self.assertEqual(made.json()["me"]["email"], "fan.google@example.test")
            again = self.client.post("/api/google", json={"credential": "g" * 40})
            self.assertEqual((again.status_code, again.json()["created"]), (200, False))
            self.assertEqual(self.client.post("/api/login", json={"email": "fan.google@example.test", "password": "google!"}).status_code, 401)
            with patch.object(google_auth, "_fetch", lambda cred: {**claims, "email_verified": "false"}):
                self.assertEqual(self.client.post("/api/google", json={"credential": "g" * 40}).status_code, 401)
            with patch.object(google_auth, "_fetch", lambda cred: {**claims, "email": "admin@example.test"}):
                self.assertEqual(self.client.post("/api/google", json={"credential": "g" * 40}).status_code, 409)
        with server.closing(server.db()) as conn, conn:
            uid = conn.execute("SELECT id FROM users WHERE email='fan.google@example.test'").fetchone()[0]
            for table in [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")]:
                cols = [r[1] for r in conn.execute(f"PRAGMA table_info({table})")]
                if "user_id" in cols:
                    conn.execute(f"DELETE FROM {table} WHERE user_id=?", (uid,))
            conn.execute("DELETE FROM users WHERE id=?", (uid,))

    def test_match_center_power_requires_paid_membership(self):
        url = f"/api/match-center/{self.match_id}/power"
        self.assertEqual(self.client.get(url).status_code, 401)
        self.assertEqual(self.client.get(url, headers=self.admin).status_code, 402)
        with server.closing(server.db()) as conn, conn:
            member = conn.execute("INSERT INTO users(email,pw,created,premium_until) VALUES(?,?,?,?)",
                                  ("match-center@example.test", "unused", server.iso(server.now_utc()),
                                   "2099-01-01T00:00:00Z"))
            headers = {"Authorization": "Bearer " + server.make_token(member.lastrowid)}
        response = self.client.get(url, headers=headers)
        self.assertEqual(response.status_code, 200)
        self.assertIn("no-store", response.headers["cache-control"])
        for tab in ("prematch", "summary", "predictions", "power", "success-rate", "lineups", "h2h", "table"):
            html = self.client.get(f"/match/{self.match_id}?tab={tab}").text
            self.assertIn(f'data-match-tab="{tab}"', html)
            self.assertNotIn(MARKER, html)

    def test_legal_settings_publication_and_renewal(self):
        isolated = Path(self.scratch.name) / "legal-admin.db"
        with patch.object(server, "DB_PATH", str(isolated)):
            server.init_db()
            admin = seed_admin()
            for method, endpoint in (("GET", "/api/admin/legal"), ("PUT", "/api/admin/legal"),
                                     ("POST", "/api/admin/legal/publish")):
                self.assertEqual(self.client.request(method, endpoint).status_code, 401)
            member_details = {"email": "legacy@example.test", "password": "legacy-password"}
            with server.closing(server.db()) as conn, conn:
                cur = conn.execute("INSERT INTO users(email,pw,created) VALUES(?,?,?)",
                                   (member_details["email"], server.hash_pw(member_details["password"]), "old"))
                member = {"Authorization": "Bearer " + server.make_token(cur.lastrowid)}
            for method, endpoint in (("GET", "/api/admin/legal"), ("PUT", "/api/admin/legal"),
                                     ("POST", "/api/admin/legal/publish")):
                self.assertEqual(self.client.request(method, endpoint, headers=member).status_code, 403)
            draft = self.client.get("/api/admin/legal", headers=admin).json()
            self.assertEqual(draft["history"], [])
            self.assertTrue(all(value == "" for value in draft["draft"]["fields"].values()))
            self.assertEqual(self.client.get("/legal/terms").headers["x-robots-tag"], "noindex")
            self.assertNotIn("/legal/terms", self.client.get("/sitemap.xml").text)
            self.assertEqual(self.client.post("/api/register", json={
                "email": "new@example.test", "password": "test-password",
                "consent": {"accepted": True, "version": "1.0", "language": "en"},
            }).json()["detail"], "policies_unpublished")
            self.assertEqual(save_publish(self.client, admin, {}).status_code, 400)
            self.assertEqual(save_publish(self.client, admin, {**LEGAL_FIELDS, "operator_type": "company"}, 1).status_code, 400)
            self.assertEqual(self.client.put("/api/admin/legal", headers=admin, json={
                "fields": {**LEGAL_FIELDS, "support_email": "not-an-email"}, "revision": 2,
            }).status_code, 400)
            first = save_publish(self.client, admin, {**LEGAL_FIELDS, "operator_name": "<script>draft marker</script>"}, 2, True)
            self.assertEqual(first.status_code, 200, first.text)
            old = first.json()["version"]
            self.assertFalse("noindex" in self.client.get("/legal/terms").headers.get("x-robots-tag", ""))
            self.assertIn("/legal/terms", self.client.get("/sitemap.xml").text)
            for language in legal.COPY:
                terms = self.client.get(legal.url(language, "terms")).text
                privacy = self.client.get(legal.url(language, "privacy")).text
                for key in ("operator_type", "individual", "effective_date"):
                    self.assertIn(legal.COPY[language]["labels"][key], terms)
                self.assertIn("&lt;script&gt;draft marker&lt;/script&gt;", terms)
                self.assertNotIn("<script>draft marker</script>", terms)
                self.assertIn(LEGAL_FIELDS["controller_name"], privacy)
            self.assertEqual(self.client.post("/api/admin/legal/publish", headers=admin, json={
                "revision": 3, "approved": False, "renewal_required": True,
            }).status_code, 400)
            saved = self.client.put("/api/admin/legal", headers=admin, json={"revision": 3, "fields": LEGAL_FIELDS})
            self.assertEqual(saved.status_code, 200)
            self.assertNotIn(LEGAL_FIELDS["operator_name"], self.client.get("/legal/terms").text)
            with server.closing(server.db()) as conn:
                self.assertEqual(legal.draft(conn)["fields"], legal.settings(LEGAL_FIELDS))
            self.assertEqual(self.client.post("/api/admin/legal/publish", headers=admin, json={
                "revision": 3, "approved": True, "renewal_required": False,
            }).status_code, 409)
            second = self.client.post("/api/admin/legal/publish", headers=admin, json={
                "revision": 4, "approved": True, "renewal_required": False,
            })
            new = second.json()["version"]
            self.assertIn(LEGAL_FIELDS["operator_name"], self.client.get("/legal/terms").text)
            self.assertIn("draft marker", self.client.get(f"/legal/terms?v={old}").text)
            self.assertEqual(self.client.get(f"/legal/terms?v={old}").headers["x-robots-tag"], "noindex")
            self.assertTrue(self.client.get("/api/me", headers=member).json()["legal_renewal"])
            consent = {"accepted": True, "version": new, "language": "ar"}
            self.assertEqual(self.client.post("/api/legal/renew", headers=member, json={
                "consent": {**consent, "version": old},
            }).status_code, 400)
            with patch.object(server, "np_create_invoice") as invoice:
                denied = self.client.post("/api/pay", headers=member, json={"plan": "week", "consent": consent})
                self.assertEqual(denied.json()["detail"], "legal_renewal_required")
                invoice.assert_not_called()
            for _ in range(2):
                confirmed = self.client.post("/api/legal/renew", headers=member, json={"consent": consent})
                self.assertFalse(confirmed.json()["legal_renewal"])
            with server.closing(server.db()) as conn:
                self.assertEqual(conn.execute("SELECT COUNT(*) FROM legal_renewals").fetchone()[0], 1)
                self.assertIsNone(conn.execute("SELECT consent_version FROM users WHERE email=?", (member_details["email"],)).fetchone()[0])
                self.assertEqual(conn.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(len(self.client.get("/api/admin/legal", headers=admin).json()["history"]), 2)
        server._attempts.clear()

    def test_language_pages_and_fixture_pages(self):
        finished = str(self.data["past"][0]["id"])
        for match_id in (None, self.match_id, finished):
            for language in seo.LANGUAGES:
                with self.subTest(language=language, match=match_id):
                    url = seo.path(language, match_id)
                    response = self.client.get(url, headers={"host": "other.example.test"})
                    self.assertEqual(response.status_code, 200)
                    page = Page(response.text)
                    self.assertEqual(page.select("html")[0]["lang"], seo.language_tag(language))
                    self.assertEqual(page.select("html")[0]["dir"], "rtl" if language in {"fa", "ar", "ku"} else "ltr")
                    self.assertEqual(page.select("link", rel="canonical"), [{"rel": "canonical", "href": ORIGIN + url}])
                    self.assertEqual([(a["hreflang"], a["href"]) for a in page.select("link", rel="alternate")],
                                     [(seo.language_tag(k), ORIGIN + p) for k, p in seo.alternates(match_id)])
                    self.assertEqual(page.select("meta", property="og:url")[0]["content"], ORIGIN + url)
                    self.assertEqual(page.select("meta", name="google-site-verification")[0]["content"], "test-token")
                    self.assertEqual(response.text.count("<title>"), 1)
                    markup = response.text.split('<script type="application/ld+json">')[1].split("</script>")[0]
                    schema = json.loads(markup)["@graph"]
                    self.assertEqual(schema[1]["url"], ORIGIN + url)
                    if match_id:
                        self.assertEqual(schema[1]["mainEntity"]["@type"], "SportsEvent")
                        self.assertIn("<time datetime=", response.text)
                    else:
                        self.assertTrue(page.select("a", href=seo.path(language, self.match_id)))
                    self.assertNotIn(MARKER, response.text)

    def test_match_has_only_its_own_state_and_no_homepage_markup(self):
        row = next(m for m in self.data["matches"] if not m.get("free"))
        for language in seo.LANGUAGES:
            home = self.client.get(seo.path(language)).text
            path = seo.path(language, str(row["id"]))
            detail = self.client.get(path).text
            self.assertNotIn('class="intel-hero"', home)
            self.assertIn('class="intel-hero"', detail)
            for element in ("days", "lgs", "feat", "cta", "acc", "recent", "note"):
                self.assertIn(f'id="{element}"', home)
                self.assertNotIn(f'id="{element}"', detail)
            snapshot = json.loads(detail.split("const D=", 1)[1].split(";\n", 1)[0])
            self.assertEqual(snapshot["matches"], [row])
            self.assertEqual(snapshot["past"], [])
            self.assertEqual(set(snapshot["teams"]), {row["hk"], row["ak"]})
            self.assertEqual(set(snapshot["leagues"]), {row["league"]})
            self.assertNotIn("backtest", snapshot)

    def test_legal_pages_and_localized_footer(self):
        for language in seo.LANGUAGES:
            home = Page(self.client.get(seo.path(language)).text)
            for key in legal.PAGES:
                with self.subTest(language=language, page=key):
                    url = legal.url(language, key)
                    self.assertTrue(home.select("a", href=url))
                    response = self.client.get(url)
                    self.assertEqual(response.status_code, 200)
                    page = Page(response.text)
                    self.assertEqual(page.select("html")[0]["lang"], seo.language_tag(language))
                    self.assertEqual(page.select("html")[0]["dir"], "rtl" if language in {"fa", "ar", "ku"} else "ltr")
                    self.assertEqual(page.select("link", rel="canonical")[0]["href"], ORIGIN + url)
                    self.assertEqual([(a["hreflang"], a["href"]) for a in page.select("link", rel="alternate")],
                                     [(seo.language_tag(k), ORIGIN + p) for k, p in seo.alternates(legal_page=key)])
                    self.assertNotIn(MARKER, response.text)
        self.assertEqual(self.client.get("/legal/unknown").status_code, 404)
        self.assertEqual(self.client.get("/lang/ckb/legal/terms", follow_redirects=False).headers["location"],
                         "/lang/ku/legal/terms")

    def test_sitemap_and_site_endpoints(self):
        xml = ElementTree.fromstring(self.client.get("/sitemap.xml").content)
        locations = {node[0].text: node for node in xml}
        extra = 0   # Latest, Leaderboard and daily analyses live in /sitemap-analysis.xml
        self.assertEqual(len(locations), (len(server.SEO_CORE_LANGS) + 1) * (1 + len(seo.fixtures(self.data)) + len(legal.PAGES) + len(league_seo.grouped(self.data)) + extra))
        for url, node in locations.items():
            self.assertEqual(len(node), len(server.SEO_CORE_LANGS) + 3)
            self.assertIn(url, [link.get("href") for link in node])
            self.assertTrue(all(link.get("href") in locations for link in list(node)[1:]))
        self.assertIn(f"Sitemap: {ORIGIN}/sitemap.xml", self.client.get("/robots.txt").text)
        self.assertEqual(self.client.get("/healthz").json(), {"status": "ok"})
        self.assertEqual(self.client.get("/og-image.png").headers["content-type"], "image/png")
        self.assertEqual(self.client.get("/favicon.svg").headers["content-type"], "image/svg+xml")
        for source, target in {"/index.html": "/", "/lang/en": "/",
                               f"/lang/en/match/{self.match_id}": f"/match/{self.match_id}"}.items():
            response = self.client.get(source, follow_redirects=False)
            self.assertEqual((response.status_code, response.headers["location"]), (308, target))
        for url in ("/lang/zz", "/match/000000000", "/match/invalid", "/private/premium.json"):
            self.assertEqual(self.client.get(url).status_code, 404)
        with patch.dict(os.environ, {"SEO_NOINDEX": "1"}):
            self.assertEqual(self.client.get("/").headers["x-robots-tag"], "noindex")
            self.assertNotIn("Sitemap:", self.client.get("/robots.txt").text)

    def test_league_localization_linking_schema_and_zero_provider_requests(self):
        data = self.data
        by_league = league_seo.grouped(data)
        with patch("urllib.request.urlopen", side_effect=AssertionError("Outbound request")) as outbound:
            for lid, fixtures in by_league.items():
                for language in seo.LANGUAGES:
                    url = league_seo.path(language, lid)
                    response = self.client.get(url)
                    self.assertEqual(response.status_code, 200)
                    page = Page(response.text)
                    self.assertEqual(page.select("html")[0]["lang"], seo.language_tag(language))
                    self.assertEqual(page.select("link", rel="canonical")[0]["href"], ORIGIN + url)
                    self.assertEqual({(a["hreflang"], a["href"]) for a in page.select("link", rel="alternate")},
                                     {(seo.language_tag(k), ORIGIN + path) for k, path in league_seo.alternates(lid)})
                    graphs = json.loads(response.text.split('<script type="application/ld+json">')[1].split("</script>")[0])["@graph"]
                    self.assertEqual([entry["@type"] for entry in graphs], ["CollectionPage", "BreadcrumbList"])
                    self.assertEqual(len(graphs[0]["mainEntity"]["itemListElement"]), len(fixtures))
                    for match in fixtures:
                        target = seo.path(language, str(match["id"]))
                        self.assertTrue(page.select("a", href=target))
                    target = seo.path(language, str(fixtures[0]["id"]))
                    match_page = self.client.get(target)
                    self.assertEqual(match_page.status_code, 200)
                    self.assertTrue(Page(match_page.text).select("a", href=url))
                    self.assertIn('"@type":"BreadcrumbList"', match_page.text)
                    self.assertNotIn(MARKER, response.text)
            outbound.assert_not_called()
        first = next(iter(by_league))
        for source in (f"/lang/en/league/{first}", f"/lang/ckb/league/{first}"):
            response = self.client.get(source, follow_redirects=False)
            self.assertEqual(response.status_code, 308)
        for source in ("/league/99999999", f"/lang/xx/league/{first}"):
            self.assertEqual(self.client.get(source).status_code, 404)

    def test_cached_season_results_table_and_tournament_omission(self):
        cache = Path(self.scratch.name) / "provider-cache"
        cache.mkdir()
        lid, season = "39", 2026
        league = self.data["leagues"][lid]

        def write(endpoint, rows, **params):
            digest = hashlib.sha1(f"{endpoint}?{urlencode(sorted(params.items()))}".encode()).hexdigest()[:20]
            (cache / f"{digest}.json").write_text(json.dumps({"response": rows}))

        write("leagues", [{"league": {"id": 39, "name": league["name"]},
                           "seasons": [{"year": season, "current": True}]}], id=lid)
        write("fixtures", [{"league": {"id": 39, "season": season},
                            "fixture": {"id": 99, "status": {"short": "FT"},
                                        "date": "2026-09-02T15:00:00Z"},
                            "teams": {"home": {"id": 1, "name": "Verified example H"},
                                      "away": {"id": 2, "name": "Verified example A"}},
                            "score": {"fulltime": {"home": 2, "away": 1}}}],
              league=lid, season=season)
        with patch.object(league_seo.sources, "CACHE", str(cache)):
            response = self.client.get("/league/39")
            self.assertIn("Season 2026", response.text)
            self.assertIn("Verified example H", response.text)
            self.assertTrue(Page(response.text).select("table"))
            cup = {**self.data, "leagues": {**self.data["leagues"], lid: {**league, "kind": "cup"}}}
            rendered = league_seo.render(ORIGIN, cup, "en", lid, league_seo.grouped(cup)[lid])
            self.assertFalse(Page(rendered).select("table"))

    def test_contaminated_locked_upcoming_snapshot_fails_closed(self):
        folder = Path(self.scratch.name) / "contamination"
        folder.mkdir()
        source = folder / "data.json"
        row = {**self.data["matches"][0], "free": False, "pH": 0.91, "tip": {"k": MARKER, "p": 0.91}}
        source.write_text(json.dumps({**self.data, "matches": [row]}))
        with patch.object(server, "PUBLIC_INDEX", str(folder / "index.html")):
            for endpoint in ("/", "/data.json", seo.path("en", str(row["id"])),
                             league_seo.path("en", row["league"])):
                response = self.client.get(endpoint)
                self.assertEqual(response.status_code, 200)
                self.assertNotIn(MARKER, response.text)
            safe = self.client.get("/data.json").json()["matches"][0]
            self.assertEqual(set(safe), {"id", "league", "kickoff", "hk", "ak"})

    def test_archive_public_paths_and_live_cache_invalidation(self):
        directory = Path(self.scratch.name) / "settlement"
        directory.mkdir()
        source = directory / "data.json"
        live = directory / "live.json"
        now = server.now_utc()
        kickoff = server.iso(now - server.dt.timedelta(hours=3))
        base = self.data["past"][0]
        valid = {**base, "id": "99101", "kickoff": kickoff, "hg": 1, "ag": 0, "free": False}
        archive_policy.settle(valid, kickoff, "FT", [1, 0], now)
        missing = {k: v for k, v in valid.items() if k != "settlement"}
        missing.update(id="99102", tip={"k": MARKER})
        contested = {**valid, "id": "99103", "tip": {"k": MARKER}}
        source.write_text(json.dumps({**self.data, "past": [valid, missing, contested]}))
        live.write_text(json.dumps({"99103": {"ko": kickoff, "st": "PST", "ft": [1, 0]}}))
        archive = {row["id"]: row for row in (valid, missing, contested)}
        with patch.object(server, "PUBLIC_INDEX", str(directory / "index.html")), \
             patch.object(sources, "LIVE_FILE", str(live)), \
             patch.object(predict, "load_archive", return_value=archive):
            for route in ("/data.json", "/api/live"):
                response = self.client.get(route)
                self.assertEqual(response.headers["cache-control"], "no-store")
                body = response.json()
                self.assertEqual([r["id"] for r in body.get("past", body.get("done"))], ["99101"])
            for route in ("/", "/lang/ar", "/match/99101", "/lang/ar/match/99101", "/sitemap.xml",
                          league_seo.path("en", valid["league"])):
                response = self.client.get(route)
                self.assertEqual(response.status_code, 200)
                self.assertNotIn(MARKER, response.text)
                self.assertNotIn("99103", response.text)
            self.assertEqual(self.client.get("/match/99103").status_code, 404)
            new_live = directory / "new-live.json"
            new_live.write_text(json.dumps({"99101": {"ko": kickoff, "st": "ABD", "ft": [1, 0]},
                                           "99103": {"ko": kickoff, "st": "PST"}}))
            new_live.replace(live)
            self.assertNotIn("99101", [r["id"] for r in self.client.get("/api/live").json()["done"]])
            self.assertNotIn("99101", self.client.get("/sitemap.xml").text)

    def test_readiness_rejects_missing_database_without_creating_it(self):
        missing = Path(self.scratch.name) / "missing.db"
        with patch.object(server, "DB_PATH", str(missing)):
            self.assertEqual(self.client.get("/healthz").status_code, 503)
        self.assertFalse(missing.exists())
        with patch.object(server, "public_snapshot", return_value=(None, None)):
            self.assertEqual(self.client.get("/healthz").status_code, 503)

    def test_public_rebuild_updates_data_routes_and_sitemap(self):
        data = {**self.data, "matches": [{**self.data["matches"][0], "id": "123456789"}], "past": []}
        new = self.public.with_suffix(".tmp")
        new.write_text(json.dumps(data))
        new.replace(self.public)
        try:
            self.assertEqual(self.client.get("/data.json").json(), data)
            self.assertEqual(self.client.get("/match/123456789").status_code, 200)
            self.assertIn("/match/123456789", self.client.get("/sitemap.xml").text)
            self.assertEqual(self.client.get(f"/match/{self.match_id}").status_code, 404)
        finally:
            self.public.write_text(json.dumps(self.data))

    def test_public_prediction_boundary_and_simulated_payment(self):
        self.assertEqual(self.client.get("/api/premium").status_code, 401)
        creds = {"email": "member@example.test", "password": "test-password-only"}
        consent = {"accepted": True, "version": self.version, "language": "ku"}
        for invalid in ({}, {"consent": {**consent, "accepted": 1}},
                        {"consent": {**consent, "version": "old"}},
                        {"consent": {**consent, "language": "xx"}}):
            refused = self.client.post("/api/register", json={**creds, **invalid})
            self.assertEqual((refused.status_code, refused.json()["detail"]), (400, "consent_required"))
        server._attempts.clear()
        reg = self.client.post("/api/register", json={**creds, "consent": consent})
        self.assertEqual(reg.status_code, 200)
        self.assertEqual(self.client.post("/api/register", json={**creds, "consent": consent}).status_code, 409)
        self.assertEqual(self.client.post("/api/login", json={**creds, "password": "bad"}).status_code, 401)
        login = self.client.post("/api/login", json=creds)
        self.assertEqual(login.status_code, 200)
        auth = {"Authorization": "Bearer " + login.json()["token"]}
        self.assertFalse(self.client.get("/api/me", headers=auth).json()["premium"])
        self.assertEqual(self.client.get("/api/premium", headers=auth).status_code, 402)
        self.assertIn(self.client.get("/api/admin/overview", headers=auth).status_code, (401, 403))
        self.assertEqual(self.client.get("/api/premium", headers={"Authorization": "Bearer invalid"}).status_code, 401)
        self.assertIn("week", self.client.get("/api/plans").json()["plans"])
        mock_invoice = {"id": "test-invoice", "invoice_url": "https://payments.example.test/invoice"}
        with patch.object(server, "np_min_usd", return_value=0), patch.object(server, "np_create_invoice", return_value=mock_invoice) as invoice:
            with patch.object(server, "np_min_usd") as minimum:
                rejected = self.client.post("/api/pay", json={"plan": "week"}, headers=auth)
                self.assertEqual((rejected.status_code, rejected.json()["detail"]), (400, "consent_required"))
                minimum.assert_not_called()
                invoice.assert_not_called()
            payment = self.client.post("/api/pay", json={"plan": "week", "consent": consent}, headers=auth)
            self.assertEqual(payment.status_code, 200)
            invoice.assert_called_once()
        with server.closing(server.db()) as conn:
            for table in ("users", "payments"):
                rows = conn.execute(f"SELECT consent_at,consent_version,consent_language FROM {table}").fetchall()
                rows = [row for row in rows if row["consent_at"] is not None]
                self.assertEqual(len(rows), 1)
                self.assertRegex(rows[0]["consent_at"], r"^\d{4}-\d{2}-\d{2}T.*Z$")
                self.assertEqual(tuple(rows[0])[1:], (self.version, "ckb"))
        payload = {"order_id": payment.json()["order_id"], "payment_status": "finished",
                   "price_currency": "usd", "price_amount": invoice.call_args.args[1], "payment_id": "test-payment"}
        self.assertEqual(self.client.post("/api/ipn", json=payload).status_code, 400)
        self.assertFalse(self.client.get("/api/me", headers=auth).json()["premium"])
        signature = hmac.new(SECRET.encode(), server.js_stringify(payload).encode(), hashlib.sha512).hexdigest()
        first_until = None
        for _ in range(2):
            self.assertEqual(self.client.post("/api/ipn", json=payload, headers={"x-nowpayments-sig": signature}).status_code, 200)
            until = self.client.get("/api/me", headers=auth).json()["until"]
            self.assertIsNotNone(until)
            if first_until is not None:
                self.assertEqual(until, first_until)
            first_until = until
        premium = self.client.get("/api/premium", headers=auth)
        self.assertEqual(premium.status_code, 200)
        self.assertEqual(premium.headers["cache-control"], "no-store")
        self.assertIn(MARKER, premium.text)
        for url in ("/", "/data.json", "/api/live", f"/match/{self.match_id}", "/sitemap.xml",
                    league_seo.path("en", self.data["matches"][0]["league"])):
            self.assertNotIn(MARKER, self.client.get(url, headers=auth).text)

    def test_compression_and_script_encoding(self):
        self.assertNotIn("<", seo.script_json({"team": "</script>"}))
        with self.client.stream("GET", "/", headers={"accept-encoding": "gzip"}) as response:
            self.assertEqual(response.headers["content-encoding"], "gzip")
            body = b"".join(response.iter_raw())
            self.assertLess(len(body), len(gzip.decompress(body)) // 2)
