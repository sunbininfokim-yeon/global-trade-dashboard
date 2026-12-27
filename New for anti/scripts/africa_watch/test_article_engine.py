import datetime as dt
import json
import unittest
from unittest.mock import patch

import article_engine as articles
import refresh

countries = {c['iso']: c for c in json.loads((refresh.DATA / 'africa_conflicts_v1.json').read_text())['countries']}


def tags(iso, text):
    return articles.match(text, articles.registry(countries[iso])[1], iso)


class ArticleTests(unittest.TestCase):
    def test_place_and_operator_do_not_identify_a_mine(self):
        result = tags('MOZ', 'Montepuez, Balama and Namuno districts have mining projects. Gemfields.')
        self.assertEqual(result['mines'], [])
        self.assertIn('montepuez', result['regions'])
        self.assertEqual(tags('MOZ', 'Montepuez Ruby Mining concession')['mines'], ['montepuez'])
        self.assertEqual(tags('SDN', 'Kassala mine collapse. Gold miners near Talodi.')['mines'], [])
        self.assertEqual(tags('COD', 'La mine de coltan de Rubaya')['mines'], ['rubaya'])

    def test_support_context_denials_and_boundaries(self):
        self.assertEqual(tags('SDN', 'Egypt hosts refugees from the Rapid Support Forces war.')['sponsors'], [])
        self.assertEqual(tags('SDN', 'The UAE hosts a summit. Support for the RSF.')['sponsors'], [])
        hit = tags('SDN', 'The United Arab Emirates denies supporting the RSF. SAFETY.')
        self.assertEqual(hit['denials'], ['ae'])
        self.assertEqual(hit['sponsors'], ['ae'])
        self.assertEqual(hit['actors'], ['rsf'])
        self.assertEqual(tags('MOZ', 'The FADM and RDF conducted joint operations.')['sponsors'], ['rw'])
        self.assertEqual(tags('MOZ', 'EU assistance to schools. FADM patrols.')['sponsors'], [])

    def test_visible_content_only(self):
        text = '<p>' + 'Niassa. ' * 60 + '</p>'
        doc = '<div class="c-content c-content--has-shadow">' + text + '<aside><p>Balama</p></aside></div>'
        body, status = articles.extract('zitamar', doc + '<footer><p>FADM</p></footer>')
        self.assertEqual(status, 'preview')
        self.assertNotIn('Balama', body)
        self.assertNotIn('FADM', body)
        self.assertEqual(articles.extract('zitamar', '<div class="c-content"><p>Sign in</p></div>'), ('', 'title'))
        self.assertEqual(articles.extract('un', '<div class="views-field-field-news-story-lead">'+text+'</div>')[1], 'preview')

    def test_full_rss_body_discovers_unmatched_title_without_copying_text(self):
        day = dt.date(2026, 12, 27)
        rss = """<rss xmlns:content="http://purl.org/rss/1.0/modules/content/"><channel><item>
        <link>https://cartamz.com/test</link><title>Informações da semana</title>
        <pubDate>Thu, 24 Dec 2026 12:00:00 +0000</pubDate><description>Balama</description>
        <content:encoded><![CDATA[<p>General Julio dos Santos Jane. FADM. Cabo Delgado’s coast.
        """ + ('unpublished-marker ' * 30) + """</p>]]></content:encoded></item></channel></rss>"""
        rows = refresh.parse('carta', rss, day, True)
        engine = articles.Engine(refresh.SOURCES, lambda url: self.fail(url), lambda *_: '한 주의 소식')
        snap = engine.enrich(countries['MOZ'], rows, {}, refresh.classify)
        row, = snap['items']
        self.assertEqual(row['body'], 'rss')
        self.assertEqual(row['regions'], ['cabo'])
        self.assertEqual(row['people'], ['Júlio dos Santos Jane'])
        self.assertEqual(row['title_matches']['people'], [])
        self.assertNotIn('unpublished-marker', json.dumps(snap))
        self.assertEqual(articles.counts([row], snap['labels'])['combined']['any'], 1)
        engine.translator = lambda *_: self.fail('translation should be cached')
        self.assertEqual(engine.enrich(countries['MOZ'], [row], snap, refresh.classify)['items'], [row])

    def test_rate_limit_and_failed_translation_preserve_titles(self):
        calls = []
        def limited(url):
            calls.append(url)
            raise BlockingIOError()
        engine = articles.Engine(refresh.SOURCES, limited, lambda *_: '')
        rows = [dict(title='War in Sudan', source='dabanga', date='2026-12-20', url=url) for url in (
            'https://www.dabangasudan.org/a', 'https://www.dabangasudan.org/b', 'https://example.com/no')]
        result = engine.enrich(countries['SDN'], rows, {}, refresh.classify)
        self.assertEqual(calls, [rows[0]['url']])
        self.assertEqual(len(result['items']), 2)
        self.assertEqual(result['items'][0]['body'], 'title')
        self.assertEqual(result['items'][0]['translation'], 'pending')

    def test_title_translation_rejects_service_messages(self):
        with patch.object(articles, 'fetch_page', return_value=json.dumps(
                dict(responseStatus=200, responseData={'translatedText': 'QUOTA EXCEEDED'}))) as request:
            self.assertEqual(articles.translate('carta', 'Notícias'), '')
            self.assertIn('pt%7Cko', request.call_args.args[0])


class ContextTests(unittest.TestCase):
    def test_country_statements_do_not_promote_spokespersons_to_sponsors(self):
        row = tags('SDN', 'The UK expressed concern over fighting. Egypt condemned the RSF attacks.')
        self.assertEqual(set(row['related']), {'gb', 'eg'})
        self.assertEqual(row['contexts']['eg'], ['우려·규탄'])
        self.assertEqual(row['sponsors'], [])
        self.assertNotIn('eg', tags('SDN', 'Egypt condemned UAE support for the RSF.')['sponsors'])
        self.assertFalse(tags('SDN', 'Egypt expressed support for a ceasefire with the RSF.')['sponsors'])
        self.assertEqual(tags('MOZ', 'Portugal provided aid after the storm.')['contexts']['pt'], ['지원 표현'])

    def test_supply_and_training_variants(self):
        row = tags('SDN', 'The UAE allegedly supplied weaponry to the RSF. The UAE denied the allegation.')
        self.assertEqual(row['sponsors'], ['ae'])
        self.assertEqual(row['denials'], ['ae'])
        self.assertEqual(tags('COD', 'Le M23 a avancé. Un soutien militaire du Rwanda à cette coalition est évoqué.')['sponsors'], ['rw'])
        self.assertEqual(tags('MOZ', 'Pelotões das FADM treinados pela UE.')['sponsors'], ['eu'])
        self.assertEqual(tags('SDN', 'Saudi Arabia backed the SAF.')['sponsors'], ['sa'])

    def test_regional_and_unregistered_mines(self):
        self.assertEqual(tags('SDN', 'At the Mridan gold mine in Talodi.')['other_mines'], ['mridan'])
        self.assertEqual(tags('SDN', 'At the Mridan gold mine in Talodi.')['nearby'], ['taqula'])
        self.assertFalse(tags('SDN', 'At the Mridan gold mine in Talodi.')['mines'])
        self.assertFalse(tags('MOZ', 'Balama reported flooding. A graphite project opened elsewhere.')['nearby'])
        for phrase in ['graphite mine in the district of Balama', 'mina de grafite no distrito de Balama']:
            hit = tags('MOZ', phrase)
            self.assertEqual(hit['mines'], ['balama'])
            self.assertEqual(hit['nearby'], [])
        self.assertFalse(tags('MOZ', 'MRM requested a meeting.')['mines'])

    def test_country_boundaries_and_acronyms(self):
        self.assertEqual(tags('MOZ', 'Mozambique will pay us US$1 million in US dollars.')['related'], [])
        self.assertEqual(tags('COD', 'South Sudan hosted refugees.')['related'], ['ss'])
        self.assertEqual(tags('SDN', 'U.S. officials met Qatar for peace talks.')['contexts']['qa'], ['중재·외교'])
        self.assertEqual(tags('COD', 'La France exprime sa préoccupation.')['contexts']['fr'], ['우려·규탄'])

    def test_local_dates_and_atom_scope(self):
        data = """<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>UK statement on Sudan</title>
        <updated>2026-12-18T01:00:00Z</updated><link href="https://www.gov.uk/government/news/statement"/></entry>
        <entry><title>Other statement on Sudan</title><updated>2026-12-22</updated>
        <link href="https://example.com/spoof"/></entry></feed>"""
        row, = refresh.parse('uk_sd', data, dt.date(2026, 12, 27))
        self.assertEqual(row['date'], '2026-12-18')
        rss = """<rss><channel><item><title>La mine de coltan de Rubaya</title>
        <pubDate>04 Déc 2026 05:48:00 +0000</pubDate><link>https://fr.mongabay.com/2026/12/a/</link>
        </item></channel></rss>"""
        self.assertEqual(refresh.parse('mongabay', rss, dt.date(2026, 12, 27))[0]['date'], '2026-12-04')
