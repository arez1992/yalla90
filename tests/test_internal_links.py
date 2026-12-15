import http.server
import threading
import unittest
from unittest.mock import patch

from tests.test_club_pwa import ClubPwaRoutes, DATA
from tests.test_compare import PROFILES, LEADERS
from tests.test_analysis_center import ROWS

import compare
import internal_links as IL
import server
import stats_centre


class Linkify(unittest.TestCase):
    def test_first_mention_only_and_budget(self):
        ents = [("Real Madrid", "/team/541-real-madrid"), ("Barcelona", "/team/529-barcelona"), ("Madrid", "/x")]
        st = {"used": set(), "left": 6, "self": None}
        a = IL.linkify("Real Madrid beat Barcelona. Real Madrid lead.", ents, st)
        self.assertEqual(a.count('href="/team/541-real-madrid"'), 1)      # first mention only
        self.assertEqual(a.count('href="/team/529-barcelona"'), 1)
        self.assertNotIn('href="/x"', a)                                   # the longer name wins, no nested links
        b = IL.linkify("Barcelona again.", ents, st)                      # shared state across paragraphs
        self.assertNotIn("<a", b)
        st2 = {"used": set(), "left": 1, "self": None}
        c = IL.linkify("Real Madrid and Barcelona", ents, st2)
        self.assertEqual(c.count("<a "), 1)                                # budget respected
        st3 = {"used": set(), "left": 6, "self": "/team/541-real-madrid"}
        self.assertNotIn("541", IL.linkify("Real Madrid", ents, st3))     # never links to the page itself

    def test_text_is_escaped(self):
        out = IL.linkify("<b>Barcelona</b> & co", [("Barcelona", "/t")])
        self.assertIn("&lt;b&gt;", out)
        self.assertIn('<a class="il" data-ln="text" href="/t">Barcelona</a>', out)

    def test_route_key_and_order(self):
        self.assertEqual(IL.route_key("/lang/ku/analysis/team/50"), "analysis/team")
        self.assertEqual(IL.route_key("/market"), "market")
        self.assertEqual(IL.route_key("/"), "home")
        with patch.dict(IL._W, {"weights": {"market": 9, "analysis/team": 3}}):
            items = [("a", "/analysis/competition/39"), ("b", "/analysis/team/1"), ("c", "/market")]
            self.assertEqual([x[0] for x in IL.order(items, lambda x: x[1])], ["c", "b", "a"])

    def test_audit_finds_broken_and_orphans(self):
        pages = {"/": '<a href="/a">a</a><a href="/missing">m</a><a href="https://other.test/x">x</a>',
                 "/a": '<a href="/">home</a>',
                 "/sitemap.xml": "<urlset><url><loc>https://example.test/a</loc></url><url><loc>https://example.test/lonely</loc></url></urlset>",
                 "/lonely": "<p>no links in</p>"}

        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                body = pages.get(self.path)
                self.send_response(200 if body is not None else 404)
                self.send_header("content-type", "application/xml" if self.path.endswith(".xml") else "text/html")
                self.end_headers()
                self.wfile.write((body or "").encode())

            def log_message(self, *a):
                pass
        srv = http.server.HTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            r = IL.audit(f"http://127.0.0.1:{srv.server_port}", "https://example.test", ["/"])
        finally:
            srv.shutdown()
        self.assertEqual(r["broken_n"], 1)
        self.assertEqual(r["broken"][0]["path"], "/missing")
        self.assertEqual(r["broken"][0]["from"], "/")
        self.assertEqual(r["orphans"], ["/lonely"])


class Routes(ClubPwaRoutes):
    def setUp(self):
        stats_centre._CACHE.clear()
        for p in (patch("league_seo.season_history", lambda lid, meta: (2026, ROWS if str(lid) == "39" else [])),
                  patch.object(compare, "data", lambda: (PROFILES, LEADERS))):
            p.start()
            self.addCleanup(p.stop)

    def test_club_page_has_topic_cluster(self):
        r = self.client.get("/team/50-manchester-city")
        self.assertEqual(r.status_code, 200)
        self.assertIn("Everything about Manchester City on YALLA90", r.text)
        self.assertIn('data-ln="hub" href="/analysis/team/50"', r.text)
        self.assertIn('href="/analysis/competition/39"', r.text)
        self.assertNotIn("/analysis/tactics/50", r.text)          # no provider statistics cached: no tactics link
        self.assertIn("/api/ln", r.text)

    def test_beacon_and_admin(self):
        ok = self.client.post("/api/ln", json={"v": ["hub", "bogus"], "c": "hub", "to": "/lang/ku/analysis/team/50"},
                              headers={"user-agent": "Mozilla/5.0"})
        self.assertEqual(ok.status_code, 204)
        with server.closing(server.db()) as c:
            got = dict(c.execute("SELECT kind, SUM(n) FROM metric_counts WHERE kind LIKE 'ilink%' GROUP BY kind").fetchall())
        self.assertEqual(got, {"ilink_view": 1, "ilink_click": 1, "ilink_to": 1})
        self.assertEqual(self.client.get("/api/admin/links").status_code, 401)
        with server.closing(server.db()) as c, c:
            uid = c.execute("INSERT INTO users(email,pw,created,is_admin) VALUES(?,?,?,1)",
                            (f"adm{id(self)}@example.test", "x", server.iso(server.now_utc()))).lastrowid
        j = self.client.get("/api/admin/links", headers={"Authorization": "Bearer " + server.make_token(uid)}).json()
        self.assertIsNone(j["audit"])
        hub = next(r for r in j["stats"]["contexts"] if r["ctx"] == "hub")
        self.assertEqual((hub["views"], hub["clicks"], hub["ctr"]), (1, 1, 100.0))


if __name__ == "__main__":
    unittest.main()
