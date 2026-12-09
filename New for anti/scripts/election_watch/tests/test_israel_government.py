"""A frozen formation announcement cannot silently become a confidence vote."""
import copy
import json
import unittest
from pathlib import Path
from election_watch.israel_analysis import build, read_inputs
from election_watch.israel_government import validate_government
ROOT=Path(__file__).resolve().parents[1]
FIX=ROOT/'tests/fixtures/israel'
DATA=json.loads((FIX/'2026-12-07/government_formation.json').read_text())
KNOWN={p['id'] for p in json.loads((FIX/'2026-10-20/lists.json').read_text())['lists']}

class IsraelGovernmentTests(unittest.TestCase):
    def test_reported_base_is_separate_from_external_support_and_votes(self):
        validate_government(DATA,KNOWN)
        self.assertEqual(sum(f['reported_members'] for f in DATA['factions']),47)
        self.assertEqual([r['role'] for r in DATA['support_roles']],['reported_external_support','possible_external_support','negotiating'])
        self.assertIsNone(DATA['confidence_vote']['for_votes'])
        self.assertIsNone(DATA['government_formed'])
    def test_unreviewed_completion_and_inferred_totals_are_rejected(self):
        changes=[lambda d:d.update(status='sworn_in'),lambda d:d.update(government_formed=True),lambda d:d.update(confidence_deadline='2026-12-13'),lambda d:d['confidence_vote'].update(for_votes=66),lambda d:d.update(reported_base_members=66),lambda d:d['factions'][0].update(id='k26:דרך'),lambda d:d['factions'].append(d['factions'][0]),lambda d:d.update(announcement_source_ids=['president-home']),lambda d:d.update(announcement_source_ids=['ap-held']),lambda d:d.update(announcement_date='2026-12-08'),lambda d:d['support_roles'][1].update(role='cabinet_member')]
        for change in changes:
            d=copy.deepcopy(DATA);change(d)
            with self.assertRaises(ValueError):validate_government(d,KNOWN)
    def test_adding_new_event_does_not_rewrite_polling_or_october_result(self):
        inputs=read_inputs(FIX/'2026-10-20')
        before=build(inputs,'2026-10-20','2026-12-07T00:00:00Z')
        inputs['government_formation.json']=copy.deepcopy(DATA)
        after=build(inputs,'2026-10-20','2026-12-07T00:00:00Z')
        self.assertEqual(before['observations'],after['observations'])
        self.assertEqual(after['evidence_as_of'],'2026-10-20')
        self.assertIn('government_formation.json',after['input_digests'])
        self.assertEqual(after['government_formation']['reviewed_on'],'2026-12-07')
