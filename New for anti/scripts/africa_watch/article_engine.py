"""Match public article text locally. Only labels and reference metadata leave this module."""
import concurrent.futures
import html
import json
import re
import subprocess
import time
from urllib.parse import urlencode, urlsplit

from bs4 import BeautifulSoup
from article_context import COUNTRIES, OTHER_MINES, NEARBY, links, norm

RULES_VERSION = 2

# IDs from the reviewed registry stay stable. Extra names are discovery filters only.
AREAS = {
    'COD': {
        'north-kivu': '북키부|Nord Kivu|North Kivu', 'south-kivu': '남키부|Sud Kivu|South Kivu',
        'ituri': '이투리|Ituri', 'bukavu': '부카부|Bukavu', 'kalehe': '칼레헤|Kalehe',
        'beni': '베니|Beni', 'namoya': '나모야|Namoya',
    },
    'SDN': {
        'south-kordofan': '남코르도판|South Kordofan|Southern Kordofan|South Kurdufan|Nuba Mountains',
        'north-kordofan': '북코르도판|North Kordofan|Northern Kordofan|North Kurdufan',
        'west-kordofan': '서코르도판|West Kordofan|Western Kordofan|West Kurdufan',
        'darfur': '다르푸르|Darfur|Darfour', 'khartoum': '하르툼|Khartoum',
        'nyala': '니알라|Nyala', 'zalingei': '잘링게이|Zalingei|Zalingi',
        'fasher': '엘파셰르|Fasher|Fashir', 'blue-nile': '청나일|Blue Nile',
        'gedaref': '게다레프|Gedaref|Gadarif', 'kassala': '카살라|Kassala',
        'gezira': '게지라|Jazirah|Gezira|Gezira State', 'kadugli': '카두글리|Kadugli|Kadogli',
    },
    'MOZ': {
        'cabo': '카보델가두|Cabo Delgado', 'macomia': '마코미아|Macomia',
        'namuno': '나무누|Namuno', 'ancuabe': '안쿠아베|Ancuabe', 'niassa': '니아사|Niassa',
        'pemba': '펨바|Pemba', 'palma': '팔마|Palma', 'nampula': '남풀라|Nampula',
        'mocimboa': '모심보아다프라이아|Mocimboa da Praia', 'nangade': '낭가드|Nangade',
    },
}
GROUPS = {
    'COD': {'rwanda': '르완다 정부군|Rwandan forces|armée rwandaise|forces rwandaises'},
    'SDN': {'splmn': '수단인민해방운동 북부(SPLM-N)|SPLM-N|SPLM North|SPLM/A-N'},
    'MOZ': {'naparama': '나파라마|Naparama|Naparamas|Namparamas',
            'rdf': '르완다 정부군 (RDF)|RDF|Rwanda Defence Force|Rwandan forces|forças ruandesas|forças de defesa do Ruanda',
            'ism': 'IS 모잠비크 지부|Islamic State Mozambique|Islamic State fighters|Islamic State militants|ISIS-M'},
}
PROVIDERS = {
    'COD': {'rw': '르완다군|Rwanda|Rwandan|rwandais|rwandaise|RDF|Kigali'},
    'SDN': {'ae': '아랍에미리트 (UAE)|UAE|United Arab Emirates|Emirati|Abu Dhabi',
            'ir': '이란|Iran|Iranian|Tehran', 'eg': '이집트|Egypt|Egyptian|Cairo',
            'et': '에티오피아|Ethiopia|Ethiopian|Addis Ababa', 'sa': '사우디아라비아|Saudi Arabia|Saudi'},
    'MOZ': {'rw': '르완다군|Rwanda|RDF|Rwandan|ruandeses|ruandesas|Ruanda',
            'eu': '유럽연합 (EU)|European Union|EU|União Europeia|UE|EUMAM'},
}
# Qualifiers must name the facility, not merely share a paragraph with a town or operator.
FACILITIES = {
    'balama': 'graphite mine in the Balama district|graphite mine in the district of Balama|graphite mine at Balama|mina de grafite no distrito de Balama|Balama graphite|Balama mine|mina de grafite de Balama|Balama graphite operation',
    'montepuez': 'ruby mine in Montepuez|Montepuez Ruby Mining|Montepuez ruby mine|mina de rubis de Montepuez|Gemrock ruby mine',
    'bajoun': 'Bajoun gold mine|Bajoun mine|Bajoun gold|Bajoun mining|Bajoun market|gold market in Bajoun',
    'taqula': 'Taqula mine|Taqula gold|Taqula mining|Takola gold mine|Takola mine|mine at Al Taqula',
}
NON_PLACES = {'Syrah Resources', 'Twigg Exploration', 'Gemrock', 'Gemfields', 'Alphamin', 'Twirwaneho'}


def registry(country):
    iso = country['iso']
    labels, names = {}, {}
    def add(group, key, label, aliases):
        labels.setdefault(group, {}).setdefault(key, label)
        names.setdefault(group, {}).setdefault(key, []).extend(norm(a) for a in aliases if norm(a).strip())
    for f in country.get('fronts', []):
        add('regions', f['id'], f['title'], set(f['aliases']) - NON_PLACES)
    for s in country['sites']:
        key = s['key']
        if country.get('regional'):
            place = {'bajoun': '게디르·바준', 'taqula': '탈로디·알타쿨라'}.get(key, s['name'])
            add('regions', key, place + ' 일대', set(s['aliases']) - NON_PLACES)
        patterns = FACILITIES.get(key, '').split('|') if key in FACILITIES else [
            phrase for name in (['Bisie', 'Mpama North', 'Mpama South'] if key == 'bisie' else [key])
            for phrase in (name+' mine', name+' mining', name+' gold mine', name+' tin mine',
                           name+' coltan mine', 'mine de '+name, 'mines de '+name,
                           'site minier de '+name, 'mine d or de '+name, 'mine de coltan de '+name)]
        add('mines', key, s['name']+' · '+s['mineral'], patterns)
        if key in NEARBY:
            add('nearby', key, labels['regions'].get(key, s['name'] + ' 일대'), [])
    for key, entry in OTHER_MINES.get(iso, {}).items():
        label, *aliases = entry.split('|')
        add('other_mines', key, label, aliases)
    for key, entry in COUNTRIES.items():
        if key != {'COD': 'cd', 'SDN': 'sd', 'MOZ': 'mz'}[iso]:
            label, *aliases = entry.split('|')
            add('related', key, label, aliases)
    for a in country['actors']:
        add('actors', a['id'], a['name'], a['aliases'])
    for p in country['people']:
        add('people', p['latin'], p['name'], p['aliases'])
    for group, extra in [('regions', AREAS), ('actors', GROUPS), ('sponsors', PROVIDERS)]:
        for key, value in extra[iso].items():
            label, *aliases = value.split('|')
            add(group, key, label, aliases)
    return labels, names


def match(text, names, iso):
    plain = norm(text)
    def hits(group, value):
        return [k for k, aliases in names[group].items() if any(a in value for a in aliases)]
    result = {k: hits(k, plain) for k in names if k not in ('related', 'sponsors', 'nearby')}
    if iso == 'MOZ' and ' mrm ' in plain and any(
            ' mrm ' in norm(line) and re.search(r'\b(?:ruby|rubies|rubis)\b', norm(line))
            for line in re.split(r'[.!?;\n]+', text)):
        if 'montepuez' not in result['mines']:
            result['mines'].append('montepuez')
    return links(text, names, iso, result)


SELECTORS = {
    'hrw_sudan': '.article-body', 'mongabay': '.single .post',
    'guardian_sd': '.article-body-commercial-selector', 'guardian_cd': '.article-body-commercial-selector',
    'uk_sd': '.govspeak', 'uk_cd': '.govspeak',
    'mmj': '.td-post-content', 'mmj_balama': '.td-post-content',
    'actualite': '.post-default', 'seven': 'article .field--name-body', 'swm': '.body.markup',
    'zitamar': '.c-content', 'carta': '.itemFullText', 'hrw': '.article-body',
    'okapi': '.field-name-body', 'au': '.field-name-body, .field--name-body',
}


def extract(source, markup, rss=False):
    soup = BeautifulSoup(markup, 'html.parser')
    limited = bool(soup.select_one('.c-content--has-shadow, .paywall, .subscription-required'))
    for node in soup.select('script,style,aside,nav,footer,form,figure,.related,.yarpp,.sharedaddy,'
                            '.jp-relatedposts,.wp-block-latest-posts,.subscription-widget,.subscribe-widget'):
        node.decompose()
    if rss:
        roots = [soup]
        limited |= source in ('zitamar', 'swm')
    elif source == 'un':
        roots = soup.select('.field--name-field-text-column')
        limited |= not roots
        roots = soup.select('.views-field-field-news-story-lead')[:1] + roots
    else:
        roots = soup.select(SELECTORS.get(source, '.entry-content, [itemprop="articleBody"]'))[:1]
    paragraphs = []
    for root in roots:
        for p in root.select('p, li'):
            value = ' '.join(p.get_text(' ', strip=True).split())
            if not value or value.startswith(('Already have an account', 'The post ', 'Lire aussi',
                                              'Read also', 'Leia também', 'Sudan War Monitor is a reader')):
                continue
            if p.find('a') and p.a.get_text(' ', strip=True) == value:
                continue
            if source == 'actualite' and re.fullmatch(r'[A-Z][^.!?]{1,42}, à [^.!?]{2,28}', value):
                continue
            paragraphs.append(value)
    text = '\n'.join(paragraphs)[:120000]
    if len(text) < 100:
        return '', 'title'
    return text, 'preview' if limited or len(text) < 400 else ('rss' if rss else 'page')


def fetch_page(url):
    res = subprocess.run(['curl', '--proto', '=https', '--globoff', '-fsS', '--max-time', '9',
                          '--max-filesize', '3000000', '--write-out', '\n%{http_code}', url],
                         capture_output=True, timeout=11)
    body, _, status = res.stdout.rpartition(b'\n')
    if status == b'429':
        raise BlockingIOError('rate limited')
    return body.decode('utf-8-sig') if not res.returncode and status == b'200' else ''


def translate(source, title):
    lang = 'fr' if source in ('actualite', 'seven', 'prunelle', 'okapi', 'iris', 'mongabay') else (
        'pt' if source.startswith(('aim','carta','diario')) else 'en')
    if source.startswith('aim') and re.search(r'\b(?:the|government|terrorists|in|and|from|with|displaced|for)\b', norm(title)):
        lang = 'en'
    if len(title.encode()) > 500:
        return ''
    url = 'https://api.mymemory.translated.net/get?' + urlencode({'q': title, 'langpair': lang + '|ko'})
    response = json.loads(fetch_page(url))
    if response.get('responseStatus') != 200:
        return ''
    text = html.unescape(response['responseData']['translatedText']).strip()
    return text if re.search('[가-힣]', text) and len(text) <= 500 else ''


class Engine:
    def __init__(self, sources, page_loader=fetch_page, translator=translate):
        self.sources = sources
        self.page_loader = page_loader
        self.translator = translator
        self.blocked = set()
        self.deadline = time.monotonic() + 290
        self.translations_left = 36

    def enrich(self, country, candidates, previous, classify):
        iso = country['iso']
        labels, names = registry(country)
        front_ids = {f['id'] for f in country.get('fronts', [])} or {s['key'] for s in country['sites']}
        old = {r['url'].replace('/index.php/', '/').rstrip('/'): r for r in previous.get('items', [])}
        rows, jobs = [], {}
        for item in candidates:
            source, title, url = item['source'], item['title'], item['url']
            parts = urlsplit(url)
            if parts.scheme != 'https' or parts.netloc != urlsplit(self.sources[source][1]).netloc:
                continue
            prior = old.get(url.replace('/index.php/', '/').rstrip('/'), {})
            if prior.get('title') != title:
                prior = {}
            base = classify(title, country, source)
            by_title = match(title, names, iso)
            body, status = extract(source, item['_rss'], True) if item.get('_rss') else ('', 'title')
            body_tags = match(body, names, iso)
            direct = by_title['actors'] or by_title['mines'] or (iso != 'COD' and by_title['people'])
            discovery = body_tags['mines'] or body_tags['actors'] or (
                body_tags['regions'] and (body_tags['people'] or re.search(
                    r'\b(insurgents?|massacre|rebels?|terroristas|attacks?|ataques?|clashes|affrontements)\b', norm(body))))
            local = source not in ('un', 'au', 'iris')
            # Targeted feeds must also carry a mining or conflict signal.
            if source in ('uk_cd', 'uk_sd', 'hrw_sudan', 'mmj_balama'):
                direct = True
            elif source in ('guardian_cd', 'guardian_sd'):
                direct = re.search(r'\b(?:sudan|sudanese|rwanda backed|m23|rsf|darfur)\b', norm(title))
                base = None
            elif source in ('dabanga_gold', 'dabanga_economy'):
                direct = re.search(r'\b(?:gold|mining|miners|mine|shaft collapse|ceasefire)\b', norm(title))
                base = discovery = None
            elif source == 'mmj':
                direct = re.search(r'\b(?:ruby|rubies|graphite|montepuez|balama|illegal extraction)\b', norm(title))
                base = None
            elif source == 'mongabay':
                direct = by_title['mines'] or by_title['regions']
            elif source.startswith(('aim_', 'carta_')):
                direct = (direct or body_tags['mines'] or body_tags['sponsors'] or
                          (body_tags['regions'] and re.search(r'\b(?:displaced|terrorismo|terrorists|deslocados|insurgentes)\b', norm(title))))
                base = discovery = None
            if not (base or (local and (direct or discovery)) or (prior.get('body_matches') and not body)):
                continue
            row = dict(source=source, title=title, date=item['date'], url=url, title_matches=by_title,
                       signals=(base or {}).get('signals', []), body_matches=body_tags, body=status)
            if prior.get('title_ko') and prior.get('translation'):
                row.update(title_ko=prior['title_ko'], translation=prior['translation'])
            rows.append(row)
            if status != 'rss':
                if prior.get('rules') == RULES_VERSION and prior.get('body') in ('page', 'rss', 'preview'):
                    row.update(body_matches=prior['body_matches'], body=prior['body'])
                if row['body'] not in ('page', 'rss'):
                    jobs.setdefault(parts.netloc, []).append(row)
            if len(rows) == 300:
                break

        def read_host(job):
            host, batch = job
            for row in batch[:25]:
                if host in self.blocked or time.monotonic() > self.deadline:
                    break
                url = row['url'].replace('news.un.org/feed/view/', 'news.un.org/')
                try:
                    text, status = extract(row['source'], self.page_loader(url))
                except BlockingIOError:
                    self.blocked.add(host)
                    break
                except (OSError, ValueError, subprocess.SubprocessError):
                    continue
                if text:
                    row.update(body_matches=match(text, names, iso), body=status)
                if self.page_loader is fetch_page:
                    time.sleep(.35)

        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
            list(pool.map(read_host, jobs.items()))
        for row in rows:
            row['rules'] = RULES_VERSION
            for group in [*labels, 'denials']:
                row[group] = list(dict.fromkeys(row['title_matches'][group] + row['body_matches'][group]))
            # A facility explicitly named in either part takes priority over proximity.
            for part in ('title_matches', 'body_matches'):
                row[part]['nearby'] = [k for k in row[part]['nearby'] if k not in row['mines']]
            row['nearby'] = [k for k in row['nearby'] if k not in row['mines']]
            row['contexts'] = {}
            for key in row['related']:
                kinds = [m for part in ('title_matches', 'body_matches') for m in row[part]['contexts'].get(key, [])]
                if key in row['sponsors']:
                    kinds = ['지원·협력 문맥'] + [m for m in kinds if m != '지원 표현']
                if key in row['denials']:
                    kinds.append('부인 표현')
                row['contexts'][key] = list(dict.fromkeys(kinds)) or ['언급']
            row['fronts'] = [key for key in row['regions'] if key in front_ids]
            if not row.get('title_ko') and self.translations_left and time.monotonic() < self.deadline:
                self.translations_left -= 1
                try:
                    ko = self.translator(row['source'], row['title'])
                except BlockingIOError:
                    self.translations_left = 0
                    ko = ''
                except (ValueError, KeyError, TypeError, AttributeError, OSError, subprocess.SubprocessError):
                    ko = ''
                if ko:
                    row.update(title_ko=ko, translation='machine')
            row.setdefault('translation', 'pending')
        return dict(labels=labels, items=rows)


def counts(items, groups):
    def hits(field):
        rows = [r[field] if field else r for r in items]
        return {**{key: sum(bool(r[key]) for r in rows) for key in groups},
                'any': sum(any(r[k] for k in groups) for r in rows)}
    return {'total': len(items), 'title': hits('title_matches'), 'combined': hits(None),
            'coverage': {mode: sum(r['body'] == mode for r in items) for mode in ('page', 'rss', 'preview', 'title')}}
