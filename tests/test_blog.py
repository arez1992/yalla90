import os, tempfile, unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
import blog, server

BODY = ("## Why it matters\n\n" + "Arsenal defend deep and press in short bursts. " * 60
        + "\n\n- Point one with **bold**\n- [Table](/analysis/competition/39)\n\n<script>alert(1)</script> [x](javascript:alert(1))")


class Blog(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(); cls.addClassCleanup(cls.tmp.cleanup)
        e = patch.dict(os.environ, {"DISABLE_SCHEDULER": "1", "DISABLE_GEO": "1", "DISABLE_LIVE": "1", "BLOG_AUTHOR": "Arez Ali"})
        e.start(); cls.addClassCleanup(e.stop)
        st = patch.multiple(server, DB_PATH=str(Path(cls.tmp.name) / "t.db"), SECRET_KEY="s" * 40,
                            PUBLIC_INDEX=str(Path(cls.tmp.name) / "index.html"), ADMIN_EMAIL="admin@example.test")
        st.start(); cls.addClassCleanup(st.stop)
        ctx = TestClient(server.app, headers={"user-agent": "Mozilla/5.0 Chrome/159.0.0.0"}, follow_redirects=False)
        cls.client = ctx.__enter__(); cls.addClassCleanup(ctx.__exit__, None, None, None)
        with closing(server.db()) as c, c:
            a = c.execute("INSERT INTO users(email,pw,created,is_admin) VALUES(?,?,?,1)",
                          ("admin@example.test", server.hash_pw("x-synthetic"), server.iso(server.now_utc()))).lastrowid
            u = c.execute("INSERT INTO users(email,pw,created) VALUES(?,?,?)",
                          ("fan@example.test", server.hash_pw("x-synthetic"), server.iso(server.now_utc()))).lastrowid
        cls.admin = {"Authorization": "Bearer " + server.make_token(a)}
        cls.fan = {"Authorization": "Bearer " + server.make_token(u)}

    def test_render_is_safe(self):
        h = blog.render_body(BODY)
        self.assertIn("<h2>Why it matters</h2>", h); self.assertIn("<strong>bold</strong>", h)
        self.assertIn('<a href="/analysis/competition/39">Table</a>', h)
        self.assertNotIn("<script>", h); self.assertNotIn("javascript:", h)

    def test_admin_only_short_refused_then_published_under_owner_name(self):
        self.assertEqual(self.client.post("/api/admin/blog", headers=self.fan, json={"title": "Hello world"}).status_code, 403)
        r = self.client.post("/api/admin/blog", headers=self.admin, json={"title": "Too short", "body": "tiny", "status": "published"})
        self.assertEqual(r.status_code, 400)
        r = self.client.post("/api/admin/blog", headers=self.admin,
                             json={"title": "Arsenal's new defence", "lang": "en", "summary": "How it works", "body": BODY, "status": "published"})
        self.assertEqual(r.status_code, 200, r.text)
        slug = r.json()["post"]["slug"]
        page = self.client.get("/blog/" + slug)
        self.assertEqual(page.status_code, 200)
        self.assertIn("Arez Ali", page.text); self.assertIn('"@type":"Article"', page.text)
        self.assertIn(slug, self.client.get("/blog").text)
        self.assertIn(slug, self.client.get("/sitemap-blog.xml").text)
        self.assertEqual(self.client.get("/lang/ku/blog/" + slug).status_code, 301)     # one language per article
        self.assertEqual(self.client.get("/blog/not-there").status_code, 404)

    def test_draft_not_public(self):
        r = self.client.post("/api/admin/blog", headers=self.admin, json={"title": "Secret draft", "lang": "en", "body": "x"})
        self.assertEqual(self.client.get("/blog/" + r.json()["post"]["slug"]).status_code, 404)

    def test_one_click_full_article(self):
        import transfers, json as j
        art = {"title": "Who wins the title?", "summary": "A look at the race.", "tags": "Premier League",
               "body": "## Intro\n\n" + "The race is tight this season. " * 80}
        with patch.object(transfers, "ai_call", return_value="```json\n" + j.dumps(art) + "\n```") as call:
            r = self.client.post("/api/admin/blog/ai", headers=self.admin, json={"mode": "full", "lang": "en", "topic": ""})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["article"]["title"], "Who wins the title?")
        self.assertIn("Choose yourself", call.call_args[0][1])                # no topic: AI picks one from site data
        with patch.object(transfers, "ai_call", return_value="not json"):
            self.assertEqual(self.client.post("/api/admin/blog/ai", headers=self.admin, json={"mode": "full"}).status_code, 502)
        self.assertEqual(self.client.post("/api/admin/blog/ai", headers=self.fan, json={"mode": "full"}).status_code, 403)

    def test_ai_prompt_rules(self):
        p = blog.ai_prompt("draft", "ku", "Arsenal", "", "Arez")
        self.assertIn("کوردی", p); self.assertIn("never invent", p); self.assertIn("[ADD:", p); self.assertIn("No betting", p)


class FreeMode(unittest.TestCase):
    """The free site: predictions for everyone without an account, no way to pay."""
    def test_free_site(self):
        c = Blog.client
        with patch.object(server, "free_mode", return_value=True):
            p = c.get("/api/plans").json()
            self.assertTrue(p["free"]); self.assertFalse(p["payments"]); self.assertFalse(p["paypal"])
            self.assertEqual(c.post("/api/pay", headers=Blog.fan, json={"plan": "week"}).status_code, 410)
            self.assertEqual(c.post("/api/pay/paypal", headers=Blog.fan, json={"plan": "week"}).status_code, 410)
            self.assertNotEqual(c.get("/api/premium").status_code, 401)          # no account needed
        with patch.object(server, "free_mode", return_value=False):
            self.assertEqual(c.get("/api/premium").status_code, 401)
            self.assertFalse(c.get("/api/plans").json()["free"])


if __name__ == "__main__":
    unittest.main()
