"""Run with python -m unittest discover -s tests (requires httpx2)."""
import gzip
import hashlib
import hmac
import json
import os
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree

from fastapi.testclient import TestClient

import legal
import seo
import server

SECRET = "isolated-test-key-not-for-deployment"
ORIGIN = "https://yalla90.test"
MARKER = "PRIVATE_PREDICTION_TEST_MARKER"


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
                                     [(k, ORIGIN + p) for k, p in seo.alternates(match_id)])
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
                                     [(k, ORIGIN + p) for k, p in seo.alternates(legal_page=key)])
                    self.assertNotIn(MARKER, response.text)
        self.assertEqual(self.client.get("/legal/unknown").status_code, 404)
        self.assertEqual(self.client.get("/lang/ckb/legal/terms", follow_redirects=False).headers["location"],
                         "/lang/ku/legal/terms")

    def test_sitemap_and_site_endpoints(self):
        xml = ElementTree.fromstring(self.client.get("/sitemap.xml").content)
        locations = {node[0].text: node for node in xml}
        self.assertEqual(len(locations), 10 * (1 + len(seo.fixtures(self.data)) + len(legal.PAGES)))
        for url, node in locations.items():
            self.assertEqual(len(node), 12)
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
        consent = {"accepted": True, "version": legal.VERSION, "language": "ku"}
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
                self.assertEqual(len(rows), 1)
                self.assertRegex(rows[0]["consent_at"], r"^\d{4}-\d{2}-\d{2}T.*Z$")
                self.assertEqual(tuple(rows[0])[1:], (legal.VERSION, "ckb"))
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
        for url in ("/", "/data.json", "/api/live", f"/match/{self.match_id}", "/sitemap.xml"):
            self.assertNotIn(MARKER, self.client.get(url, headers=auth).text)

    def test_compression_and_script_encoding(self):
        self.assertNotIn("<", seo.script_json({"team": "</script>"}))
        with self.client.stream("GET", "/", headers={"accept-encoding": "gzip"}) as response:
            self.assertEqual(response.headers["content-encoding"], "gzip")
            body = b"".join(response.iter_raw())
            self.assertLess(len(body), len(gzip.decompress(body)) // 2)
