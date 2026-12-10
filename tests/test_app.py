import unittest, tempfile
from pathlib import Path
import app

class AdaptTwinTests(unittest.TestCase):
    def setUp(self):
        self.old = app.DB
        self.tmp = tempfile.TemporaryDirectory()
        app.DB = Path(self.tmp.name) / 'test.db'
        app.init_db()
    def tearDown(self):
        app.DB = self.old
        self.tmp.cleanup()
    def test_seed_is_named_and_demo_events_are_reviewed(self):
        c=app.connect()
        d=app.dashboard(c)
        self.assertIn('Filler 2',[x['id'] for x in d['assets']])
        self.assertEqual(d['quality']['needs_review'],0)
        self.assertGreater(d['quality']['rows'],0)
        self.assertTrue(d['assets'][0]['confidence'])
        c.close()
    def test_quality_marks_new_event_pending(self):
        c=app.connect(); c.execute("insert into events(asset,occurred_at,duration_min,cause,reviewed) values(?,?,?,?,0)",('Filler 2','2026-12-10T09:00',8,'Test stop')); c.commit()
        self.assertEqual(app.data_quality(c)['needs_review'],1)
        c.close()
    def test_risk_is_index_not_probability(self):
        c=app.connect(); d=app.dashboard(c)
        for a in d['assets']:
            self.assertLessEqual(a['score'],96)
            self.assertIn(a['level'],['High','Watch','Stable'])
            self.assertNotIn('probability',a)
        c.close()

if __name__=='__main__': unittest.main()
