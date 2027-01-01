import copy
import datetime as dt
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build as B  # noqa: E402
import refresh as R  # noqa: E402

DOC = json.loads(B.OUT.read_text(encoding='utf8'))
BD3 = lambda period: dict(sources=[dict(id='bd3-x', period=period)])


class Refresh(unittest.TestCase):
    def test_missing_page_answered_as_found(self):
        self.assertFalse(R.is_page('200', '<head><title>\n 404 \n</title></head>'))
        self.assertFalse(R.is_page('404', ''))
        self.assertTrue(R.is_page('200', '<title>BD3 Status Update: Q4 2026</title>'))
        with self.assertRaises(ValueError):
            R.is_page('503', '')

    def test_next_quarter_needs_to_have_ended_and_to_be_published(self):
        yes, no = (lambda u: True), (lambda u: False)
        self.assertEqual(R.latest(BD3('2026-Q3'), dt.date(2026, 12, 31), yes), '2026Q3')
        self.assertEqual(R.latest(BD3('2026-Q3'), dt.date(2027, 1, 1), no), '2026Q3')
        self.assertEqual(R.latest(BD3('2026-Q3'), dt.date(2027, 1, 20), yes), '2026Q4')
        self.assertEqual(R.latest(BD3('2026-Q4'), dt.date(2027, 7, 20), yes), '2027Q2')

    def test_fourth_quarter_page_is_filed_under_the_next_year(self):
        asked = []
        R.latest(BD3('2026-Q3'), dt.date(2027, 1, 20), lambda u: asked.append(u))
        self.assertTrue(asked[0].endswith('/2027/bd3-status-update-q4-2026'))

    def test_download_times_alone_are_not_a_change(self):
        new = copy.deepcopy(DOC)
        new['receipts'] = {}
        new['areas'].reverse()
        for a in new['areas']:
            a['sync'] = '2030-01-01'
        self.assertEqual(R.substance(new), R.substance(DOC))
        new['areas'][0]['status'] = 'other'
        self.assertNotEqual(R.substance(new), R.substance(DOC))

    def test_summary_names_what_moved(self):
        new = copy.deepcopy(DOC)
        well = next(a for a in new['areas'] if a['status'] == 'drilling')
        well['status'] = 'dry'
        self.assertIn(f"- {well['name']} · 시추 중 → 건공", R.summary(DOC, new))

    def test_every_status_has_a_korean_name(self):
        self.assertLessEqual({a['status'] for a in DOC['areas'] if a['id'].isdigit()}, set(R.STATUS))


if __name__ == '__main__':
    unittest.main()
