from datetime import datetime, timedelta, timezone
import unittest

from discover_ustr_updates import SourceBlocked, build_report, discover, document_key, extract


INDEX = 'https://ustr.gov/issue-areas/enforcement/section-301-investigations'
A = f'{INDEX}/section-301-first'
B = f'{INDEX}/section-301-second'
NEW = f'{INDEX}/section-301-third'
FR = 'https://www.govinfo.gov/content/pkg/FR-2026-11-30/html/2026-24231.htm'
CATALOG = [
    {'id': 'existing-case', 'url': A, 'title': 'First', 'group': 'tracking', 'links': [FR]},
    {'id': 'older-case', 'url': B, 'title': 'Second', 'group': 'history', 'links': []},
]
NOW = datetime(2026, 12, 3, tzinfo=timezone.utc)


def body(fragment):
    return f'<div class="field field--name-body">{fragment}</div>'


def index_link(url, title, context=''):
    return f'<p>Section 301 – <a href="{url}">{title}</a> {context}</p>'


class UstrDiscoveryTest(unittest.TestCase):
    def test_body_only_and_source_labels(self):
        html = '<nav>' + index_link(B, 'Navigation only') + '</nav>'
        html += body(index_link(A, 'First', '(Withdrawn)') + '<a href="https://invalid.test/x">Different site</a>')
        records = extract(html, INDEX, index=True)
        self.assertEqual(list(records), ['section-301-first'])
        self.assertEqual(records['section-301-first']['source_label'], 'Section 301 – First (Withdrawn)')
        with self.assertRaisesRegex(ValueError, 'body missing'):
            extract('<h1>Maintenance</h1>', INDEX, index=True)

    def test_new_case_and_new_document_use_existing_case_id(self):
        original = {INDEX: body(index_link(A, 'First') + index_link(B, 'Second')),
                    A: body(f'<p><a href="{FR}">Known notice</a></p>')}
        state, outcome = discover(CATALOG, INDEX, {}, original.__getitem__, False, NOW)
        baseline = build_report(CATALOG, state, outcome)
        self.assertEqual(baseline['index_candidates'], [])
        self.assertEqual(baseline['cases']['existing-case']['documents'], [])
        proposal = 'https://ustr.gov/sites/default/files/proposal.pdf'
        changed = {
            INDEX: body(index_link(A, 'First') + index_link(B, 'Second') + index_link(NEW, 'New investigation')),
            A: original[A] + body(f'<p><a href="{proposal}">Proposed action</a> USTR–2026–0741</p>'
                                  f'<p><a href="{B}">Earlier investigation</a></p>'),
        }
        state, outcome = discover(CATALOG, INDEX, state, changed.__getitem__, False, NOW)
        report = build_report(CATALOG, state, outcome)
        self.assertIsNone(report['index_candidates'][0]['record']['case_id'])
        self.assertEqual(report['index_candidates'][0]['change'], 'new')
        rows = report['cases']['existing-case']['documents']
        self.assertEqual(rows[0]['dockets'], ['USTR-2026-0741'])
        self.assertEqual(rows[0]['review_status'], 'needs_review')
        self.assertEqual(rows[1]['related_case_id'], 'older-case')
        self.assertNotIn('stage', rows[0])
        state, outcome = discover(CATALOG, INDEX, state, changed.__getitem__, False, NOW)
        self.assertEqual(build_report(CATALOG, state, outcome)['cases']['existing-case']['documents'], rows)

    def test_block_preserves_last_observations_and_honors_retry_after(self):
        original = {INDEX: body(index_link(A, 'First') + index_link(B, 'Second')),
                    A: body(f'<a href="{FR}">Known notice</a>')}
        state, _ = discover(CATALOG, INDEX, {}, original.__getitem__, False, NOW)
        before = state['cases']['existing-case']
        calls = []

        def blocked_fetch(url):
            calls.append(url)
            if url == INDEX:
                return original[url]
            raise SourceBlocked(429, '18000')

        state, outcome = discover(CATALOG, INDEX, state, blocked_fetch, True, NOW)
        self.assertEqual(calls, [INDEX, A])
        self.assertEqual(state['cases']['existing-case'], before)
        self.assertEqual(state['blocked_until'], (NOW + timedelta(hours=5)).isoformat())
        self.assertEqual(outcome['checked'], ['index'])

    def test_missing_link_preserved_and_fr_identifier_deduplicates_formats(self):
        self.assertEqual(document_key(FR), document_key('https://public-inspection.federalregister.gov/2026-24231.pdf'))
        old = {INDEX: body(index_link(A, 'First') + index_link(B, 'Second')),
               A: body(f'<a href="{FR}">Known notice</a><a href="{B}">Another case</a>')}
        state, _ = discover(CATALOG, INDEX, {}, old.__getitem__, False, NOW)
        old[A] = body(f'<a href="{B}">Another case</a>')
        state, result = discover(CATALOG, INDEX, state, old.__getitem__, False, NOW)
        rows = build_report(CATALOG, state, result)['cases']['existing-case']['documents']
        missing = next(record for record in rows if record['url'] == FR)
        self.assertEqual(missing['change'], 'missing')


if __name__ == '__main__':
    unittest.main()
