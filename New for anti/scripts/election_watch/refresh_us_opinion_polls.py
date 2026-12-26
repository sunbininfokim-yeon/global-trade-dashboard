#!/usr/bin/env python3
"""미국 여론 지표(usa_opinion_polls_v1): 대통령·의회 지지도, 2028 경선, 주별 지지도, 법안·정책 찬반.

자동 수집은 두 곳뿐이다.
  - VoteHub API (CC BY 4.0): 전국 조사. 조사마다 원문 URL 이 붙어 온다.
  - Emerson College 의 공개 RSS: 주별 대통령 지지도. 한 문장 안에 찬반이 함께 있을 때만 받는다.
나머지(다른 기관의 주별 조사, 법안·정책 문항)는 원문을 대조한 config/usa_polls/opinion_2026.json.

무료 이용 조건을 지킬 수 있는 출처만 쓴다 (사용자 지시 2026-12-26). 기관마다 config 의 source_terms 에
근거를 적고, 적히지 않은 기관의 줄이 있으면 검사가 멈춘다.
  - YouGov: CC BY-NC 이고 자동 추출을 금지한다 -> 수치를 싣지 않고 policy_links 로 원문만 연결.
    (VoteHub 가 CC BY 로 배포하는 목록에 든 YouGov 지지도는 VoteHub 자료로서 쓴다.)
  - Wave Research(체계적 수집 금지)·Civiqs(약관 접근 차단): 링크만.
실패하면 마지막 정상 자료를 남기고 비정상 종료한다. 값을 추정해 채우지 않는다.
"""
import argparse
import html
import json
import re
import sys
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from time import sleep
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
CONFIG = ROOT / 'config/usa_polls/opinion_2026.json'
OUTPUT = ROOT.parent.parent / 'public/data/usa_opinion_polls_v1.json'
API = 'https://polling.votehub.com/polls'
EMERSON = 'https://emersoncollegepolling.com/category/state-polls/feed/'
EMERSON_DELAY = 10  # robots.txt 의 Crawl-delay
BLOCKED_SOURCES = ('yougov', 'wave research', 'civiqs', 'cbs')
ELECTION_2026 = '2026-11-03'
SECTORS = ('president', 'party', 'next', 'mood')
AVERAGE_DAYS = 21
MIN_POLLSTERS = 3
TREND_POLLSTERS = 5  # 기관이 적으면 추세가 기관 구성 변화를 보여 줄 뿐이다.
POPULATIONS = {'a': '성인', 'rv': '등록유권자', 'lv': '투표 의향층', 'v': '유권자'}
STATES = dict(zip(
    'AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY'.split(),
    'Alabama|Alaska|Arizona|Arkansas|California|Colorado|Connecticut|Delaware|Florida|Georgia|Hawaii|Idaho|Illinois|Indiana|Iowa|Kansas|Kentucky|Louisiana|Maine|Maryland|Massachusetts|Michigan|Minnesota|Mississippi|Missouri|Montana|Nebraska|Nevada|New Hampshire|New Jersey|New Mexico|New York|North Carolina|North Dakota|Ohio|Oklahoma|Oregon|Pennsylvania|Rhode Island|South Carolina|South Dakota|Tennessee|Texas|Utah|Vermont|Virginia|Washington|West Virginia|Wisconsin|Wyoming'.split('|')))
MONTHS = {m: i for i, m in enumerate(
    'January February March April May June July August September October November December'.split(), 1)}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def http_get(url, limit=24 * 1024 * 1024):
    for attempt in range(3):
        try:
            with urlopen(Request(url, headers={'User-Agent': 'OpinionPollPipeline/1.0'}), timeout=45) as response:
                raw = response.read(limit + 1)
                require(len(raw) <= limit, 'oversized response')
                return raw
        except HTTPError as exc:
            if exc.code not in (429, 500, 502, 503, 504) or attempt == 2:
                raise
        except (URLError, TimeoutError, ConnectionError):
            if attempt == 2:
                raise
        sleep((2, 6)[attempt])


def fetch_votehub(poll_type, since, subject=None, get=http_get, page=500, max_pages=12):
    """limit/offset 으로 끝까지 받는다. total 과 개수가 다르면 잘린 자료이므로 버린다."""
    items, total = [], None
    for index in range(max_pages):
        query = {'poll_type': poll_type, 'from_date': since, 'limit': page, 'offset': index * page}
        if subject:
            query['subject'] = subject
        data = json.loads(get(API + '?' + urlencode(query)))
        require(isinstance(data, dict) and isinstance(data.get('items'), list), 'VoteHub schema changed')
        total = data['total']
        items += data['items']
        # from_date 는 걸러 주지 않는다(total 이 전체 건수). 목록은 등록일 역순이라,
        # 등록일이 since 보다 앞선 쪽까지 왔으면 그 뒤에 새 조사는 없다.
        past = bool(data['items']) and max(p['created_at'] for p in data['items']) < since
        if len(items) >= total or past or not data['items']:
            break
    done = len(items) >= total or past
    require(done, f'VoteHub {poll_type} truncated {len(items)}/{total}')
    return [p for p in {p['id']: p for p in items}.values() if p['end_date'] >= since]


def https(url):
    return url if isinstance(url, str) and url.startswith('https://') else None


def normalize(poll, choices, as_of):
    """승인된 응답 항목만 남긴 한 줄. 형태가 다르면 None."""
    values = {}
    for answer in poll.get('answers') or []:
        key = choices.get(answer.get('choice'))
        if key:
            values[key] = answer.get('pct')
    if set(values) != set(choices.values()) or not all(isinstance(v, (int, float)) and 0 <= v <= 100 for v in values.values()):
        return None
    if sum(values.values()) > 101.5 or not poll['start_date'] <= poll['end_date'] <= as_of or not https(poll.get('url')):
        return None
    if poll.get('population') not in POPULATIONS or poll.get('seat_name'):
        return None
    return {'id': poll['id'], 'pollster': poll['pollster'], 'start': poll['start_date'], 'end': poll['end_date'],
            'population': poll['population'], 'n': poll.get('sample_size'), **values,
            'sponsors': poll.get('sponsors') or [], 'partisan': poll.get('partisan') or ('internal' if poll.get('internal') else None),
            'source_url': poll['url']}


def one_per_release(rows):
    """같은 기관·같은 기간에 모집단별로 여러 줄이면 등록유권자 > 투표 의향층 > 성인 하나만."""
    rank = {'rv': 0, 'v': 1, 'lv': 2, 'a': 3}
    best = {}
    for row in rows:
        key = (row['pollster'], row['end'])
        if key not in best or rank[row['population']] < rank[best[key]['population']]:
            best[key] = row
    return sorted(best.values(), key=lambda r: (r['end'], r['pollster']), reverse=True)


def average(rows, as_of, fields, days=AVERAGE_DAYS):
    """기관별 최신 1회의 단순 평균. 정당·후보 의뢰 조사는 뺀다. 기관이 적으면 평균을 내지 않는다."""
    since = (date.fromisoformat(as_of) - timedelta(days=days)).isoformat()
    latest = {}
    for row in rows:
        if since < row['end'] <= as_of and not row['partisan'] and row['pollster'] not in latest:
            latest[row['pollster']] = row
    if len(latest) < MIN_POLLSTERS:
        return None
    return {**{f: round(sum(r[f] for r in latest.values()) / len(latest), 1) for f in fields},
            'pollsters': len(latest), 'window_days': days, 'as_of': as_of,
            'range': {f: [min(r[f] for r in latest.values()), max(r[f] for r in latest.values())] for f in fields}}


def trend(rows, as_of, fields, points=13, step=28):
    end = date.fromisoformat(as_of)
    out = []
    for index in reversed(range(points)):
        value = average(rows, (end - timedelta(days=step * index)).isoformat(), fields)
        if value and value['pollsters'] >= TREND_POLLSTERS:
            out.append({'date': value['as_of'], 'pollsters': value['pollsters'], **{f: value[f] for f in fields}})
    return out


def primaries(polls, as_of, limit=6):
    out = {}
    for subject, party in (('2028 Republican', 'GOP'), ('2028 Democratic', 'DEM')):
        rows = []
        for poll in polls:
            answers = [a for a in poll.get('answers') or [] if isinstance(a.get('pct'), (int, float)) and 0 <= a['pct'] <= 100]
            # 두 명만 놓고 물은 가상 대결은 경선 전체 구도가 아니다.
            if poll['subject'] != subject or len(answers) < 4 or poll['end_date'] > as_of or not https(poll.get('url')) or poll.get('partisan') or poll.get('internal'):
                continue
            top = sorted(answers, key=lambda a: -a['pct'])[:limit]
            rows.append({'id': poll['id'], 'pollster': poll['pollster'], 'start': poll['start_date'], 'end': poll['end_date'],
                         'population': poll.get('population'), 'n': poll.get('sample_size'), 'source_url': poll['url'],
                         'answers': [{'name': a['choice'], 'pct': a['pct']} for a in top]})
        rows.sort(key=lambda r: (r['end'], r['pollster']), reverse=True)
        seen, latest = set(), []
        for row in rows:
            if row['pollster'] not in seen:
                seen.add(row['pollster'])
                latest.append(row)
        out[party] = latest[:6]
    return out


def field_dates(text):
    m = re.search(r'(?:survey|poll)[^.]{0,80}? was conducted (\w+) (\d+)\s*[-–]\s*(?:(\w+) )?(\d+),? (\d{4})', text)
    if not m or m[1] not in MONTHS or (m[3] and m[3] not in MONTHS):
        return None
    start, end = MONTHS[m[1]], MONTHS[m[3] or m[1]]
    year = int(m[5])
    return date(year - (start > end), start, int(m[2])).isoformat(), date(year, end, int(m[4])).isoformat()


APPROVAL = [re.compile(p) for p in (
    r'(?P<a>\d+)% (?:job )?approval(?: rating)?[^.%]{0,60}?(?:and|while|;)[^.%]{0,20}?(?P<d>\d+)% (?:disapprov)',
    r'job approval rating of (?P<a>\d+)%[^.%]{0,60}?and (?P<d>\d+)% disapproval',
    r'(?P<d>\d+)% disapproval rating[^.%]{0,60}while (?P<a>\d+)% approve')]


def emerson_state_approval(feed, as_of):
    """RSS 한 항목 = 한 조사. 주 이름·조사 기간·찬반이 모두 분명할 때만 받는다."""
    rows = []
    for item in ET.fromstring(feed).iter('item'):
        title = item.findtext('title') or ''
        states = [(code, name) for code, name in STATES.items() if re.match(re.escape(name) + r'\b|^\w+ 20\d\d ' + re.escape(name) + r'\b', title)]
        body = item.findtext('{http://purl.org/rss/1.0/modules/content/}encoded') or ''
        text = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', body)))
        text = re.sub(r'\s+([,.])', r'\1', text)
        dates, link = field_dates(text), https(item.findtext('link'))
        if len(states) != 1 or not dates or not link or 'primary voters' in text.lower():
            continue
        published = parsedate_to_datetime(item.findtext('pubDate')).date().isoformat()
        # 원문 오타(연도 등)로 조사 기간이 발표일과 어긋나면 받지 않는다.
        if not dates[0] <= dates[1] <= published <= as_of or date.fromisoformat(published) - date.fromisoformat(dates[1]) > timedelta(days=30):
            continue
        found = set()
        for sentence in re.split(r'(?<=[.”])\s+', text):
            if 'Trump' not in sentence or re.search(r'Independent|Democrat|Republican|Hispanic|women|\bmen\b', sentence):
                continue
            for pattern in APPROVAL:
                m = pattern.search(sentence)
                if m:
                    found.add((int(m['a']), int(m['d'])))
                    break
        if len(found) != 1:
            continue
        (approve, disapprove), = found
        sample = re.search(r'overall sample of [^.]*?n ?= ?([\d,]+)', text)
        rows.append({'state': states[0][0], 'pollster': 'Emerson College', 'start': dates[0], 'end': dates[1],
                     'population': 'lv' if 'likely voters' in text.lower() else 'rv' if 'registered voters' in text.lower() else 'v',
                     'n': int(sample[1].replace(',', '')) if sample and sample[1].strip(',') else None,
                     'approve': approve, 'disapprove': disapprove, 'source_url': link, 'verification': 'auto_feed'})
    return rows


def validate_config(config, as_of):
    require(config.get('schema') == 'usa_opinion_polls_input_v1', 'config schema')

    def common(row, label):
        require(row['start'] <= row['end'] <= as_of, f'{label}: dates')
        require(row['population'] in POPULATIONS, f'{label}: population')
        require(https(row.get('source_url')), f'{label}: source_url')
        require(row.get('pollster') and row.get('checked_on', '') >= row['end'], f'{label}: review')

    terms = config['source_terms']
    for name, term in terms.items():
        require(term['status'] in ('licensed', 'citation') and https(term['url']) and term['condition_ko'], f'terms {name}')
    for row in config['states'] + config['national'] + config['policy']:
        require(row['pollster'] in terms, f"{row['pollster']}: 무료 이용 조건 미확인")
        require(not any(name in (row['pollster'] + ' ' + row['source_url']).lower() for name in BLOCKED_SOURCES),
                f"{row['pollster']}: 이용 조건상 수치를 실을 수 없는 출처")
        # KFF 는 PDF 직접 링크를 금지한다.
        require(row['pollster'] != 'KFF' or not row['source_url'].endswith('.pdf'), 'KFF: PDF link')
    for row in config['policy_links']:
        require('answers' not in row and row['reason_ko'] and https(row['source_url']), f"link {row['id']}")

    for row in config['states']:
        common(row, f"state {row.get('state')}")
        require(row['state'] in STATES, 'state code')
        require(0 < row['approve'] + row['disapprove'] <= 101, f"state {row['state']}: total")
    for row in config['national']:
        common(row, f"national {row.get('topic')}")
        require(row['sector'] in SECTORS and row['answers'], f"national {row.get('label_ko')}: sector")
        require(sum(a['pct'] for a in row['answers']) <= 102, f"national {row['label_ko']}: total")
        require(all(a['side'] in ('for', 'against', 'neutral', 'dem', 'gop') for a in row['answers']), 'national sides')
    ids = set()
    for row in config['policy']:
        label = f"policy {row.get('id')}"
        common(row, label)
        require(row['id'] not in ids, f'{label}: duplicate')
        ids.add(row['id'])
        require(row['question'] and row['question_kind'] in ('verbatim', 'paraphrase'), f'{label}: question')
        require(row['relation'] in ('bill', 'provision', 'issue'), f'{label}: relation')
        # 법안 이름을 직접 물은 문항만 bill. 나머지는 관련 쟁점으로 표시한다.
        require(row['relation'] == 'issue' or row['bills'], f'{label}: bill link')
        for bill in row['bills']:
            require(re.fullmatch(r'\d{3}-(?:hr|s|hjres|sjres)-\d+', bill['bill_id']) and bill['title'], f'{label}: bill id')
            require(https(bill['status_source']), f'{label}: bill source')
        by_party = row.get('answer_basis') == 'by_party'  # 지지층별 찬성률은 서로 더하는 값이 아니다.
        require(2 <= len(row['answers']) <= 6 and (by_party or sum(a['pct'] for a in row['answers']) <= 102), f'{label}: answers')
        require(all(a['side'] in ('for', 'against', 'neutral') for a in row['answers']), f'{label}: sides')


def build_states(config_rows, feed_rows, as_of, max_age=365):
    since = (date.fromisoformat(as_of) - timedelta(days=max_age)).isoformat()
    unique = {}
    for row in feed_rows + config_rows:  # 원문을 대조한 줄이 자동 수집을 덮는다.
        if row['end'] >= since:
            unique[(row['state'], row['pollster'], row['end'])] = row
    out = {}
    for row in sorted(unique.values(), key=lambda r: (r['end'], r['pollster']), reverse=True):
        out.setdefault(row['state'], []).append({k: v for k, v in row.items() if k not in ('state', 'checked_on')})
    return {code: rows[:6] for code, rows in sorted(out.items())}


def build(config, provider, feed_rows, as_of, fetched_at):
    validate_config(config, as_of)
    approval_choices = {'Approve': 'approve', 'Disapprove': 'disapprove'}
    fields = ('approve', 'disapprove')
    metrics = {}
    favorable = {'Favorable': 'approve', 'Unfavorable': 'disapprove'}
    for key, choices in (('president', approval_choices), ('congress', approval_choices), ('vance', favorable)):
        rows = one_per_release([r for r in (normalize(p, choices, as_of) for p in provider[key]) if r])
        metrics[key] = {'average': average(rows, as_of, fields), 'trend': trend(rows, as_of, fields), 'polls': rows[:20]}
    # 중간선거는 끝났다. 선거일 직전 평균을 고정값으로 보여 준다.
    ballot = one_per_release([r for r in (normalize(p, {'Dem': 'dem', 'Rep': 'gop'}, as_of) for p in provider['ballot'] if p['subject'] == '2026') if r])
    generic = average(ballot, ELECTION_2026, ('dem', 'gop'))
    require(len(metrics['president']['polls']) >= 5, 'too few presidential approval polls')
    return {
        'schema': 'usa_opinion_polls_v1', 'as_of': as_of, 'fetched_at': fetched_at,
        'rules_ko': [
            f'평균은 최근 {AVERAGE_DAYS}일 안에 끝난 조사에서 기관별 최신 1회만 골라 단순 평균한 값입니다. 정당·후보 의뢰 조사는 뺍니다.',
            f'기관이 {MIN_POLLSTERS}곳보다 적으면 평균을 내지 않습니다.',
            '주별 수치는 각 기관이 발표한 개별 조사입니다. 조사 시점과 대상이 달라 주끼리 순위를 매기지 않습니다.',
            '찬반 비율은 문항 표현에 따라 크게 달라집니다. 법안 이름을 직접 물은 문항과 관련 쟁점 문항을 나눠 표시합니다.'],
        'sources': [{'name': 'VoteHub', 'url': 'https://votehub.com/polls/', 'license': 'CC BY 4.0', 'license_url': 'https://creativecommons.org/licenses/by/4.0/', 'role_ko': '전국 지지도·2028 경선 조사 목록'},
                    {'name': 'Emerson College Polling', 'url': EMERSON, 'role_ko': '주별 대통령 지지도'}],
        # 약관상 자동 수집하지 않고 링크만 둔다.
        'external_trackers': [{'name': 'Wave Research 주간 추정(50개 주)', 'url': 'https://wavepolling.com/results/'},
                              {'name': 'Civiqs 추적(50개 주)', 'url': 'https://civiqs.com/results/approve_president_trump_2025'}],
        'populations': POPULATIONS, 'metrics': metrics, 'primaries_2028': primaries(provider['primary'], as_of),
        'generic_ballot_2026': generic, 'source_terms': config['source_terms'], 'policy_links': config['policy_links'],
        'national': config['national'], 'states': build_states(config['states'], feed_rows, as_of), 'policy': config['policy']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=OUTPUT)
    parser.add_argument('--config', type=Path, default=CONFIG)
    parser.add_argument('--as-of', default=datetime.now(timezone.utc).date().isoformat())
    parser.add_argument('--check-config', action='store_true', help='입력 파일만 검사하고 끝낸다')
    args = parser.parse_args()
    config = json.loads(args.config.read_text())
    if args.check_config:
        validate_config(config, args.as_of)
        print('config ok')
        return 0
    since = lambda days: (date.fromisoformat(args.as_of) - timedelta(days=days)).isoformat()
    try:
        provider = {'president': fetch_votehub('approval', since(390), 'Donald Trump'),
                    'congress': fetch_votehub('approval', since(390), 'Congress'),
                    'vance': fetch_votehub('favorability', since(390), 'JD Vance'),
                    'ballot': fetch_votehub('generic-ballot', '2026-10-01'),
                    'primary': fetch_votehub('presidential-primary', since(120))}
        previous = json.loads(args.output.read_text()) if args.output.exists() else {}
        kept = [{'state': code, **row} for code, rows in previous.get('states', {}).items() for row in rows
                if row.get('verification') == 'auto_feed']
        feed_status, feed_rows = 'ok', []
        try:
            # 새 조사는 앞쪽에 붙는다. 이미 받은 줄은 이전 파일에서 이어 오므로 두 쪽이면 된다.
            for page in (1, 2):
                if page > 1:
                    sleep(EMERSON_DELAY)
                feed_rows += emerson_state_approval(http_get(EMERSON + (f'?paged={page}' if page > 1 else '')), args.as_of)
        except (OSError, ValueError, ET.ParseError) as exc:
            # 주별 피드가 막혀도 전국 자료는 낸다. 이미 받은 주별 줄은 이전 파일에서 이어 온다.
            feed_status = f'carried_forward:{type(exc).__name__}'
            print('::warning::Emerson state feed unavailable; previous state rows kept')
        feed_rows = kept + feed_rows
        data = build(config, provider, feed_rows, args.as_of, datetime.now(timezone.utc).isoformat(timespec='seconds'))
        data['state_feed_status'] = feed_status
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f'::error::US opinion polls not refreshed ({type(exc).__name__}: {exc}); last good file kept')
        return 1
    temporary = args.output.with_suffix('.tmp')
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=1) + '\n')
    temporary.replace(args.output)
    print({k: (v['average'], len(v['polls'])) for k, v in data['metrics'].items()}, 'states', len(data['states']), 'policy', len(data['policy']))
    return 0


if __name__ == '__main__':
    sys.exit(main())
