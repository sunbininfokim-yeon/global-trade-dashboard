"""Branch tests for tools/ops/resource_monitor_watch.py with stub fetchers (no network)."""
import importlib.util
import pathlib
import unittest

SPEC = importlib.util.spec_from_file_location(
    'rmw', pathlib.Path(__file__).resolve().parents[1] / 'resource_monitor_watch.py')
rmw = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(rmw)

SOURCES = {
    'goget': {'dataset': 'GEM GOGET', 'release': '2026-03', 'url': 'https://example.test/goget', 'citation': 'x'},
    'gcmt': {'dataset': 'GEM GCMT', 'release': '2026-08', 'url': 'https://example.test/gcmt', 'citation': 'x'},
    'giomt': {'dataset': 'GEM GIOMT', 'release': '2026-09', 'url': 'https://example.test/giomt', 'citation': 'x (V1)'},
    'gist': {'dataset': 'GEM GIST', 'release': '2026-12', 'url': 'https://example.test/gist', 'citation': 'x'},
    'icmm': {'dataset': 'ICMM', 'release': '2026-11', 'public_file': 'icmm.xlsx'},
    'mcs': {'dataset': 'USGS MCS', 'release': '2026-02', 'public_file': 'mcs.zip'},
}
PAGES = {
    'https://example.test/goget': b'<subtitle>Global Oil and Gas Extraction Tracker, March 2026 Release</subtitle>',
    'https://example.test/gcmt': b'<subtitle>Global Coal Mine Tracker, May 2027 release</subtitle>',
    'https://example.test/giomt': b'<subtitle>Global Iron Ore Mines Tracker, September 2026 release</subtitle>',
    'https://example.test/gist': b'<html>no citation</html>',
}


class Watch(unittest.TestCase):
    def test_gem_states(self):
        rows = {r['source']: r for r in rmw.check_gem(SOURCES, lambda url: PAGES[url])}
        self.assertEqual(rows['goget']['state'], 'ok')
        self.assertEqual(rows['gcmt']['state'], 'changed')          # newer month
        self.assertEqual(rows['giomt']['state'], 'changed')         # V1 dropped
        self.assertEqual(rows['gist']['state'], 'error')            # page without citation
        self.assertIn('https://example.test/gcmt', rows['gcmt']['action'])

    def test_public_states(self):
        def fetch(src):
            if src['public_file'] == 'mcs.zip':
                raise RuntimeError('timeout')
            return b'bytes'

        def verify(key, raw):
            raise ValueError(f'{key}: unexpected bytes or SHA256')

        rows = {r['source']: r for r in rmw.check_public(SOURCES, fetch, verify)}
        self.assertEqual(rows['icmm']['state'], 'changed')
        self.assertEqual(rows['mcs']['state'], 'error')

    def test_usgs_new_edition_is_change(self):
        def catalog(_s, _f):
            raise SystemExit('New USGS release, review before adoption')
        self.assertEqual(rmw.check_usgs(SOURCES, None, catalog)[0]['state'], 'changed')

    def test_report_lists_actions_and_review(self):
        rows = [{'source': 'gcmt', 'dataset': 'GEM GCMT', 'pinned': '2026-08', 'state': 'changed',
                 'detail': 'May 2027', 'action': 'do it'}]
        md = rmw.render(rows, {'mismatches': 2, 'missing_points': 1, 'invalid_coordinates': 0,
                               'by_reason': {'inside_other': 2}, 'review_required': True}, '')
        self.assertIn('갱신 검토 필요 1건', md)
        self.assertIn('do it', md)
        self.assertIn('좌표 충돌 2건', md)


if __name__ == '__main__':
    unittest.main()
