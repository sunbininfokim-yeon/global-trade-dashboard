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
import unicodedata
from urllib.parse import urljoin, urlsplit
import xml.etree.ElementTree as ET

DATA = Path(__file__).resolve().parents[2] / 'public/data'
OUTPUT = DATA / 'africa_watch_v1.json'
SOURCES = {
    'actualite': ('Actualité.cd', 'https://actualite.cd/', 'html'),
    'seven': ('7sur7.cd', 'https://7sur7.cd/', 'html'),
    'okapi': ('Radio Okapi', 'https://www.radiookapi.net/rss.xml', 'rss'),
    'au': ('아프리카연합', 'https://au.int/en/pressreleases', 'html'),
    'un': ('UN News', 'https://news.un.org/feed/subscribe/en/news/region/africa/feed/rss.xml', 'rss'),
    'hrw': ('HRW', 'https://www.hrw.org/africa/democratic-republic-congo', 'html'),
    'iris': ('프랑스 IRIS', 'https://www.iris-france.org/feed/', 'rss'),
}
TOPIC = ('Kivu', 'Ituri', 'MONUSCO', 'Rwanda', 'Rwandaise', 'Rwandan', 'DR Congo', 'DRC', 'RDC',
         'Democratic Republic of the Congo', 'Democratic Republic of Congo')
SIGNALS = {
    '소속·직위': 'nommé|nomination|rejoint|ralliement|transfuge|défection|quitte|démission|intronisé|mwami|chef coutumier|defects|joins|appointed|resigns',
    '대립·협력': 'alliance|soutien|coalition|affrontements|cessez le feu|accord|clashes|ceasefire|support|fighting',
    '통제·광업': 'contrôle|prend|reprise|occupation|sous contrôle|coltan|mine|mines|minier|taxe|seizes|control|mining|gold',
}


def norm(value):
    plain = unicodedata.normalize('NFKD', value.casefold()).encode('ascii', 'ignore').decode()
    return ' ' + re.sub('[^a-z0-9]+', ' ', plain).strip() + ' '


def classify(title, country):
    text = norm(title)
    def matches(aliases):
        return any(norm(a) in text for a in aliases if norm(a).strip())
    fronts = [f['id'] for f in country['fronts'] if matches(f['aliases'])]
    people = [p['latin'] for p in country['people'] if matches(p['aliases'])]
    actors = [a['id'] for a in country['actors'] if matches(a['aliases'])]
    flags = [k for k, words in SIGNALS.items() if matches(words.split('|'))]
    conflict = matches(('violence', 'fighting', 'kills', 'killings', 'truce', 'war', 'guerre',
                        'attack', 'attaques', 'agression', 'conflit', 'conflict', 'bombardements',
                        'affrontent', 'rebelles', 'armée', 'armés', 'milices', 'crise sécuritaire',
                        'peace', 'paix', 'peacekeepers', 'civilians', 'hostilities', 'peacekeeping'))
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


def parse(source, body, today):
    _, base, mode = SOURCES[source]
    if mode == 'html':
        parser = Anchors()
        parser.feed(body)
        links = parser.links
    else:
        if '<!DOCTYPE' in body.upper():
            raise ValueError('unexpected document')
        links = []
        for item in ET.fromstring(body).findall('./channel/item'):
            try:
                day = email.utils.parsedate_to_datetime(item.findtext('pubDate') or '').date()
            except (ValueError, TypeError, OverflowError):
                continue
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
        if source == 'hrw' and not parts.path.startswith(('/news/', '/report/')):
            continue
        if len(rows.get(url, {}).get('title', '')) >= len(title):
            continue
        rows[url] = dict(url=url, title=title, date=day, source=source)
    if not rows:
        raise ValueError('no dated links')
    return list(rows.values())


def fetch(key):
    return subprocess.run(['curl', '--proto', '=https', '--fail', '--silent', '--show-error',
                           '--location', '--max-redirs', '3', '--max-time', '20', '--retry', '1',
                           '--max-filesize', '4000000', SOURCES[key][1]],
                          capture_output=True, check=True, timeout=50).stdout.decode('utf-8-sig')


def collect(country, previous, now, loader=fetch):
    today = now.date()
    cutoff = (today - dt.timedelta(days=45)).isoformat()
    state, found = {}, []
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        jobs = {key: pool.submit(loader, key) for key in SOURCES}
        for key, job in jobs.items():
            label, url, _ = SOURCES[key]
            meta = state[key] = dict(label=label, url=url)
            try:
                rows = parse(key, job.result(), today)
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
    for row in previous.get('items', []) + found:
        if row['source'] not in state or not cutoff <= row['date'] <= today.isoformat():
            continue
        if result := classify(row['title'], country):
            key = row['url'].replace('/index.php/', '/').rstrip('/')
            unique[key] = {**row, **result}
    rows = sorted(unique.values(), key=lambda row: (row['date'], row['url']), reverse=True)
    return dict(schema='africa_watch_v1', iso=country['iso'], checked=now.isoformat(timespec='seconds'),
                sources=state, items=rows[:300])


if __name__ == '__main__':
    countries = json.loads((DATA / 'africa_conflicts_v1.json').read_text())['countries']
    country = next(c for c in countries if c['iso'] == 'COD')
    previous = json.loads(OUTPUT.read_text()) if OUTPUT.exists() else {}
    snapshot = collect(country, previous, dt.datetime.now(dt.timezone.utc))
    print(len(snapshot['items']), {k: v['status'] for k, v in snapshot['sources'].items()})
    temp = OUTPUT.with_suffix('.tmp')
    temp.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + '\n')
    temp.replace(OUTPUT)
