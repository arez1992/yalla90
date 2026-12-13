import tempfile
import unittest
from pathlib import Path

from corporate import core, daily, headquarters


class DailyManagers(unittest.TestCase):
    def setUp(self):
        self.store = core.Store(Path(tempfile.mkdtemp(dir="/dev/shm")) / "corporate-v1.sqlite")

    def add(self, db, role, title, state="completed"):
        ident = core.create_task(db, {"role": role, "title": title, "objective": "x", "sources": []}, "test", occurrence=title + role + state)
        db.execute("UPDATE tasks SET state=?,updated=? WHERE id=?", (state, core.stamp(), ident))
        return ident

    def test_ranking_collaboration_and_feed(self):
        with self.store.open() as db, core.atomic(db):
            self.add(db, "EDITOR", "Social · draft-created")
            self.add(db, "EDITOR", "Daily editorial plan")
            self.add(db, "QA", "Social · validated")
            self.add(db, "CTO", "Daily technology and reliability review", "failed")
            db.execute("INSERT OR REPLACE INTO social_accounts(platform,mode) VALUES('facebook','disabled')")
            db.execute("INSERT INTO social_events VALUES('e','verified_result','{}',?)", (core.stamp(),))
            db.execute("INSERT INTO social_posts(id,event,platform,language,campaign,caption,hashtags,fingerprint,due,state,created,updated) "
                       "VALUES('p','e','facebook','ku','c','x','[]','f',?,'scheduled',?,?)", (core.stamp(), core.stamp(), core.stamp()))
            db.execute("INSERT INTO social_moves(post,previous_role,next_role,stage,task,stamp,actor) VALUES('p','EDITOR','QA','validated',NULL,?,'t')", (core.stamp(),))
        with self.store.open() as db:
            r = daily.report(db)
            snap = headquarters.snapshot(db)
        self.assertEqual(r["top"]["role"], "EDITOR")
        self.assertEqual(r["roles"][0]["completed"], 2)
        self.assertEqual(r["links"], [{"src": "EDITOR", "dst": "QA", "count": 1, "src_name": "نووسەران", "dst_name": "کوالیتی"}])
        self.assertEqual(r["totals"]["failed"], 1)
        self.assertEqual(r["totals"]["posts_done"], 1)
        self.assertIn("پۆستێکی نووسی", [w["text"] for w in r["roles"][0]["work"]])
        self.assertIn(r["collaboration"]["verdict"], ("باش", "مامناوەند", "لاواز"))
        self.assertIn("BD", r["idle"])
        self.assertTrue(snap["feed"])
        editor = next(o for o in snap["offices"] if o["role"] == "EDITOR")
        self.assertEqual(editor["today"], 2)


if __name__ == "__main__":
    unittest.main()
