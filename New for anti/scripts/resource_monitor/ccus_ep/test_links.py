"""A project link needs a source, and plan is compared with result only like for like."""
import unittest

import links


class Links(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = links.build()
        cls.by_id = {l['id']: l for l in cls.doc['links']}

    def test_published_file_is_current(self):
        self.assertEqual(links.read(links.OUT), self.doc)

    def test_share_only_when_the_measures_match(self):
        shares = {k: l.get('share_pct') for k, l in self.by_id.items() if 'share_pct' in l}
        self.assertEqual(shares, {'boundary-dam': 85, 'gorgon': 35, 'sleipner-snohvit': 45})
        # Capture against storage, and a pipe's yearly capacity against a running total, are not a share.
        self.assertNotIn('share_pct', self.by_id['petra-nova'])
        self.assertNotIn('share_pct', self.by_id['clive'])

    def test_a_project_without_injection_has_no_result(self):
        for l in self.doc['links']:
            self.assertEqual(l['actual'] is None, l['stage'] != 'running', l['id'])

    def test_unlinked_fields_stay_out(self):
        self.assertIn('epa-1012121', self.doc['unlinked_eor'])
        self.assertNotIn('epa-1013810', self.doc['unlinked_eor'])
