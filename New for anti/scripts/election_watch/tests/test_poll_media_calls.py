"""Election-night media calls: hand-reviewed, unofficial, never contradicting a certified result."""
from datetime import datetime, timezone
from pathlib import Path
import json
import unittest
from election_watch.media_calls import check

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT.parents[1]/'public/data'
class MediaCallsFileTests(unittest.TestCase):
    def setUp(self):
        self.ratings = json.loads((PUBLIC/'usa_election_ratings_review_v1.json').read_text())
        self.now = datetime(2026, 11, 5, tzinfo=timezone.utc)

    def test_published_file_is_valid(self):
        data = json.loads((PUBLIC/'usa_election_media_calls_v1.json').read_text())
        results = json.loads((ROOT/'config/usa_polls/results_2026.json').read_text())
        certified = {r.get('race_id'): r for r in results.get('results', [])}
        self.assertEqual(check(data, self.ratings, certified, datetime.now(timezone.utc)), [])

    def test_rules_reject_bad_calls(self):
        ok = {'race_id': 'USA:PA:governor', 'status': 'called', 'winner': 'Josh Shapiro', 'party': 'DEM',
              'called_by': ['AP'], 'called_at': '2026-11-04T01:00:00Z', 'source_url': 'https://apnews.com/x'}
        base = {'schema': 'usa_election_media_calls_v1', 'cycle': 2026}
        self.assertEqual(check({**base, 'calls': [ok]}, self.ratings, {}, self.now), [])
        bad = [{**ok, 'race_id': 'USA:PA:senate'},            # no 2026 Senate race in PA
               {**ok, 'called_at': '2026-11-03T20:00:00Z'},    # before polls close
               {**ok, 'party': 'GOP'}, {**ok, 'called_by': []}, {**ok, 'source_url': 'http://x'}]
        for c in bad:
            self.assertTrue(check({**base, 'calls': [c]}, self.ratings, {}, self.now), c)
        self.assertTrue(check({**base, 'calls': [ok, ok]}, self.ratings, {}, self.now))
        self.assertTrue(check({**base, 'calls': [ok]}, self.ratings, {'USA:PA:governor': {'party': 'REP'}}, self.now))
        self.assertEqual(check({**base, 'calls': [{**ok, 'status': 'runoff', 'winner': None, 'party': None}]},
                               self.ratings, {}, self.now), [])

    def test_reviewed_winner_can_keep_unreported_call_time_without_fabrication(self):
        c = {'race_id': 'USA:PA:governor', 'status': 'called', 'winner': 'Josh Shapiro', 'party': 'DEM',
             'called_by': ['AP'], 'called_at': None, 'call_time_status': 'not_reported',
             'verified_at': '2026-11-04T12:00:00Z', 'source_url': 'https://apnews.com/article/example'}
        base = {'schema': 'usa_election_media_calls_v1', 'cycle': 2026, 'calls': [c]}
        self.assertEqual(check(base, self.ratings, {}, self.now), [])
        for changes in ({'call_time_status': None}, {'verified_at': None},
                        {'verified_at': '2026-11-06T12:00:00Z'},
                        {'verified_at': '2026-11-04T12:00:00'},
                        {'verified_at': '2026-11-03T12:00:00Z'}):
            self.assertTrue(check(dict(base, calls=[dict(c, **changes)]), self.ratings, {}, self.now))

    def test_recount_runoff_and_certification_keep_their_evidence_boundaries(self):
        data = {'schema': 'usa_election_media_calls_v1', 'cycle': 2026}
        base = {'called_by': ['AP'], 'source_url': 'https://apnews.com/results', 'called_at': '2026-11-04T01:00:00Z'}
        first = {'name': 'First', 'party': 'DEM', 'votes': 501, 'pct': 50.1}
        second = {'name': 'Second', 'party': 'REP', 'votes': 499, 'pct': 49.9}
        mn = {**base, 'race_id': 'USA:MN:house:01', 'status': 'called', 'winner': 'First', 'party': 'DEM',
              'recount': {'candidates': [first, second], 'as_of': '2026-12-03', 'margin_votes': 2,
                          'source_url': 'https://electionresults.sos.mn.gov/results'}}
        la = {**base, 'race_id': 'USA:LA:house:06', 'status': 'runoff', 'runoff_date': '2026-12-12',
              'runoff_candidates': [first, second]}
        ak = {**base, 'race_id': 'USA:AK:house:00', 'status': 'called', 'winner': 'Second', 'party': 'REP',
              'certification': {'source_url': 'https://www.elections.alaska.gov/results', 'verified_on': '2026-12-04'}}
        now = datetime(2026, 12, 5, tzinfo=timezone.utc)
        self.assertEqual(check({**data, 'calls': [mn, la, ak]}, self.ratings, {}, now), [])
        variants = [
            {**mn, 'recount': {**mn['recount'], 'margin_votes': 3}},
            {**mn, 'certification': ak['certification']},
            {**la, 'runoff_date': '2026-02-01'},
            {**la, 'runoff_candidates': [first]},
            {**ak, 'certification': {**ak['certification'], 'source_url': 'https://www.sos.ms.gov/'}},
        ]
        for row in variants:
            self.assertTrue(check({**data, 'calls': [row]}, self.ratings, {}, now), row)


if __name__ == '__main__':
    unittest.main()
