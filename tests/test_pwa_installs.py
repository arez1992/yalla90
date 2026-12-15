from tests.test_revenue import RevenueTests

import server


class PwaInstalls(RevenueTests):
    def test_counts_and_admin(self):
        ua = {"user-agent": "Mozilla/5.0 (iPhone)"}
        for body in ({"e": "launch", "p": "ios", "first": True}, {"e": "launch", "p": "ios", "first": False},
                     {"e": "launch", "p": "android", "first": True}, {"e": "installed", "p": "android"},
                     {"e": "prompt", "p": "android"}, {"e": "accepted", "p": "android"}, {"e": "bogus", "p": "ios"}):
            self.assertEqual(self.client.post("/api/pwa/event", json=body, headers=ua).status_code, 204)
        self.assertEqual(self.client.get("/api/admin/pwa").status_code, 401)
        self.assertEqual(self.client.get("/api/admin/pwa", headers=self.member).status_code, 403)
        j = self.client.get("/api/admin/pwa", headers=self.admin).json()
        self.assertEqual(j["devices"], {"ios": 1, "android": 1, "desktop": 0})
        self.assertEqual(j["active_today"], 3)
        self.assertEqual(j["installs"]["android"], 1)
        self.assertEqual(j["prompt"], {"prompt": 1, "accepted": 1, "dismissed": 0})

    def test_client_script_reports_launches(self):
        js = self.client.get("/pwa.js").text
        self.assertIn("/api/pwa/event", js)
        self.assertIn("appinstalled", js)
        self.assertIn('pev("launch",{first})', js)
