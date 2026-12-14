import json
import os
import sqlite3
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

from cryptography.fernet import Fernet

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import transfers  # noqa: E402
from corporate import core  # noqa: E402

NOW = datetime(2026, 12, 14, 9, 0, tzinfo=timezone.utc)
DATA = {"teams": {"40": ["Liverpool", "", "", "", "https://media.api-sports.io/football/teams/40.png"],
                  "541": ["Real Madrid", "", "", "", "https://media.api-sports.io/football/teams/541.png"]}}
SKY = b"""<?xml version="1.0"?><rss version="2.0"><channel><title>Sky</title>
<item><title>Real Madrid agree deal to sign Liverpool defender for 45m</title><link>https://www.skysports.com/a1</link>
<pubDate>Sun, 13 Dec 2026 20:00:00 GMT</pubDate><description>&lt;p&gt;Talks advanced, medical next week.&lt;/p&gt;</description></item>
<item><title>Arteta on Saka fitness</title><link>https://www.skysports.com/a2</link><pubDate>Sun, 13 Dec 2026 20:00:00 GMT</pubDate></item>
</channel></rss>"""
ESPN = b"""<?xml version="1.0"?><rss version="2.0"><channel><title>ESPN</title>
<item><title>Liverpool defender close to Real Madrid move</title><link>https://www.espn.com/b1</link>
<pubDate>Sun, 13 Dec 2026 21:00:00 GMT</pubDate></item></channel></rss>"""
EVIL = b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaa">]><rss><channel><item><title>&a; transfer</title></item></channel></rss>'


def written(n_figure="45"):
    lang = {l: {"headline": f"Defender heads to Real Madrid ({n_figure}m)", "body": ["According to Sky Sports and ESPN, ...", "b", "c"]}
            for l in transfers.LANGS}
    return json.dumps({"stories": [{"items": ["ID1", "ID2"], "player": "Joe Defender", "from": "Liverpool", "to": "Real Madrid",
                                    "status": "official", "fee": "45m", "lang": lang}]})


class TransferDesk(unittest.TestCase):
    def setUp(self):
        self.env = mock.patch.dict(os.environ, {"CORPORATE_ENCRYPTION_KEY": Fernet.generate_key().decode()})
        self.env.start()
        folder = Path(tempfile.mkdtemp(dir="/dev/shm"))
        self.c = sqlite3.connect(folder / "site.db")
        self.c.row_factory = sqlite3.Row
        self.store = core.Store(folder / "corporate-v1.sqlite")
        transfers.ensure(self.c)

    def tearDown(self):
        self.env.stop()

    def feeds(self, url):
        return {"https://www.skysports.com/rss/11095": SKY, "https://www.espn.com/espn/rss/soccer/news": ESPN}.get(url, EVIL)

    def test_collects_only_transfer_headlines_and_rejects_dtd(self):
        added, reached = transfers.collect_press(self.c, DATA, self.feeds, now=NOW)
        self.assertEqual((added, reached), (2, len(transfers.SOURCES)))
        rows = self.c.execute("SELECT source,clubs FROM transfer_press ORDER BY source").fetchall()
        self.assertEqual([r["source"] for r in rows], ["ESPN", "Sky Sports"])
        self.assertIn("Real Madrid", rows[1]["clubs"])
        self.assertEqual(transfers.parse_feed(EVIL, "x"), [])

    def ids(self):
        return [r[0] for r in self.c.execute("SELECT id FROM transfer_press ORDER BY source DESC")]

    def test_editor_story_passes_qa_and_is_downgraded_without_official_wording(self):
        transfers.collect_press(self.c, DATA, self.feeds, now=NOW)
        a, b = self.ids()
        call = lambda store, prompt, now: written().replace("ID1", a).replace("ID2", b)
        published, rejected = transfers.write_stories(self.c, DATA, self.store, call, NOW)
        self.assertEqual(rejected, [])
        s = transfers.stories(self.c)[0]
        self.assertEqual(s["status"], "reported")                    # two outlets, no "signs/completes"
        self.assertEqual(len(s["sources"]), 2)
        self.assertTrue(s["to_logo"].endswith("541.png"))
        html = transfers.article(s, "ku", [])
        self.assertNotIn("https://www.skysports.com/a1", html)       # outlets are credited, not linked
        self.assertIn("<b>Sky Sports</b>", html)
        self.assertIn('rel="nofollow noopener noreferrer"', html)
        self.assertTrue(transfers.path("ar", s).startswith("/lang/ar/transfers/" + s["id"] + "-"))

    def test_qa_stops_invented_figures(self):
        transfers.collect_press(self.c, DATA, self.feeds, now=NOW)
        a, b = self.ids()
        call = lambda store, prompt, now: written("90").replace("ID1", a).replace("ID2", b)
        published, rejected = transfers.write_stories(self.c, DATA, self.store, call, NOW)
        self.assertEqual(published, [])
        self.assertIn("figure not in sources", rejected[0][1][0])
        self.assertEqual(transfers.stories(self.c), [])

    def test_official_moves_from_api_football(self):
        record = [{"player": {"id": 7, "name": "Joe Defender"}, "transfers": [
            {"date": "2026-12-10", "type": "Loan", "teams": {"in": {"id": 541, "name": "Real Madrid", "logo": "r.png"},
                                                            "out": {"id": 40, "name": "Liverpool", "logo": "l.png"}}},
            {"date": "2020-01-01", "type": "Free", "teams": {"in": {"id": 541, "name": "Real Madrid"}, "out": {"id": 1, "name": "X"}}}]}]
        read = lambda endpoint, params: record if params == {"team": "541"} else []
        added = transfers.collect_official(self.c, DATA, read, NOW)
        self.assertEqual(added, [("Joe Defender", "Real Madrid")])
        s = transfers.stories(self.c)[0]
        self.assertEqual((s["status"], s["kind"]), ("official", "official"))
        self.assertIn("قەرز", s["text"]["ku"]["headline"])
        self.assertEqual(transfers.collect_official(self.c, DATA, read, NOW), [])      # no duplicates

    def test_run_records_desk_work(self):
        out = transfers.run(self.c, DATA, self.store, fetch=self.feeds, call=lambda *a: '{"stories":[]}', now=NOW,
                            read=lambda *a: [])
        self.assertEqual(out["published"], [])
        with self.store.open() as db:
            roles = {r[0] for r in db.execute("SELECT role FROM tasks WHERE title LIKE 'Transfers%'")}
        self.assertIn("CDO", roles)


if __name__ == "__main__":
    unittest.main()


class DealDetails(unittest.TestCase):
    def test_only_figures_and_words_from_the_sources_are_kept(self):
        facts = "Chelsea agree €65m fee for Osimhen on a five-year contract worth £200,000 per week. The striker, 27, is Nigerian."
        got = transfers.verified_details({"fee": "€65m", "contract": "five-year contract", "salary": "£200,000 per week",
                                          "age": "27", "nationality": "Nigerian", "clause": "€120m release clause",
                                          "position": "winger"}, facts)
        self.assertEqual(got, {"fee": "€65m", "contract": "five-year contract", "salary": "£200,000 per week", "age": "27",
                               "nationality": "Nigerian"})
