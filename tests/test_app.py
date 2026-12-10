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
    def test_oee_is_derived_from_shift_records(self):
        c=app.connect(); d=app.dashboard(c)
        self.assertEqual(d['summary']['production_rows'],21)
        self.assertGreater(d['summary']['availability'],0)
        self.assertGreater(d['summary']['performance'],0)
        self.assertGreater(d['summary']['quality_rate'],0)
        self.assertAlmostEqual(d['summary']['oee'],round(d['summary']['availability']*d['summary']['performance']*d['summary']['quality_rate']/10000,1),places=1)
        c.close()
    def test_timezone_timestamps_are_normalized(self):
        self.assertEqual(app.normalize_time('2026-12-10T12:00:00+05:30'),'2026-12-10T06:30')
        self.assertEqual(app.normalize_time('2026-12-10T06:30:00Z'),'2026-12-10T06:30')
    def test_quality_flags_missing_repair_action(self):
        c=app.connect(); c.execute("insert into events(asset,occurred_at,duration_min,cause,action,reviewed) values(?,?,?,?,?,1)",('Filler 2','2026-12-10T09:00',8,'Test stop','')); c.commit()
        q=app.data_quality(c)
        self.assertEqual(q['missing_required'],1)
        self.assertGreater(q['flagged'],0)
        c.close()
    def test_imported_records_are_reviewable(self):
        c=app.connect()
        c.execute("insert into events(asset,occurred_at,duration_min,cause,action,reviewed) values(?,?,?,?,?,0)",('Filler 2',app.normalize_time('2026-12-10T09:00:00+05:30'),8,'Test stop',''))
        c.commit()
        self.assertEqual(app.data_quality(c)['needs_review'],1)
        c.close()

if __name__=='__main__': unittest.main()
