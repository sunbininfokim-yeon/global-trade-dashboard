"""Full refresh output must pass the release gate (2026-10-16..11-28 regression).

build_monthly.py moved off-board products into supplemental_commodities without
kg/quality annotation; validate_release.py then rejected every full refresh with
'legacy monthly invalid: bad_mass=N'. Sources are mocked; the rest of the public
assets are the committed ones.
"""
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build_monthly  # noqa: E402
import validate_release  # noqa: E402
from sources.brazil_comexstat import STEM_TO_COMMODITY  # noqa: E402
from sources.jodi_oil import PRODUCT_TO_COMMODITY, product_scope  # noqa: E402

MONTHS = [f'2025-{m:02d}' for m in range(7, 13)] + [f'2026-{m:02d}' for m in range(1, 10)]


def _jodi(product):
    return [{'month': m, 'value': 100.0 + i, 'unit': 'KTONS', **product_scope(product), 'source': 'jodi_oil'}
            for i, m in enumerate(MONTHS)]


def _brazil(stem):
    return [{'month': m, 'value': 1e6 + i, 'unit': 'kg', 'product_code': stem, 'source': 'brazil_comexstat',
             'hs_bridge': stem, 'hs_relation': 'child_ncm_to_hs4', 'measurement_basis': 'goods_net_mass',
             'comparison_scope': 'HS:' + stem, 'code_system': 'NCM'} for i, m in enumerate(MONTHS)]


class FullRefreshGateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.data = self.tmp / 'data'
        shutil.copytree(build_monthly.PUBLIC, self.data)

    def build(self):
        oil = {'available': True, 'series': {cid: {'SA': _jodi(p), 'US': _jodi(p)}
                                             for p, cid in PRODUCT_TO_COMMODITY.items()}}
        brazil = {'available': True, 'series': {c: {'BRA': _brazil(s)} for s, c in STEM_TO_COMMODITY.items()}}
        empty = {'available': False, 'series': {}}
        out = self.data / 'commodity_trade_monthly_v1.json'
        with patch('build_monthly.jodi_oil.load_export_series', return_value=oil), \
             patch('build_monthly.jodi_gas.load_lng_export_series', return_value={'available': False, 'series': {}}), \
             patch('build_monthly.brazil_comexstat.load_mineral_exports', return_value=brazil), \
             patch('build_monthly.cochilco_copper.load_copper_exports', return_value=empty), \
             patch('build_monthly.abs_metal_ore.load_iron_ore_proxy', return_value=empty), \
             patch('build_monthly.usa_ers_agri.load_us_agri_exports', return_value=empty), \
             patch('sys.argv', ['build_monthly.py', '--out', str(out), '--calendar-month', '2026-12']):
            self.assertEqual(build_monthly.main(), 0)
        return json.loads(out.read_text())

    def test_off_board_series_are_annotated(self):
        monthly = self.build()
        supplemental = {cid: block for sector in monthly['sectors'].values()
                        for cid, block in sector.get('supplemental_commodities', {}).items()}
        self.assertTrue({'gasoil_diesel', 'motor_gasoline', 'lpg', 'nickel_mattes'} <= set(supplemental))
        for cid, block in supplemental.items():
            self.assertIn('comparison_policy', block, cid)
            for country in block['countries'].values():
                self.assertIn('series_quality', country)
                for point in country['points']:
                    # History kept from the committed file has a few volume-only (KBBL) rows.
                    self.assertEqual(point['normalized']['unit'], None if point['unit'] == 'KBBL' else 'kg', cid)

    def test_fresh_build_passes_release_gate(self):
        self.build()
        self.assertEqual(validate_release.validate(self.data)['status'], 'pass')


if __name__ == '__main__':
    unittest.main()
