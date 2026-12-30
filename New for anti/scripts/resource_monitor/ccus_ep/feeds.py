"""Source-specific news and disclosed data changes. No spatial or fuzzy joins."""
from datetime import date
from email.utils import parsedate_to_datetime
import hashlib
import re
from urllib.parse import urlsplit, unquote
import xml.etree.ElementTree as ET
import json

SODIR = "https://www.sodir.no/en/whats-new/news/rss/"
FEEDS = {
    "explore.xml": SODIR + "exploration-drilling-results/",
    "permits.xml": SODIR + "drilling-permits/",
    "prod.xml": SODIR + "production-figures/",
    "nl.xml": "https://norlights.com/feed/",
    "eia.xml": "https://www.eia.gov/rss/todayinenergy.xml",
    "epafed.json": "https://www.federalregister.gov/api/v1/documents.json?conditions%5Bterm%5D=%22carbon%20sequestration%22%20%22Class%20VI%22&conditions%5Bagencies%5D%5B%5D=environmental-protection-agency&order=newest&per_page=20",
}
KINDS = {"explore.xml":"탐사 결과", "permits.xml":"시추 허가", "prod.xml":"생산 속보",
         "nl.xml":"CO₂ 운송·저장", "eia.xml":"생산 전망"}
WELL = re.compile(r'(?<![\w/])\d{1,4}/\d{1,2}-(?:[A-Z]{1,3}-)?\d+(?: [A-Z]{1,3})?(?![\w/-])')


def record(key, url, title, stamp, agency, kind, region, topic, **extra):
    if urlsplit(url).scheme != 'https' or urlsplit(url).netloc != urlsplit(FEEDS[key]).netloc:
        raise ValueError(('unexpected link', key, url))
    date.fromisoformat(stamp)
    if not title.strip():
        raise ValueError('empty headline')
    return dict(id='release-'+hashlib.sha256(unquote(url).encode()).hexdigest()[:20],
                title=' '.join(title.split()), date=stamp, agency=agency, url=url, kind=kind,
                region=region, topic=topic, feed=key, summary='', facilities=[], **extra)


def parse(key, path):
    if key == 'epafed.json':
        results = json.loads(path.read_bytes())['results']
        if not results:
            raise ValueError('empty Federal Register response')
        for r in results:
            if not re.search(r'\bClass VI\b.*\bPrimacy\b', r['title'], re.I):
                continue
            if not any(a.get('slug') == 'environmental-protection-agency' for a in r['agencies']):
                continue
            stage = {'Rule':'최종 규칙', 'Proposed Rule':'규칙안'}.get(r['type'],'공고')
            item = record(key, r['html_url'], r['title'], r['publication_date'], '미국 EPA · 연방관보',
                          'Class VI ' + stage, 'USA', 'policy', number=r['document_number'])
            item['summary'] = '주정부의 Class VI 심사 권한 관련 문서입니다. 개별 주입정 허가와 구분합니다.'
            yield item
        return
    items = ET.parse(path).findall('./channel/item')
    if not items:
        raise ValueError('empty RSS: '+key)
    for x in items:
        stamp = parsedate_to_datetime(x.findtext('pubDate')).date().isoformat()
        if stamp < '2026-01-01':
            continue
        title, url = x.findtext('title').strip(), x.findtext('link').strip()
        if key == 'nl.xml':
            if not urlsplit(url).path.startswith('/news/'):
                continue
            yield record(key,url,title,stamp,'Northern Lights',KINDS[key],'NOR','ccus')
        elif key == 'eia.xml':
            if (re.search(r'\b(?:oil|natural gas|petroleum)\b',title,re.I)
                    and re.search(r'\b(?:production|output|drilling)\b',title,re.I)):
                yield record(key,url,title,stamp,'미국 EIA','생산 동향·전망','USA','ep')
        else:
            if not urlsplit(url).path.startswith(urlsplit(FEEDS[key]).path.replace('/rss/', '/')):
                continue
            item = record(key,url,title,stamp,'노르웨이 해양청',KINDS[key],'NOR','ep')
            if key in ('permits.xml','explore.xml'):
                item['wells'] = WELL.findall(title)
            if key == 'prod.xml':
                months = 'January February March April May June July August September October November December'.split()
                parts = title.split()
                if parts[-2] in months and parts[-1].isdigit():
                    item['period'] = '%s-%02d' % (parts[-1], months.index(parts[-2])+1)
            yield item


def merge(doc, old, get):
    # Prefer editorial notes to duplicate feed links. Preserve items after the RSS window ends.
    items = {r['id']:r for r in old.get('sources',[]) if r.get('feed') and r['id'].startswith('release-')}
    curated = {unquote(r['url']): r for r in doc['sources']}
    for key,url in FEEDS.items():
        seen = set()
        for r in parse(key,get(url,key)):
            if r['date'] < '2026-01-01':
                continue
            if r['id'] in seen:
                raise ValueError('duplicate feed URL: '+r['url'])
            seen.add(r['id'])
            c = curated.get(unquote(r['url']))
            if c:
                if c['date'] != r['date']:
                    raise ValueError('check date against source: '+r['url'])
                r.update(c)
            items[r['id']] = r
    items.update({r['id']:r for r in doc['sources'] if r['id'] not in items})
    if len({unquote(x['url']) for x in items.values()}) != len(items):
        raise ValueError('duplicate URL')
    doc['sources'] = sorted(items.values(),key=lambda r:(r['date'] or '',r['id']),reverse=True)
    permits = {}
    for r in doc['sources']:
        if r.get('feed') == 'permits.xml':
            for w in r.get('wells',[]):
                permits.setdefault(w,[]).append(r)
    for r in doc['sources']:
        if r.get('feed') == 'explore.xml':
            r['permits'] = []
            for w in r.get('wells',[]):
                matches = [p for p in permits.get(w,[]) if p['date'] <= r['date']]
                if len(matches) == 1:
                    r['permits'].append(matches[0]['id'])


def history(old, doc):
    """Store detected differences separately from publication date. No invented revisions."""
    def values(d):
        rows = {'source/'+r['id']:{k:r.get(k) for k in ('title','date','url','summary','value','availability_pct','emissions_tCO2_GWh','operating_note')}
                for r in d.get('sources',[])}
        for fid,site in d.get('sites',{}).items():
            for month,oil,gas in site.get('monthly',[]):
                rows['production/'+fid+'/'+month] = [oil,gas]
        for area in d.get('areas',[]):
            rows['area/'+area['id']] = {k:area.get(k) for k in ('name','status','raw','content','start','end','metric','annual','reason')}
        for market,series in d.get('markets',{}).items():
            for sample in series['rows']:
                k = '/'.join(('market',market,sample['date'],sample['auction']))
                if k in rows:
                    raise ValueError('duplicate market observation '+k)
                rows[k] = [sample['price'],sample['volume']]
        return rows

    previous, current = values(old), values(doc)
    changes = list(old.get('changes',[]))
    if previous:
        new = sorted(current.keys()-previous.keys())
        updates = [{'key':k,'before':previous[k],'after':current[k]}
                   for k in sorted(previous.keys() & current.keys()) if previous[k]!=current[k]]
        if new or updates:
            from datetime import datetime, timezone
            changes.append(dict(detected_at=datetime.now(timezone.utc).isoformat(), added=new, modified=updates))
    doc['changes'] = changes
