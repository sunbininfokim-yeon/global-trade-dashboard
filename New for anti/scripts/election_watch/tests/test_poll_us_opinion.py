import json
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import refresh_us_opinion_polls as mod

DAY = '2026-12-26'


def poll(i, pollster, end, a, d, **extra):
    return {'id': f'p{i}', 'poll_type': 'approval', 'sample_size': 1000, 'population': 'rv', 'url': 'https://example.com/p',
            'created_at': end, 'start_date': end, 'end_date': end, 'pollster': pollster, 'seat_name': None, 'sponsors': [],
            'internal': None, 'partisan': None, 'subject': 'Donald Trump',
            'answers': [{'choice': 'Approve', 'pct': a}, {'choice': 'Disapprove', 'pct': d}], **extra}


def feed(title, body, published='Thu, 22 Oct 2026 10:00:00 +0000'):
    return (f'<rss xmlns:content="http://purl.org/rss/1.0/modules/content/"><channel><item><title>{title}</title>'
            f'<link>https://emersoncollegepolling.com/x/</link><pubDate>{published}</pubDate>'
            f'<content:encoded><![CDATA[<p>{body}</p>]]></content:encoded></item></channel></rss>').encode()


BODY = ('President Trump holds a 42% job approval rating, and 51% disapproval among Iowa likely voters. '
        'The Emerson College Polling Iowa survey was conducted October 17-19, 2026. '
        'The overall sample of Iowa likely voters, n=1,000, has a credibility interval.')


class OpinionPollTests(unittest.TestCase):
    def rows(self, polls):
        return mod.one_per_release([mod.normalize(p, {'Approve': 'approve', 'Disapprove': 'disapprove'}, DAY) for p in polls])

    def test_average_uses_latest_per_pollster_and_drops_partisan(self):
        rows = self.rows([poll(1, 'A', '2026-12-20', 30, 60), poll(2, 'A', '2026-12-10', 50, 40), poll(3, 'B', '2026-12-18', 36, 60),
                          poll(4, 'C', '2026-12-18', 39, 57), poll(5, 'D', '2026-12-18', 90, 5, partisan='GOP'),
                          poll(6, 'E', '2026-11-01', 90, 5)])
        value = mod.average(rows, DAY, ('approve', 'disapprove'))
        self.assertEqual((value['approve'], value['disapprove'], value['pollsters']), (35.0, 59.0, 3))
        self.assertIsNone(mod.average(rows[:1], DAY, ('approve', 'disapprove')))

    def test_normalize_rejects_incomplete_future_or_unsourced(self):
        choices = {'Approve': 'approve', 'Disapprove': 'disapprove'}
        self.assertIsNone(mod.normalize(poll(1, 'A', '2026-12-27', 30, 60), choices, DAY))
        self.assertIsNone(mod.normalize(poll(1, 'A', '2026-12-20', 60, 60), choices, DAY))
        self.assertIsNone(mod.normalize(poll(1, 'A', '2026-12-20', 30, 60, url=None), choices, DAY))
        self.assertIsNone(mod.normalize(poll(1, 'A', '2026-12-20', 30, 60, answers=[{'choice': 'Approve', 'pct': 30}]), choices, DAY))

    def test_provider_pages_until_old_and_refuses_truncation(self):
        everything = [poll(i, f'P{i}', '2026-12-20' if i < 3 else '2025-01-01', 30, 60) for i in range(8)]

        def get(url):
            q = {k: int(v[0]) for k, v in parse_qs(urlparse(url).query).items() if k in ('limit', 'offset')}
            return json.dumps({'items': everything[q['offset']:q['offset'] + q['limit']], 'total': 99}).encode()
        self.assertEqual(len(mod.fetch_votehub('approval', '2026-12-01', get=get, page=2)), 3)
        with self.assertRaises(ValueError):
            mod.fetch_votehub('approval', '2026-12-01', get=get, page=2, max_pages=1)

    def test_state_feed_accepts_only_unambiguous_statewide_sentence(self):
        row, = mod.emerson_state_approval(feed('Iowa 2026 Poll: Race Tightens', BODY), DAY)
        self.assertEqual((row['state'], row['approve'], row['disapprove'], row['n'], row['start'], row['end']),
                         ('IA', 42, 51, 1000, '2026-10-17', '2026-10-19'))
        for title, body in (('NY-17 2026 Poll', BODY), ('Iowa 2026 Poll', BODY.replace('likely voters.', 'likely primary voters.')),
                            ('Iowa 2026 Poll', BODY.replace('2026.', '2025.')),
                            ('Iowa 2026 Poll', BODY.replace('President Trump holds', 'Among Independents, Trump holds')),
                            ('Iowa 2026 Poll', 'President Trump holds a 30% approval, while 60% disapprove. ' + BODY)):
            self.assertEqual(mod.emerson_state_approval(feed(title, body), DAY), [], (title, body[:40]))

    def test_field_dates_cross_month_and_year(self):
        self.assertEqual(mod.field_dates('survey was conducted December 30-January 2, 2027'), ('2026-12-30', '2027-01-02'))
        self.assertEqual(mod.field_dates('survey was conducted August 31-September 1, 2026'), ('2026-08-31', '2026-09-01'))

    def test_two_way_matchup_is_not_a_primary_field(self):
        many = poll(1, 'A', '2026-12-20', 0, 0, subject='2028 Republican', answers=[{'choice': c, 'pct': 10} for c in 'abcde'])
        two = poll(2, 'B', '2026-12-20', 0, 0, subject='2028 Republican', answers=[{'choice': c, 'pct': 50} for c in 'ab'])
        self.assertEqual([p['pollster'] for p in mod.primaries([many, two], DAY)['GOP']], ['A'])

    def test_reviewed_config_and_rejections(self):
        config = json.loads(mod.CONFIG.read_text())
        mod.validate_config(config, DAY)
        for change in ({'source_url': 'http://x'}, {'relation': 'bill', 'bills': []}, {'end': '2027-01-01'}):
            broken = json.loads(mod.CONFIG.read_text())
            broken['policy'][0].update(change)
            with self.assertRaises(ValueError):
                mod.validate_config(broken, DAY)

    def test_free_use_terms_are_enforced(self):
        # YouGov 는 자동 추출 금지, 조건 미확인 기관은 추가 불가, KFF 는 PDF 직접 링크 금지.
        for change in ({'pollster': 'Economist/YouGov'}, {'pollster': 'Unknown Poll'},
                       {'source_url': 'https://yougov.com/en-us/daily-results/x'}, {'pollster': 'KFF', 'source_url': 'https://files.kff.org/a.pdf'}):
            broken = json.loads(mod.CONFIG.read_text())
            broken['policy'][0].update(change)
            with self.assertRaises(ValueError, msg=str(change)):
                mod.validate_config(broken, DAY)
        broken = json.loads(mod.CONFIG.read_text())
        broken['policy_links'][0]['answers'] = []
        with self.assertRaises(ValueError):
            mod.validate_config(broken, DAY)

    def test_every_sector_has_rows(self):
        config = json.loads(mod.CONFIG.read_text())
        self.assertEqual({r['sector'] for r in config['national']}, set(mod.SECTORS))

    def test_reviewed_state_row_replaces_feed_row(self):
        base = {'state': 'IA', 'pollster': 'E', 'start': '2026-10-01', 'end': '2026-10-02', 'approve': 1, 'disapprove': 2}
        out = mod.build_states([{**base, 'approve': 9}], [base, {**base, 'end': '2024-10-02'}], DAY)
        self.assertEqual([r['approve'] for r in out['IA']], [9])

    def test_published_file_matches_contract(self):
        data = json.loads(mod.OUTPUT.read_text())
        self.assertEqual(data['schema'], 'usa_opinion_polls_v1')
        self.assertGreaterEqual(len(data['states']), 15)
        self.assertTrue(all(r['source_url'].startswith('https://') for rows in data['states'].values() for r in rows))


if __name__ == '__main__':
    unittest.main()
