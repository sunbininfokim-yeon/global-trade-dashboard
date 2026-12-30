"""Regression checks for cross-country evidence, facility joins and dates."""
import json
import unittest
from monthly import packet, render, APP


class International(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = APP / 'public/data/resource_monitor'
        cls.doc = json.loads((root.parent/'ccus_ep.json').read_text())
        cls.areas = {a['id']:a for a in cls.doc['areas']}
        cls.points = {p[0]:p for k in ('oil_gas','power','steel') for p in json.loads((root/'points'/(k+'.json')).read_text())}

    def test_gulf_status_and_coordinates(self):
        us = [a for k,a in self.areas.items() if k.startswith('bsee-')]
        self.assertGreaterEqual(len(us),34)
        for a in us:
            self.assertTrue(-97.3 < a['pos'][0] < -81.1 and 23.8 < a['pos'][1] < 30.3)
            self.assertNotIn(a['status'],('dry','discovery','production'))
        first = self.areas['bsee-608114079700']
        self.assertAlmostEqual(first['pos'][0],-89.93622,places=5)
        self.assertAlmostEqual(first['pos'][1],27.94147,places=5)
        p=packet(self.doc,'2026-12')
        self.assertIn('KC 340',[a['name'].split(' · ')[0] for a in p['gulf']])
        self.assertIn('멕시코만 탐사공 착수',render(self.doc,p))

    def test_actual_mass_and_scope(self):
        facilities = [a for k,a in self.areas.items() if k.startswith('epa-')]
        self.assertEqual(len(facilities),19)
        for a in facilities:
            self.assertEqual(a['metric']['kind'],'stored')
            self.assertEqual([2023,a['metric']['value']],a['annual'][0])
        site = self.areas['epa-1013810']
        self.assertEqual(site['annual'][:2],[[2023,359839.7],[2022,-16814.5]])
        power = self.areas[site['related']]
        self.assertEqual(power['facility'],'gcpt:L100000104208')
        self.assertEqual(power['related'],site['id'])
        self.assertIn(power['relation_source'],self.doc['sites'][power['facility']]['refs'])
        self.assertNotIn('metric',power)

    def test_capture_uses_report_month_and_keeps_missing_values(self):
        first=packet(self.doc,'2026-04')
        q1=next(r for r in first['records'] if r['id']=='bd3-2026Q1')
        self.assertNotIn('availability_pct',q1)
        july=packet(self.doc,'2026-07')
        report=render(self.doc,july)
        self.assertIn('67.16%',report)
        self.assertIn('405 tCO₂/GWh',report)
        self.assertIn('정기 정비',report)
        self.assertNotIn('94.7%',report)
        self.assertNotIn('정기 정비',render(self.doc,packet(self.doc,'2026-06')))

    def test_map_scope(self):
        # Product plants (ccu.json) are chosen worldwide; test_areas.py covers them.
        rows = [a for a in self.areas.values() if 'output' not in a]
        self.assertEqual({a['iso'] for a in rows},set('USA NOR AUS BRA CAN GBR IDN MYS JPN KOR'.split()))
        self.assertEqual({a['id'] for a in rows if not a.get('pos')},{'au-ctsco','asia-donghae'})
        for a in rows:
            if a.get('facility'):
                p = self.points[a['facility']]
                self.assertEqual(p[2:5],[a['iso'],*a['pos']])
                self.assertIn(p[0],self.doc['sites'])
        for key, label in [('au-gorgon','Gorgon'),('au-pavo','Pavo'),('au-angel','Angel'),
                           ('au-scarborough','Scarborough'),('us-maddog','Mad Dog'),('us-shenzi','Shenzi North')]:
            self.assertTrue(self.points[self.areas[key]['facility']][1].startswith(label))

    def test_historical_project(self):
        self.assertEqual(self.areas['au-ctsco']['status'],'rejected')
        self.assertNotIn('metric',self.areas['au-angel'])
        self.assertIn('파보 유전',render(self.doc,packet(self.doc,'2022-03')))
        self.assertNotIn(self.areas['au-pavo'],packet(self.doc,'2026-12')['candidates'])
