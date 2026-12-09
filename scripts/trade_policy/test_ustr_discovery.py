from datetime import datetime, timedelta, timezone
import hashlib
from io import BytesIO
import json
import unittest
from urllib.parse import parse_qs, urlsplit

from discover_ustr_updates import (
    SourceBlocked, build_report, discover, discover_federal_register, document_key, extract, mark_reviewed,
    read_pdf_response, PDF_LIMIT,
)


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


def fr_notice(number, title, **fields):
    return {
        'document_number': number, 'title': title, 'publication_date': '2026-11-30',
        'html_url': f'https://www.federalregister.gov/documents/2026/11/30/{number}/notice',
        **fields,
    }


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

    def test_federal_register_uses_publication_ids_and_flags_corrections_and_date_changes(self):
        case = {**CATALOG[0], 'dockets': ['USTR-2026-0741']}
        state = {'last_attempt': NOW.isoformat()}
        known = fr_notice('2026-24231', 'Known Section 301 notice', dates='December 30, 2026')
        correction = fr_notice('2026-24232', 'Correction of notice', correction_of={'document_number': '2026-24231'})
        deadline = fr_notice('2026-24233', 'Section 301 extension of comment deadline',
                             docket_ids=['Docket Nos. USTR–2026–0741'])
        unrelated = fr_notice('2026-24234', 'Other notice')
        pages = {1: [known, correction], 2: [deadline, unrelated]}

        def fetch(url):
            query = parse_qs(urlsplit(url).query)
            self.assertEqual(query['conditions[publication_date][lte]'], ['2026-12-02'])
            return json.dumps({'count': 4, 'total_pages': 2, 'results': pages[int(query['page'][0])]})

        outcome = discover_federal_register(state, fetch, NOW)
        self.assertEqual(outcome, {'checked': ['federal_register'], 'errors': {}})
        rows = build_report([case], state, outcome)['federal_register']['candidates']
        self.assertEqual([(row['document_number'], row['kind'], row['case_ids']) for row in rows], [
            ('2026-24233', 'schedule_or_extension', ['existing-case']),
            ('2026-24232', 'correction', ['existing-case']),
        ])
        known['dates'] = 'December 31, 2026'
        for _ in range(2):
            outcome = discover_federal_register(state, fetch, NOW)
        rows = build_report([case], state, outcome)['federal_register']['candidates']
        changed = rows[-1]
        self.assertEqual(changed['document_number'], '2026-24231')
        self.assertEqual(changed['kind'], 'schedule_or_extension')
        self.assertEqual(changed['changed_fields'], ['dates'])
        self.assertEqual(changed['review_status'], 'needs_review')

    def test_partial_federal_register_scan_preserves_checkpoint_and_cooldown(self):
        state = {'federal_register': {'through': '2026-12-01', 'records': {'old': {'record': {}, 'change': 'baseline'}}}}
        saved = state['federal_register']['records']
        calls = []

        def fetch(url):
            calls.append(url)
            if len(calls) == 2:
                raise SourceBlocked(429, '18000', 'Federal Register')
            return json.dumps({'count': 2, 'total_pages': 2,
                               'results': [fr_notice('2026-24231', 'Known notice')]})

        outcome = discover_federal_register(state, fetch, NOW)
        self.assertIn('HTTP 429', outcome['errors']['federal_register'])
        self.assertEqual(state['federal_register']['records'], saved)
        self.assertEqual(state['federal_register']['through'], '2026-12-01')
        self.assertEqual(state['federal_register']['blocked_until'], (NOW + timedelta(hours=5)).isoformat())
        outcome = discover_federal_register(state, fetch, NOW)
        self.assertIn('cooldown', outcome['errors']['federal_register'])
        self.assertEqual(len(calls), 2)

    def test_watched_document_is_looked_up_and_text_revisions_reopen_review(self):
        then = NOW + timedelta(days=60)
        catalog = [CATALOG[0]]
        state = {'last_attempt': then.isoformat(), 'federal_register': {'through': '2027-01-25'}}
        record = fr_notice('2026-24231', 'Known Section 301 notice', dates='December 30, 2026')
        number = record['document_number']
        calls, text_calls = [], []
        text_body = ['December 30 deadline']

        def metadata(url):
            calls.append(urlsplit(url).path)
            if urlsplit(url).path.endswith('documents.json'):
                return json.dumps({'count': 0, 'total_pages': 0, 'results': []})
            return json.dumps(record)

        def text_fetch(url):
            text_calls.append(url)
            return f'<pre>Federal Register {number}\n{text_body[0]}</pre>'

        def run(when):
            result = discover_federal_register(state, metadata, when, watch={number}, text_fetch=text_fetch)
            self.assertEqual(result['errors'], {})
            return build_report(catalog, state, result)['federal_register']

        self.assertFalse(run(then)['candidates'])
        self.assertEqual(calls[-1], f'/api/v1/documents/{number}.json')
        self.assertEqual(len(text_calls), 1)
        state['last_attempt'] = (then + timedelta(days=1)).isoformat()
        self.assertFalse(run(then + timedelta(days=1))['candidates'])
        self.assertEqual(len(text_calls), 1)
        text_body[0] = 'January 6 deadline'
        first = run(then + timedelta(days=8))['candidates'][0]
        self.assertEqual(first['changed_fields'], ['official_text'])
        mark_reviewed(catalog, state, number, 'applied', first['fingerprint'], 'catalog updated', then)
        after = run(then + timedelta(days=9))
        self.assertFalse(after['candidates'])
        self.assertEqual(after['reviewed'][0]['review_status'], 'applied')
        text_body[0] = 'January 12 deadline'
        reopened = run(then + timedelta(days=17))['candidates'][0]
        self.assertNotEqual(first['fingerprint'], reopened['fingerprint'])
        with self.assertRaisesRegex(ValueError, 'current fingerprint'):
            mark_reviewed(catalog, state, number, 'applied', first['fingerprint'], 'stale', then)

    def test_reviewed_unrelated_notice_gets_a_text_baseline_then_reopens_on_metadata_change(self):
        state = {'last_attempt': NOW.isoformat()}
        row = fr_notice('2026-24232', 'Technical Corrections to the Harmonized Tariff Schedule')
        number = row['document_number']

        def fetch(url):
            if urlsplit(url).path.endswith('documents.json'):
                return json.dumps({'count': 1, 'total_pages': 1, 'results': [row]})
            return json.dumps(row)

        def scan():
            outcome = discover_federal_register(
                state, fetch, NOW, text_fetch=lambda _: f'<pre>{number} full text</pre>',
            )
            return build_report([], state, outcome)['federal_register']

        first = scan()['candidates'][0]
        mark_reviewed([], state, number, 'irrelevant', first['fingerprint'], 'Haiti tariff preference', NOW)
        result = scan()
        self.assertFalse(result['candidates'])
        self.assertEqual(result['reviewed'][0]['review_status'], 'irrelevant')
        row['dates'] = 'December 6, 2026'
        self.assertEqual(scan()['candidates'][0]['changed_fields'], ['dates'])

    def test_pdf_bytes_have_a_bounded_and_complete_checksum(self):
        def response(data, length):
            stream = BytesIO(data)
            stream.headers = {'Content-Length': str(length)}
            return stream

        data = b'%PDF-1.7\n' + b'Sample attachment' * 20000 + b'\n%%EOF\n'
        self.assertEqual(read_pdf_response(response(data, len(data))), hashlib.sha256(data).hexdigest())
        with self.assertRaisesRegex(ValueError, 'oversized'):
            read_pdf_response(response(data, PDF_LIMIT + 1))
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            read_pdf_response(response(data[:-6], len(data)))
        with self.assertRaisesRegex(ValueError, 'header'):
            read_pdf_response(response(b'<html>blocked</html>', 20))

    def test_pdf_only_revision_reopens_review_and_block_preserves_verified_digest(self):
        catalog = [CATALOG[0]]
        state = {'last_attempt': NOW.isoformat()}
        row = fr_notice('2026-24231', 'Known Section 301 notice', dates='December 30, 2026')
        number = row['document_number']
        pdf_version = ['original']
        calls = []

        def fetch(url):
            if urlsplit(url).path.endswith('documents.json'):
                start = parse_qs(urlsplit(url).query)['conditions[publication_date][gte]'][0]
                results = [row] if start <= row['publication_date'] else []
                return json.dumps({'count': len(results), 'total_pages': int(bool(results)), 'results': results})
            return json.dumps(row)

        def pdf_fetch(url):
            calls.append(url)
            if pdf_version[0] == 'blocked':
                raise SourceBlocked(429, '18000', 'GovInfo')
            return pdf_version[0]

        def scan(days):
            outcome = discover_federal_register(
                state, fetch, NOW + timedelta(days=days), pdf_watch={number}, pdf_fetch=pdf_fetch,
            )
            return build_report(catalog, state, outcome)

        self.assertFalse(scan(0)['federal_register']['candidates'])
        self.assertEqual(calls, ['https://www.govinfo.gov/content/pkg/FR-2026-11-30/pdf/2026-24231.pdf'])
        self.assertFalse(scan(1)['federal_register']['candidates'])
        self.assertEqual(len(calls), 1)
        pdf_version[0] = 'annex revised'
        first = scan(7)['federal_register']['candidates'][0]
        self.assertEqual(first['kind'], 'pdf_revision')
        self.assertEqual(first['changed_fields'], ['official_pdf'])
        self.assertEqual(first['pdf_url'], calls[-1])
        mark_reviewed(catalog, state, number, 'applied', first['fingerprint'], 'annex reviewed', NOW)
        self.assertFalse(scan(14)['federal_register']['candidates'])
        pdf_version[0] = 'blocked'
        report = scan(21)
        self.assertIn('HTTP 429', report['errors'][f'govinfo_pdf:{number}'])
        self.assertEqual(report['federal_register']['reviewed'][0]['fingerprint'], first['fingerprint'])
        self.assertEqual(state['federal_register']['records'][number]['pdf_sha256'], 'annex revised')
        pdf_version[0] = 'annex revised again'
        self.assertNotEqual(scan(28)['federal_register']['candidates'][0]['fingerprint'], first['fingerprint'])


if __name__ == '__main__':
    unittest.main()
