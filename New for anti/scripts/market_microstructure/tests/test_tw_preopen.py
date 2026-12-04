#!/usr/bin/env python3
"""Contract tests for the US -> Taiwan pre-open engine and its publisher."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import publish_tw_preopen as pub  # noqa: E402
import us_to_tw_preopen as eng  # noqa: E402

TZ = {'twii': 'Asia/Taipei', 'tsmc': 'Asia/Taipei', 'mediatek': 'Asia/Taipei', 'honhai': 'Asia/Taipei',
      'usdtwd': 'Europe/London'}
HOLIDAYS = {'2026-01-01': 'New Year', '2026-02-16': 'CNY', '2026-02-17': 'CNY'}


def write_prices(folder: Path, end: str, drop_tw=(), drop_us=()) -> None:
    rng = np.random.default_rng(0)
    for key, sym in eng.SYMBOLS.items():
        tz = TZ.get(key, 'America/New_York')
        days = pd.bdate_range('2012-01-02', end)
        if tz == 'Asia/Taipei':
            days = days[~days.strftime('%Y-%m-%d').isin(list(HOLIDAYS) + list(drop_tw))]
        elif key != 'usdtwd':
            days = days[~days.strftime('%Y-%m-%d').isin(list(drop_us))]
        close = (30 if key == 'usdtwd' else 100) * np.exp(np.cumsum(rng.normal(0, 0.012, len(days))))
        opn = close * np.exp(rng.normal(0, 0.006, len(days)))
        ts = [int(pd.Timestamp(d).tz_localize(tz).replace(hour=9).tz_convert('UTC').timestamp()) for d in days]
        doc = {'chart': {'result': [{'meta': {'symbol': sym, 'dataGranularity': '1d', 'exchangeTimezoneName': tz},
                                     'timestamp': ts,
                                     'indicators': {'quote': [{'open': opn.tolist(), 'close': close.tolist()}],
                                                    'adjclose': [{'adjclose': close.tolist()}]}}]}}
        (folder / f'{key}.json').write_text(json.dumps(doc))


class TestTiming(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.px = Path(self.td.name)
        # 2026-11-26 is Thanksgiving: no US session.
        write_prices(self.px, '2026-11-30', drop_us=('2026-11-26',))
        self.frames = eng.panel(self.px)

    def tearDown(self):
        self.td.cleanup()

    def test_us_session_is_strictly_before_target(self):
        f = self.frames['twii'].dropna(subset=['U', 'U0'])
        self.assertTrue((f['U'] < f.index).all())
        self.assertTrue((f['U0'] < f['S']).all())

    def test_us_holiday_gives_zero_move(self):
        row = self.frames['twii'].loc['2026-11-27']
        self.assertEqual(str(row['U'].date()), '2026-11-25')
        self.assertEqual(str(row['U0'].date()), '2026-11-25')
        self.assertEqual(row['sox'], 0.0)

    def test_taiwan_holiday_spans_every_us_session(self):
        # TW closed 02-16/17: target 02-18 base is 02-13, US move 02-12 -> 02-17.
        row = self.frames['twii'].loc['2026-02-18']
        self.assertEqual(str(row['S'].date()), '2026-02-13')
        self.assertEqual(str(row['U0'].date()), '2026-02-12')
        self.assertEqual(str(row['U'].date()), '2026-02-17')

    def test_features_use_only_prior_rows(self):
        # Cut every series at 11-20 (same values): earlier features must not move.
        a = self.frames['tsmc'].loc[:'2026-11-20', eng.FEATURES]
        cut = int(pd.Timestamp('2026-11-21', tz='UTC').timestamp())
        for f in self.px.glob('*.json'):
            doc = json.loads(f.read_text())
            r = doc['chart']['result'][0]
            n = sum(t < cut for t in r['timestamp'])
            r['timestamp'] = r['timestamp'][:n]
            for blk in (r['indicators']['quote'][0], r['indicators']['adjclose'][0]):
                for k in blk:
                    blk[k] = blk[k][:n]
            f.write_text(json.dumps(doc))
        b = eng.panel(self.px)['tsmc'].loc[:'2026-11-20', eng.FEATURES]
        pd.testing.assert_frame_equal(a, b)


class TestPublisher(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.px = Path(self.td.name) / 'px'
        self.px.mkdir()
        write_prices(self.px, '2026-11-30')
        self.model, _ = eng.train(self.px, '2026-09-30')
        self.archive = Path(self.td.name) / 'archive'

    def tearDown(self):
        self.td.cleanup()

    def run_at(self, now, prev=None):
        return pub.run(self.px, self.model, pd.Timestamp(now), prev, HOLIDAYS, self.archive, 'test')

    def test_live_before_open_pending_before_us_close(self):
        # 2026-12-01 07:05 KST: US 11-30 closed at 21:00 UTC; target 12-01 is live.
        write_prices(self.px, '2026-11-30')
        hist, disp, rep = self.run_at('2026-11-30T22:05Z')
        self.assertEqual(disp['latest']['status'], 'research_preopen_forecast')
        self.assertEqual(disp['latest']['target_date'], '2026-12-01')
        self.assertTrue((self.archive / '2026-12-01').exists())
        # Same day 02:00 KST: US still open -> pending, latest is a replay.
        hist2, disp2, _ = self.run_at('2026-11-30T17:00Z')
        self.assertEqual(disp2['next']['status'], 'pending')
        self.assertEqual(disp2['latest']['status'], 'retrospective_replay')

    def test_first_live_record_wins(self):
        _, d1, _ = self.run_at('2026-11-30T22:05Z')
        rec = json.loads(next(self.archive.glob('2026-12-01/*/first.json')).read_text())
        self.assertEqual(rec['as_of'], d1['latest']['as_of'])
        hist, d2, _ = self.run_at('2026-11-30T23:30Z')
        self.assertEqual(d2['latest']['as_of'], rec['as_of'])

    def test_replays_are_out_of_sample_and_settled(self):
        hist, _, _ = self.run_at('2026-11-30T22:05Z')
        replays = [r for r in hist['rows'] if r['kind'] == 'replay']
        self.assertTrue(replays)
        self.assertTrue(all(r['date'] > self.model['trained_through'] for r in replays))
        self.assertTrue(all(r.get('actual') for r in replays))
        self.assertGreater(hist['forward_score']['replay']['twii']['opening']['n'], 0)
        self.assertEqual(hist['forward_score']['live']['twii']['opening']['n'], 0)

    def test_typhoon_day_is_no_session(self):
        write_prices(self.px, '2026-11-30', drop_tw=('2026-11-25',))
        prev = {'schema_version': pub.HIST_SCHEMA,
                'rows': [{'date': '2026-11-25', 'kind': 'live', 'as_of': '2026-11-24T22:05:00+00:00',
                          'p': {'twii': {'opening': .6, 'closing': .6}}}]}
        hist, _, _ = self.run_at('2026-11-30T22:05Z', prev)
        row = next(r for r in hist['rows'] if r['date'] == '2026-11-25')
        self.assertEqual(row['actual'], {'status': 'no_session'})

    def test_model_tamper_rejected(self):
        bad = json.loads(json.dumps(self.model))
        bad['models']['twii']['opening']['intercept'] += 1
        with self.assertRaises(ValueError):
            pub.run(self.px, bad, pd.Timestamp('2026-11-30T22:05Z'), None, HOLIDAYS, None, 'test')


class TestFrozenArtifact(unittest.TestCase):
    def test_committed_model_digest(self):
        m = json.loads(eng.MODEL.read_text())
        eng.check_model(m)
        self.assertEqual(m['trained_through'], '2026-09-30')
        self.assertEqual(m['features'], eng.FEATURES)


if __name__ == '__main__':
    unittest.main()
