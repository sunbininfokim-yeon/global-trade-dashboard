import datetime as dt
import json
import unittest
from unittest.mock import patch

import refresh as engine

country = json.loads((engine.DATA / 'africa_conflicts_v1.json').read_text())['countries'][0]
now = dt.datetime(2026, 12, 27, tzinfo=dt.timezone.utc)


class WatchTests(unittest.TestCase):
    def test_alias_matching_is_bounded_and_does_not_infer_roles(self):
        self.assertIsNone(engine.classify('RDC: production de riz et agence RDFx', country))
        self.assertIsNone(engine.classify('New RDF syntax published', country))
        self.assertIsNone(engine.classify('Gomaise et ADFX', country))
        flags = engine.classify('Rutshuru : Ndeze dément avoir rejoint le M23', country)
        self.assertEqual(flags['people'], ['Jean-Baptiste Ndeze Katureve'])
        self.assertEqual(flags['actors'], ['m23'])
        self.assertEqual(flags['fronts'], ['rutshuru'])
        self.assertEqual(flags['signals'], ['소속·직위'])
        self.assertNotIn('roles', flags)

    def test_source_boundaries_and_timestamp_links(self):
        page = """<a href="/2026/12/26/x?from=abc"><b>Affrontements</b> armés en Ituri et à Sange</a>
        <a href="/2026/12/26/x">sam 26/12/2026</a>
        <a href="https://example.org/2026/12/26/b">M23 à Rubaya et à Goma</a>
        <a href="/2027/01/01/future">M23 à Rubaya et à Goma</a>"""
        rows = engine.parse('actualite', page, now.date())
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['url'], 'https://actualite.cd/2026/12/26/x')
        self.assertIn('Sange', rows[0]['title'])

    def test_rss_and_bad_formats(self):
        rss = """<rss><channel><item><link>https://news.un.org/en/story/example</link>
        <title>Violence in DR Congo</title><pubDate>Thu, 24 Dec 2026 12:00:00 +0000</pubDate>
        </item></channel></rss>"""
        row, = engine.parse('un', rss, now.date())
        self.assertEqual(row['date'], '2026-12-24')
        for data in ['<html></html>', '<!DOCTYPE html><html/>']:
            with self.assertRaises(ValueError):
                engine.parse('un', data, now.date())

    def test_rotation_partial_outage_and_expiry(self):
        old = dict(source='seven', url='https://7sur7.cd/a', title='Sange : combats signalés', date='2026-12-20')
        previous = dict(items=[old, dict(old, date='2025-12-20', url='https://7sur7.cd/b')])
        def get(key):
            if key == 'actualite':
                return '<a href="/2026/12/10/x">Masisi combats à Rubaya</a>'
            raise OSError()
        with patch('builtins.print'):
            data = engine.collect(country, previous, now, get)
            self.assertEqual([r['fronts'] for r in data['items']], [['sange'], ['masisi']])
            self.assertEqual(data['sources']['seven']['status'], 'failed')
            self.assertEqual(data['sources']['actualite']['status'], 'stale')
            with self.assertRaises(RuntimeError):
                engine.collect(country, previous, now, lambda k: '<html/>')

    def test_date_from_au_press_release_and_dedup(self):
        def get(key):
            if key == 'au':
                return '<a href="/en/pressreleases/20261221/a">Peace talks in DR Congo</a>'
            if key == 'seven':
                return '<a href="/index.php/2026/12/26/y">Affrontements à Sange</a><a href="/2026/12/26/y">Affrontements à Sange</a>'
            raise OSError()
        with patch('builtins.print'):
            data = engine.collect(country, {}, now, get)
        self.assertEqual([i['date'] for i in data['items']], ['2026-12-26','2026-12-21'])


class MultiCountryTests(unittest.TestCase):
    countries = json.loads((engine.DATA / 'africa_conflicts_v1.json').read_text())['countries']
    regions = {c['iso']: c for c in countries if c.get('regional')}

    def test_regional_matches_do_not_invent_mine_incidents(self):
        sd, mo = self.regions['SDN'], self.regions['MOZ']
        self.assertIsNone(engine.classify('War and hunger in South Sudan', sd, 'un'))
        self.assertIsNone(engine.classify('Sudan fighting intensifies', mo, 'un'))
        self.assertIsNone(engine.classify('Mozambique conflict monitor update', sd, 'un'))
        self.assertEqual(engine.classify('Conflito em Cabo Delgado', mo, 'carta')['fronts'], [])
        self.assertEqual(engine.classify('Ataques em Montepuez e Balama', mo)['fronts'], ['balama', 'montepuez'])
        self.assertEqual(engine.classify('Gold facility in Talodi', sd)['fronts'], ['taqula'])
        self.assertEqual(engine.classify('RSF in Kordofan', sd)['actors'], ['rsf'])

    def test_independent_country_feeds_cached_shared_source_and_preservation(self):
        calls = []
        def fetch(key):
            calls.append(key)
            if key == 'au':
                return '<a href="/en/pressreleases/20261221/a">Peace talks in DR Congo</a>'
            raise OSError()
        with patch('builtins.print'):
            data = engine.refresh_all(self.countries, {}, now, fetch)
            self.assertEqual(calls.count('au'), 1)
            self.assertEqual(len(data['items']), 1)
            for iso, local in data['countries'].items():
                self.assertEqual(local['iso'], iso)
                self.assertFalse(local['items'])
            with self.assertRaises(RuntimeError):
                engine.refresh_all(self.countries, data, now, lambda k: '<html/>')
