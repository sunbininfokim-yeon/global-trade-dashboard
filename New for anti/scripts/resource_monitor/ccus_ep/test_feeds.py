"""Offline checks for source provenance and the monthly review."""
import copy
from pathlib import Path
import tempfile
import unittest
import json
import feeds
from monthly import packet, APP


class Checks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads((APP/'public/data/resource_monitor/ccus_ep.json').read_text())
        cls.lookup = {s['id']:s for s in cls.doc['sources']}

    def test_archive(self):
        rows = self.doc['sources']
        self.assertEqual(len(rows), len(self.lookup))
        self.assertEqual(len(rows), len({r['url'] for r in rows}))
        self.assertEqual(set(feeds.FEEDS), {s['feed'] for s in rows if s.get('feed')})
        for r in rows:
            for fid in r['facilities']:
                self.assertIn(r['id'],self.doc['sites'][fid]['refs'])
            for key in r.get('permits',[]):
                p = self.lookup[key]
                self.assertTrue(set(p['wells']) & set(r['wells']))
                self.assertLessEqual(p['date'],r['date'])

    def test_history_is_idempotent(self):
        doc = copy.deepcopy(self.doc)
        feeds.history(self.doc,doc)
        self.assertEqual(self.doc,doc)
        next(x for x in doc['sources'] if x['id']=='rav')['date']='2026-12-03'
        feeds.history(self.doc,doc)
        self.assertEqual(len(doc['changes']), len(self.doc['changes'])+1)
        self.assertEqual(doc['changes'][-1]['added'],[])
        self.assertEqual(doc['changes'][-1]['modified'][0]['before']['date'],'2026-12-02')

    def test_dates(self):
        rav = self.lookup['rav']
        self.assertEqual(rav['date'],'2026-12-02')
        self.assertEqual(self.lookup[rav['permits'][0]]['date'],'2026-05-08')
        self.assertEqual(self.lookup['norpub']['period'],'2026-11')
        oct_rows=packet(self.doc,'2026-10')['records']
        self.assertEqual([x['value'] for x in oct_rows if x.get('metric')=='captured_tCO2'],[209781])
        self.assertNotIn(rav,packet(self.doc,'2026-02')['records'])

    def test_fail_closed(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d)/'nl.xml'
            f.write_text('<rss><channel/></rss>')
            with self.assertRaises(ValueError):
                list(feeds.parse(f.name, f))
            f.write_text('<rss><channel><item><title>Title</title><link>https://invalid.test/news/x</link>'
                         '<pubDate>Wed, 02 Dec 2026 07:12:52 Z</pubDate></item></channel></rss>')
            with self.assertRaises(ValueError):
                list(feeds.parse(f.name, f))


if __name__ == '__main__':
    unittest.main()
