import csv
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import fara_record, fara_records, lda_record, policy_refs, read_bulk, source_date, tags
from sync import lda_sync, next_lda_url, run_stream


def filing(uid='00000000-0000-0000-0000-000000000001', description='General trade; no specific legislation'):
    return {'filing_uuid':uid,'filing_type':'Q1','filing_year':2026,'dt_posted':'2026-04-16T12:00:00-04:00',
            'registrant':{'id':1,'name':'Fixture lobby firm'},'client':{'name':'Fixture client','country':'US'},
            'income':None,'expenses':'0.00','lobbying_activities':[{'description':description,
              'government_entities':[{'name':'Treasury, Dept of'},{'name':'SENATE'}]}]}


class SourceContractTests(unittest.TestCase):
    def test_food_chips_are_not_semiconductors(self):
        self.assertNotIn('semiconductors',tags('Potato chips trade and agriculture'))
        self.assertIn('semiconductors',tags('CHIPS and Science Act incentives'))
    def test_roc_name_does_not_override_reported_taiwan(self):
        row={'Registration Number':'3988','Foreign Principal':'Republic of China MOEA',
             'Foreign Principal Registration Date':'09/26/2025','Country/Location Represented':'TAIWAN'}
        result=fara_record(row,'principal')
        self.assertEqual(result['country_codes'],['TW'])
        self.assertEqual(result['raw_payload'],row)

    def test_registrant_country_scope_is_not_document_country(self):
        row={'Registration Number':'1','URL':'https://efile.fara.gov/docs/test.pdf','Date Stamped':'11/16/0200'}
        record=fara_record(row,'document',{'1':{'KR','JP'}})
        self.assertEqual(record['country_codes'],[])
        self.assertEqual(record['related_countries'],['JP','KR'])
        self.assertIsNone(record['source_date'])
        self.assertEqual(record['raw_payload']['Date Stamped'],'11/16/0200')

    def test_office_only_document_is_kept_without_a_fabricated_pdf(self):
        row={'Registration Number':'1','URL':'Available-FARA-Public-Office','Date Stamped':'01/01/1970'}
        record=fara_record(row,'document')
        self.assertEqual(record['text_state'],'source_unavailable')
        self.assertEqual(record['raw_payload']['URL'],'Available-FARA-Public-Office')
        self.assertNotIn('/docs/',record['source_url'])

    def test_conflicting_observations_and_malformed_rows_are_preserved(self):
        rows=[{'Registration Number':'1','Termination Date':'01/01/2001'},
              {'Registration Number':'1','Termination Date':'01/01/2002'}]
        result=fara_records(rows,'registrant')
        self.assertEqual(len(result),1)
        self.assertEqual(len(result[0]['raw_payload']['_observations']),2)
        bad=fara_record({'Registration Number':'03/20/2024','Country/Location Represented':'7383',
                         '_source_parse_status':'column_mismatch'},'principal')
        self.assertEqual(bad['country_codes'],[])
        self.assertIsNone(bad['registrant_id'])

    def test_lda_preserves_null_and_zero_and_issue_grain(self):
        record=lda_record(filing(description='H.R. 4687. General immigration issues.'))
        self.assertIsNone(record['raw_payload']['income'])
        self.assertEqual(record['raw_payload']['expenses'],'0.00')
        self.assertEqual(len(record['activities']),1)
        self.assertEqual(record['activities'][0]['grain'],'filing_issue_block')
        self.assertEqual(len(record['activities'][0]['government_entities']),2)
        self.assertEqual(record['references'][0]['resolution_status'],'ambiguous')
        self.assertIsNone(record['references'][0]['target_id'])

    def test_legacy_agencies_are_retained_only_at_filing_scope(self):
        raw = {**filing(), 'dt_posted': '2019-04-16T12:00:00-04:00'}
        record = lda_record(raw)
        self.assertEqual(record['activities'][0]['government_entities'], [])
        self.assertEqual(record['raw_payload'], raw)

    def test_explicit_congress_and_multiple_congress_ambiguity(self):
        self.assertEqual(policy_refs('119th Congress H.R. 1234',{})[0]['target_id'],'119-hr-1234')
        self.assertIsNone(policy_refs('118th Congress, H.R. 1234; 119th Congress',{})[0]['target_id'])
        self.assertEqual(policy_refs('no specific legislation',{}),[])

    def test_repeated_policy_identifiers_keep_distinct_evidence_and_context(self):
        text = '118th Congress H.R. 1234.' + ' ' * 110 + '119th Congress H.R. 1234. PL 117-58 and PL 117-58.'
        refs = lda_record(filing(description=text))['references']
        self.assertEqual(len({ref['reference_key'] for ref in refs}), 4)
        self.assertEqual([ref['target_id'] for ref in refs[:2]], ['118-hr-1234', '119-hr-1234'])
        for ref in refs:
            evidence = ref['evidence']
            self.assertEqual(text[evidence['char_start']:evidence['char_end']], ref['raw_reference'])

    def test_lda_pagination_cannot_leak_token(self):
        for url in ['https://example.org/api/v1/filings/','https://lda.gov@evil.test/api/v1/filings/',
                    'http://lda.gov/api/v1/filings/','https://lda.gov/api/other/']:
            with self.assertRaises(ValueError): next_lda_url(url)
        self.assertEqual(next_lda_url('https://lda.gov/api/v1/filings/?page=2'),'https://lda.gov/api/v1/filings/?page=2')

    def test_latin1_quoted_multiline_bulk_and_identity_stability(self):
        buf=io.StringIO();writer=csv.DictWriter(buf,fieldnames=['Registration Number','Name']);writer.writeheader();writer.writerow({'Registration Number':'12','Name':'Société\nExample'})
        data=io.BytesIO()
        with zipfile.ZipFile(data,'w') as archive:archive.writestr('source.csv',buf.getvalue().encode('latin-1'))
        row=read_bulk(data.getvalue())[0]
        self.assertEqual(row['Name'],'Société\nExample')
        self.assertEqual(fara_record(row,'registrant')['record_id'],fara_record({**row,'Name':'new name'},'registrant')['record_id'])


class DurableCursorTests(unittest.TestCase):
    def test_partial_record_failure_remains_visible_after_commits(self):
        class DB:
            def __init__(self): self.finish = None
            def rpc(self, name, **args):
                if name == 'lobby_claim_stream': return {}
                if name == 'lobby_database_bytes': return 0
                if name == 'lobby_finish_stream': self.finish = args
        db = DB()
        result = run_stream(db, 'fara:text', lambda owner, state:
                            {'status': 'partial', 'processed': 100, 'failed_count': 1})
        self.assertEqual(result['processed'], 100)
        self.assertEqual(result['status'], 'source_unavailable')
        self.assertIn('1 record(s) failed', db.finish['p_error'])

    def test_schema_failure_preserves_last_committed_next_link(self):
        class DB:
            def __init__(self): self.state={};self.events=[]
            def rpc(self,name,**args):
                if name=='lobby_database_bytes':return 0
                stream=args['p_stream']
                if name=='lobby_claim_stream': return {'cursor':self.state.get(stream,{})}
                if name=='lobby_commit_batch': self.state[stream]=args['p_cursor'];self.events.append(args)
        class HTTP:
            def get(self,url,**kwargs):
                if 'page=2' in url:
                    return b'{"results": "changed schema"}'
                return json.dumps({'count':2,'results':[filing()], 'next':url+'&page=2'}).encode()
        db=DB();results=lda_sync(db,HTTP(),3)
        self.assertTrue(all(r['status']=='source_unavailable' for r in results))
        self.assertEqual(parse_qs(db.state['lda:backfill']['next'].split('?')[1])['page'], ['2'])
        self.assertIn('filing_year', db.state['lda:backfill']['filters'])
        self.assertIn('filing_dt_posted_after', db.state['lda:refresh']['filters'])
        self.assertEqual(len(db.events),2)

    @patch('sync.LDA_FIRST_FILING_YEAR', 2000)
    def test_old_unfiltered_cursor_restarts_and_history_advances_by_year(self):
        class DB:
            def __init__(self):
                self.state = {'lda:backfill': {'next': 'https://lda.gov/api/v1/filings/?page=2'}}
            def rpc(self, name, **args):
                if name == 'lobby_database_bytes': return 0
                stream = args['p_stream']
                if name == 'lobby_claim_stream': return {'cursor': self.state.get(stream)}
                if name == 'lobby_commit_batch': self.state[stream] = args['p_cursor']

        class HTTP:
            def __init__(self): self.queries = []
            def get(self, url, **kwargs):
                query = parse_qs(url.split('?')[1])
                self.queries.append(query)
                return json.dumps({'count': 1, 'results': [filing()], 'next': None}).encode()

        db, http = DB(), HTTP()
        first = lda_sync(db, http, 2)
        second = lda_sync(db, http, 2)
        self.assertEqual(first[1]['status'], 'partial')
        self.assertEqual(second[1]['status'], 'partial')
        self.assertNotIn('page', http.queries[1])
        self.assertEqual(int(http.queries[3]['filing_year'][0]), int(http.queries[1]['filing_year'][0]) - 1)

    def test_history_rests_after_the_first_filing_year(self):
        state = {'lda:backfill': {'version': 2, 'next': 'https://lda.gov/api/v1/filings/?filing_year=2024&page=9',
                                  'filters': {'filing_year': 2024}}}
        queries = []
        class DB:
            def rpc(self, name, **args):
                if name == 'lobby_database_bytes': return 0
                stream = args['p_stream']
                if name == 'lobby_claim_stream': return {'cursor': state.get(stream)}
                if name == 'lobby_commit_batch': state[stream] = args['p_cursor']
        class HTTP:
            def get(self, url, **kwargs):
                queries.append(parse_qs(url.split('?')[1]))
                return json.dumps({'count': 1, 'results': [filing()], 'next': None}).encode()
        for _ in range(2):
            self.assertEqual(lda_sync(DB(), HTTP(), 1)[1]['status'], 'complete_pass')
        self.assertFalse([q for q in queries if 'filing_year' in q])
        self.assertIn('completed_on', state['lda:backfill'])
        state['lda:backfill']['completed_on'] = '2026-01-01'
        lda_sync(DB(), HTTP(), 1)
        self.assertEqual(len([q for q in queries if 'filing_year' in q]), 1)

    def test_403_does_not_commit_a_cursor(self):
        class DB:
            def rpc(self,name,**args):
                if name=='lobby_database_bytes':return 0
                if name=='lobby_claim_stream':return {}
                if name=='lobby_commit_batch':raise AssertionError('cursor advanced after 403')
        class HTTP:
            def get(self,*args,**kwargs):raise RuntimeError('Source HTTP 403')
        self.assertTrue(all(x['status']=='source_unavailable' for x in lda_sync(DB(),HTTP(),2)))


if __name__=='__main__':unittest.main()
