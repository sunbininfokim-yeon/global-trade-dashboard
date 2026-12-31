"""Prevent site status and abatement estimates from being mistaken for actual output."""
import unittest
from monthly import APP, packet
import json


class WellEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=json.loads((APP/'public/data/ccus_ep.json').read_text())
        cls.rows={a['name']:a for a in cls.data['areas']}

    def test_closed_bore_can_have_positive_result(self):
        a=self.rows['9/6-1']
        self.assertEqual(a['raw'],'P&A')
        self.assertEqual(a['status'],'suitable')
        self.assertIsNotNone(a['result'])

    def test_results_over_stale_register(self):
        a=self.rows['25/9-5 S']
        self.assertEqual(a['status'],'dry')
        self.assertIn('물이 차',a['reason'])
        self.assertEqual(a['result']['date'],'2026-12-23')

    def test_distinct_records_and_geography(self):
        rows=self.data['areas']
        self.assertEqual(len(rows),len({a['id'] for a in rows}))
        self.assertEqual(self.rows['31/5-A-7 AH']['pos'],self.rows['31/5-7']['pos'])
        self.assertNotEqual(self.rows['31/5-A-7 AH']['status'],self.rows['31/5-7']['status'])
        for a in rows:
            if a['iso']!='NOR':
                continue
            x,y=a['pos']
            self.assertTrue(-4<x<29 and 55<y<74)
            if a.get('permit'):
                self.assertIn(a['name'],a['permit']['wells'])

    def test_co2_use(self):
        for a in self.data['areas']:
            self.assertEqual('co2' in a, a['theme']=='ccus', a['id'])
        # Raising oil output is not product conversion, and an unproven use stays unknown.
        self.assertEqual(self.rows['Petra Nova West Ranch']['co2']['use'],'eor')
        self.assertEqual(self.rows['포항제철소 CO₂ 재투입 실증']['co2']['use'],'process')
        self.assertEqual(self.rows['30-30 Gas Plant']['co2']['use'],'storage')
        self.assertEqual(self.rows['보령화력 습식 포집']['co2']['use'],'unknown')

    def test_ccu_projects(self):
        rows=[a for a in self.data['areas'] if 'output' in a]
        self.assertEqual(sum(a['co2']['use']=='product' for a in rows),9)
        for a in rows:
            # Capacity must never read as a result, nor a city point as a plant.
            self.assertNotIn('metric',a)
            self.assertIn(a['output']['kind'],('설비 용량','실적','사업자가 밝힌 연간 공급 규모'))
            if a.get('pos'):
                self.assertTrue(a['approx'] and '시설 위치 아님' in a['basis'],a['id'])

    def test_month(self):
        d=packet(self.data,'2026-12')
        self.assertIn('34/10-56 S',[a['name'] for a in d['candidates']])
        # EEX and KRX prices need a redistribution licence; they must not come back.
        self.assertNotIn('markets',self.data)
        a=self.data['abatement']
        self.assertIn('전망',a['scope'])
        self.assertAlmostEqual(a['net_mt'],a['stored_mt']-a['emitted_mt'],places=1)
