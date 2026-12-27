"""Collect discovery metadata only. Never mutate reviewed conflict records."""
import concurrent.futures
import datetime as dt
import email.utils
import html
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import urljoin, urlsplit
import xml.etree.ElementTree as ET

from article_engine import Engine, counts, norm

DATA = Path(__file__).resolve().parents[2] / 'public/data'
OUTPUT = DATA / 'africa_watch_v1.json'
SOURCES = {
    'mongabay': ('Mongabay Afrique · 루바야', 'https://fr.mongabay.com/feed/?s=Rubaya', 'rss'),
    'guardian_cd': ('The Guardian · 콩고', 'https://www.theguardian.com/world/congo/rss', 'rss'),
    'uk_cd': ('영국 정부 · 대호수 지역', 'https://www.gov.uk/search/news-and-communications.atom?world_locations%5B%5D=democratic-republic-of-the-congo', 'atom'),
    'dabanga_economy': ('Radio Dabanga · 경제', 'https://www.dabangasudan.org/en/all-news/category/economy/feed', 'rss'),
    'dabanga_gold': ('Radio Dabanga · 금광', 'https://www.dabangasudan.org/en/feed/?s=gold', 'rss'),
    'hrw_sudan': ('HRW · 수단', 'https://www.hrw.org/africa/sudan', 'html'),
    'uk_sd': ('영국 정부 · 수단', 'https://www.gov.uk/search/news-and-communications.atom?world_locations%5B%5D=sudan', 'atom'),
    'guardian_sd': ('The Guardian · 수단', 'https://www.theguardian.com/world/sudan/rss', 'rss'),
    'aim_balama': ('AIM · 발라마', 'https://aimnews.org/feed/?s=Balama', 'rss'),
    'aim_montepuez': ('AIM · 몬테푸에즈', 'https://aimnews.org/feed/?s=Montepuez', 'rss'),
    'carta_rw': ('Carta · 르완다', 'https://cartamz.com/feed/?s=Ruanda', 'rss'),
    'carta_montepuez': ('Carta · 몬테푸에즈', 'https://cartamz.com/feed/?s=Montepuez', 'rss'),
    'mmj': ('Mozambique Mining Journal', 'https://mozambiqueminingjournal.com/feed/', 'rss'),
    'mmj_balama': ('Mozambique Mining Journal · 발라마', 'https://mozambiqueminingjournal.com/feed/?s=balama', 'rss'),
    'gemfields': ('Gemfields · 기업 공시', 'https://www.gemfieldsgroup.com/feed/', 'rss'),
    'diario': ('Diário Económico', 'https://www.diarioeconomico.co.mz/feed/', 'rss'),

    'prunelle': ('La Prunelle RDC', 'https://laprunellerdc.cd/feed/', 'rss'),
    'ipis': ('벨기에 IPIS', 'https://ipisresearch.be/feed/', 'rss'),
    'dabanga': ('Radio Dabanga', 'https://www.dabangasudan.org/en/feed', 'rss'),
    'darfur24': ('Darfur24', 'https://darfur24.com/en/feed/', 'rss'),
    'swm': ('Sudan War Monitor', 'https://sudanwarmonitor.com/feed', 'rss'),
    'carta': ('Carta de Moçambique', 'https://cartamz.com/feed/', 'rss'),
    'aim': ('Agência de Informação de Moçambique', 'https://aimnews.org/feed/', 'rss'),
    'zitamar': ('Zitamar News', 'https://www.zitamar.com/rss/', 'rss'),
    'actualite': ('Actualité.cd', 'https://actualite.cd/', 'html'),
    'seven': ('7sur7.cd', 'https://7sur7.cd/', 'html'),
    'okapi': ('Radio Okapi', 'https://www.radiookapi.net/rss.xml', 'rss'),
    'au': ('아프리카연합', 'https://au.int/en/pressreleases', 'html'),
    'un': ('UN News', 'https://news.un.org/feed/subscribe/en/news/region/africa/feed/rss.xml', 'rss'),
    'hrw': ('HRW', 'https://www.hrw.org/africa/democratic-republic-congo', 'html'),
    'iris': ('프랑스 IRIS', 'https://www.iris-france.org/feed/', 'rss'),
}
COMMON = ('un', 'au', 'iris')
BY_COUNTRY = {
    'COD': ('actualite', 'seven', 'okapi', 'hrw', 'prunelle', 'ipis', 'mongabay', 'guardian_cd', 'uk_cd'),
    'SDN': ('dabanga', 'darfur24', 'swm', 'dabanga_economy', 'dabanga_gold',
            'hrw_sudan', 'uk_sd', 'guardian_sd'),
    'MOZ': ('carta', 'aim', 'zitamar', 'aim_balama', 'aim_montepuez', 'carta_rw', 'carta_montepuez',
            'mmj', 'mmj_balama', 'gemfields', 'diario'),
}
TOPIC = ('Kivu', 'Ituri', 'MONUSCO', 'Rwanda', 'Rwandaise', 'Rwandan', 'DR Congo', 'DRC', 'RDC',
         'Democratic Republic of the Congo', 'Democratic Republic of Congo')
SIGNALS = {
    '소속·직위': 'nommé|nomination|rejoint|ralliement|transfuge|défection|quitte|démission|intronisé|mwami|chef coutumier|defects|joins|appointed|resigns',
    '대립·협력': 'alliance|soutien|coalition|affrontements|cessez le feu|accord|clashes|ceasefire|support|fighting',
    '후원·자금': 'funding|financing|arms supplies|soutien militaire|financement|financiamento|apoio militar|weapons|sanctions|sanções',
    '통제·광업': 'grafite|rubis|mineração|ruby|graphite|contrôle|prend|reprise|occupation|sous contrôle|coltan|mine|mines|minier|taxe|seizes|control|mining|gold',
}


def classify(title, country, source=None):
    text = norm(title)
    def matches(aliases):
        return any(norm(a) in text for a in aliases if norm(a).strip())
    fronts = [f['id'] for f in country.get('fronts', []) if matches(f['aliases'])]
    if country.get('regional'):
        fronts = [s['key'] for s in country['sites'] if matches(s['aliases'])]
    people = [p['latin'] for p in country['people'] if matches(p['aliases'])]
    actors = [a['id'] for a in country['actors'] if matches(a['aliases'])]
    flags = [k for k, words in SIGNALS.items() if matches(words.split('|'))]
    conflict = matches(('violence', 'fighting', 'kills', 'killings', 'truce', 'war', 'guerre',
                        'attack', 'attaques', 'agression', 'conflit', 'conflict', 'bombardements',
                        'affrontent', 'rebelles', 'armée', 'armés', 'milices', 'crise sécuritaire',
                        'peace', 'paix', 'peacekeepers', 'civilians', 'hostilities', 'peacekeeping'))
    if country.get('regional'):
        sudan = country['iso'] == 'SDN'
        places = ('Sudan', 'Sudanese', 'Kordofan', 'Kurdufan', 'Darfur', 'Khartoum') if sudan else (
            'Mozambique', 'Moçambique', 'Cabo Delgado', 'Macomia', 'Ancuabe', 'Namuno', 'Pemba', 'Palma')
        local = source in BY_COUNTRY[country['iso']]
        relevant = conflict or matches(('drone', 'drones', 'attack', 'attacks', 'strikes', 'ataque',
            'ataques', 'insurgentes', 'terrorismo', 'terroristas', 'conflito', 'mine', 'mining',
            'gold', 'ruby', 'rubies', 'grafite', 'rubis', 'graphite', 'mineração', 'armed',
            'militares', 'tropas', 'shelling', 'clashes', 'armed forces', 'airstrikes'))
        if sudan and matches(('South Sudan', 'South Sudanese')) and not (actors or fronts or matches(('Kordofan', 'Darfur'))):
            return None
        if not (fronts or people or ((local or matches(places)) and
                (actors or (relevant and (matches(places) or local))))):
            return None
        return dict(fronts=fronts, people=people, actors=actors, signals=flags)
    contextual = matches(TOPIC) or bool(fronts or people)
    specific = set(actors) - {'rwanda', 'crp', 'adf', 'frn'}
    if not (fronts or specific or (actors and (contextual or conflict)) or (conflict and (people or matches(TOPIC)))
            or ('소속·직위' in flags and people)
            or (matches(TOPIC) and matches(('coltan', 'mines', 'mining', 'minier', 'cessez le feu', 'ceasefire')))):
        return None
    return dict(fronts=fronts, people=people, actors=actors, signals=flags)


class Anchors(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.href = None

    def handle_starttag(self, tag, attrs):
        if tag == 'a':
            self.href, self.parts = dict(attrs).get('href'), []

    def handle_data(self, data):
        if self.href:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag == 'a' and self.href:
            match = re.search(r'/(20\d\d)/?(\d\d)/?(\d\d)/', self.href)
            if match:
                self.links.append((self.href, ' '.join(self.parts), '-'.join(match.groups())))
            self.href = None


def parse(source, body, today, include_content=False):
    content = {}
    _, base, mode = SOURCES[source]
    if mode == 'html':
        parser = Anchors()
        parser.feed(body)
        links = parser.links
    else:
        if '<!DOCTYPE' in body.upper():
            raise ValueError('unexpected document')
        links = []
        root = ET.fromstring(body)
        if mode == 'atom':
            for entry in root.findall('{*}entry'):
                link = entry.find('{*}link')
                if link is not None:
                    date = entry.findtext('{*}published') or entry.findtext('{*}updated') or ''
                    links.append((link.get('href'), entry.findtext('{*}title'), date[:10]))
        for item in root.findall('./channel/item'):
            try:
                published = item.findtext('pubDate') or ''
                if source == 'mongabay':
                    for fr, en in zip('janv févr mars avr mai juin juil août sept oct nov déc'.split(),
                                      'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()):
                        published = re.sub(r'\b' + fr + r'\.? ', en + ' ', published, flags=re.I)
                day = email.utils.parsedate_to_datetime(published).date()
            except (ValueError, TypeError, OverflowError):
                continue
            if include_content:
                content[item.findtext('link')] = item.findtext('{http://purl.org/rss/1.0/modules/content/}encoded') or ''
            links.append((item.findtext('link'), item.findtext('title'), day.isoformat()))
    rows = {}
    for href, title, day in links:
        title = ' '.join(html.unescape(title or '').split())
        if not href or len(title) < 12 or len(title) > 360:
            continue
        url = urljoin(base, href.strip()).split('#')[0].split('?')[0]
        try:
            parts = urlsplit(url)
            if parts.scheme != 'https' or parts.netloc != urlsplit(base).netloc or dt.date.fromisoformat(day) > today:
                continue
        except ValueError:
            continue
        if source == 'au' and not parts.path.startswith('/en/pressreleases/'):
            continue
        if source in ('hrw', 'hrw_sudan') and not parts.path.startswith(('/news/', '/report/')):
            continue
        if len(rows.get(url, {}).get('title', '')) >= len(title):
            continue
        rows[url] = dict(url=url, title=title, date=day, source=source)
        if content.get(href):
            rows[url]['_rss'] = content[href]
    if not rows:
        raise ValueError('no dated links')
    return list(rows.values())


def fetch(key):
    return subprocess.run(['curl', '--proto', '=https', '--fail', '--silent', '--show-error',
                           '--location', '--max-redirs', '3', '--max-time', '20', '--retry', '1',
                           '--max-filesize', '4000000', SOURCES[key][1]],
                          capture_output=True, check=True, timeout=50).stdout.decode('utf-8-sig')


def collect(country, previous, now, loader=fetch, engine=None):
    today = now.date()
    cutoff = (today - dt.timedelta(days=45)).isoformat()
    state, found = {}, []
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        jobs = {key: pool.submit(loader, key) for key in BY_COUNTRY[country['iso']] + COMMON}
        for key, job in jobs.items():
            label, url, _ = SOURCES[key]
            meta = state[key] = dict(label=label, url=url)
            try:
                rows = parse(key, job.result(), today, bool(engine))
            except (ValueError, ET.ParseError, OSError, subprocess.SubprocessError) as error:
                print(key, type(error).__name__)
                meta.update(status='failed', latest=previous.get('sources', {}).get(key, {}).get('latest'))
                continue
            newest = max(row['date'] for row in rows)
            stale = (today - dt.date.fromisoformat(newest)).days > 10
            meta.update(latest=newest, status='stale' if stale else 'ok', scanned=len(rows))
            found.extend(rows)
    if not found:
        raise RuntimeError('All sources failed. Previous snapshot preserved.')
    # Keep prior candidates when a homepage rotates or one publisher is unavailable.
    unique = {}
    fresh = {}
    for row in found:
        fresh.setdefault(row['url'], row)
    for row in previous.get('items', []) + list(fresh.values()):
        if row['source'] not in state or not cutoff <= row['date'] <= today.isoformat():
            continue
        key = row['url'].replace('/index.php/', '/').rstrip('/')
        if engine:
            unique[key] = row
        elif result := classify(row['title'], country, row['source']):
            unique[key] = {**row, **result}
    rows = sorted(unique.values(), key=lambda row: (row['date'], row['url']), reverse=True)
    payload = engine.enrich(country, rows, previous, classify) if engine else dict(items=rows[:300])
    return dict(schema='africa_watch_v1', iso=country['iso'], checked=now.isoformat(timespec='seconds'),
                sources=state, **payload)


def refresh_all(countries, previous, now, loader=fetch, engine=None):
    # Fetch common feeds once. A failure must never assign an old snapshot a new timestamp.
    cache = {}
    def shared(key):
        if key not in cache:
            cache[key] = loader(key)
        return cache[key]

    snapshots = {}
    refreshed = False
    for country in countries:
        iso = country['iso']
        if iso not in BY_COUNTRY:
            continue
        old = previous if iso == 'COD' else previous.get('countries', {}).get(iso, {})
        try:
            current = collect(country, old, now, shared, engine)
            if engine:
                print(iso, counts(current['items'], current['labels']))
            refreshed = True
        except RuntimeError:
            if not old:
                raise
            print(iso, 'using previous snapshot after total failure')
            current = {k: v for k, v in old.items() if k != 'countries'}
        print(iso, len(current['items']), {k: v['status'] for k, v in current['sources'].items()})
        snapshots[iso] = current
    if not refreshed:
        raise RuntimeError('All countries failed. Previous snapshot preserved.')
    # Preserve the v1 top-level COD contract for older clients.
    return {**snapshots.pop('COD'), 'countries': snapshots}


if __name__ == '__main__':
    countries = json.loads((DATA / 'africa_conflicts_v1.json').read_text())['countries']
    previous = json.loads(OUTPUT.read_text()) if OUTPUT.exists() else {}
    snapshot = refresh_all(countries, previous, dt.datetime.now(dt.timezone.utc), engine=Engine(SOURCES))
    temp = OUTPUT.with_suffix('.tmp')
    temp.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + '\n')
    temp.replace(OUTPUT)
