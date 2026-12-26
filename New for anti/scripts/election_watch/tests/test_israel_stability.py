import copy
import json
import unittest
from pathlib import Path
from election_watch.israel_analysis import build, read_inputs
from election_watch.israel_stability import validate_stability
ROOT=Path(__file__).resolve().parents[1]
FIX=ROOT/'tests/fixtures/israel'
DATA=json.loads((FIX/'2026-12-26/government_stability.json').read_text())
KNOWN={p['id'] for p in json.loads((FIX/'2026-10-20/lists.json').read_text())['lists']}

class StabilityTests(unittest.TestCase):
    def test_vote_factions_and_risks_stay_distinct(self):
        validate_stability(DATA,KNOWN)
        self.assertEqual(DATA['vote']['for_votes'],58)
        self.assertEqual(DATA['coalition_members'],54)
        self.assertIsNone(DATA['vote']['abstentions'])
        self.assertIsNone(DATA['next_election_date'])
        self.assertTrue(all(not c['official_date_verified'] for c in DATA['checkpoints']))
    def test_unsupported_election_probability_dates_and_sources_fail(self):
        changes=[lambda d:d.update(collapse_probability=0.6),lambda d:d.update(elections_called=False),lambda d:d.update(next_election_date='2027-08-10'),lambda d:d['vote'].update(for_votes=62),lambda d:d['vote'].update(abstentions=12),lambda d:d.update(coalition_members=58),lambda d:d['checkpoints'][0].update(date='2027-03-10'),lambda d:d['checkpoints'][1].update(official_date_verified=True),lambda d:d['risks'][0].update(source_ids=['official-agreement-held']),lambda d:d['outside_roles'][1].update(role='cabinet_member')]
        for change in changes:
            d=copy.deepcopy(DATA);change(d)
            with self.assertRaises(ValueError):validate_stability(d,KNOWN)
    def test_new_status_does_not_rewrite_historical_observations(self):
        inputs=read_inputs(FIX/'2026-10-20')
        before=build(inputs,'2026-10-20','2026-12-26T12:00:00Z')
        inputs['government_stability.json']=copy.deepcopy(DATA)
        after=build(inputs,'2026-10-20','2026-12-26T12:00:00Z')
        self.assertEqual(before['observations'],after['observations'])
        self.assertEqual(after['evidence_as_of'],'2026-10-20')
        self.assertIn('government_stability.json',after['input_digests'])
