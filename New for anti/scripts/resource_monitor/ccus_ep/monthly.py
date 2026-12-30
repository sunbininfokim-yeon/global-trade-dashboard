"""Review packet by source month. No publishing or scheduling."""
import argparse
import json
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from urllib.parse import quote

APP = Path(__file__).resolve().parents[3]
TOPICS = {'ccus':'CCUS', 'ep':'탐사·생산', 'policy':'정책·규제', 'outlook':'에너지 전망'}


def packet(data, month):
    date.fromisoformat(month+'-01')
    rows = [r for r in data['sources'] if (r['date'] or '')[:7]==month]
    changes = []
    for log in data['changes']:
        observed = datetime.fromisoformat(log['detected_at']).astimezone(ZoneInfo('Asia/Seoul'))
        if observed.strftime('%Y-%m') == month:
            changes.extend(dict(day=observed.date().isoformat(), **x) for x in log['modified'])
    candidates = [a for a in data.get('areas',[]) if a['status'] in ('discovery','suitable')
                  and (a.get('result') or {}).get('date','')[:7] == month]
    gulf = sorted((a for a in data.get('areas',[]) if a['id'].startswith('bsee-') and a['start'][:7]==month),
                  key=lambda a:(a['start'],a['id']))
    markets = {k:[r for r in market['rows'] if r['date'][:7]==month]
               for k,market in data.get('markets',{}).items()}
    return dict(month=month, records=rows, revisions=changes, candidates=candidates, gulf=gulf, markets=markets, production=[
        dict(facility=fid, field=s['name'], oil_million_Sm3=oil, gas_billion_Sm3=gas)
        for fid,s in data['sites'].items() for period,oil,gas in s.get('monthly',[]) if period==month])


def md(item, title=None):
    label = (title or item.get('title_ko') or item['title']).replace('[','(').replace(']',')').replace('<','&lt;').replace('>','&gt;')
    return '['+label+']('+quote(item['url'],safe=':/%?&=#+-._')+')'


def render(data, packet):
    month, records = packet['month'], packet['records']
    items = {s['id']:s for s in data['sources']}
    latest = max((x[0] for s in data['sites'].values() for x in s.get('monthly',[])),default='미확인')
    lines = [f'# {month}　CCUS · 석유가스 탐사생산', '',
             f"월간 검토 자료　|　기준 월 자료 {len(records)}건 · 수정 감지 {len(packet['revisions'])}건", '',
             '기관의 발표·행사·법령 채택 등 자료 기준일로 분류했다. 피드의 수록 기간은 기관마다 다르며 원문 전체를 포괄하지 않는다.', '']
    for topic, label in TOPICS.items():
        group = [r for r in records if r['topic']==topic]
        if not group:
            continue
        lines.extend([f'## {label} · {len(group)}건',''])
        for r in group:
            lines.extend([f"**{r['date']}　{r['agency']} · {r['kind']}**", '', md(r), ''])
            if r.get('period'):
                lines.extend(['실적 기간　'+r['period'],''])
            if r['summary']:
                lines.extend([r['summary'],''])
            if 'availability_pct' in r:
                lines.extend([f"포집 설비 가용률 {r['availability_pct']}%",''])
            if 'emissions_tCO2_GWh' in r:
                lines.extend([f"발전량당 배출량 {r['emissions_tCO2_GWh']:,} tCO₂/GWh",''])
            if r.get('operating_note'):
                lines.extend([r['operating_note'],''])
            for key in r.get('permits',[]):
                permit = items[key]
                lines.extend([md(permit,permit['date']+' 시추 허가 · '+', '.join(permit['wells'])),''])
    if packet['candidates']:
        lines.extend(['## 해당 월에 결과가 발표된 후보지',''])
        for a in packet['candidates']:
            lines.extend([md(a['result'],a['name']+' · '+(a.get('discovery') or a.get('licence') or a['area'])),a['reason'],''])
    if packet['gulf']:
        lines.extend([f"## 미국 멕시코만 탐사공 착수 기록 · {len(packet['gulf'])}건",'',
                      'BSEE에 등록된 착수일 기준이다. 우회 시추도 개별 기록이므로 발견 또는 사업 건수와 구분한다. 상태는 수집본 기준이다.',''])
        for a in packet['gulf']:
            lines.extend([md(a, a['start']+' · '+a['name']+' · '+a['licence']),
                          f"{a['operator']} · {a['raw']} ({a['updated'] or '상태일 미기재'}) · {a['reason']}",''])
    lines.extend(['## 배출권 시장',''])
    for k, series in packet['markets'].items():
        label = 'EUA 경매 낙찰가' if k=='eua' else 'KAU26 종가'
        source = data['markets'][k]
        if not series:
            lines.append(f"- {label} · 수록된 해당 월 자료 없음")
            continue
        last = series[-1]
        lines.append(f"- {md(source,label)} · {len(series)}건 중 마지막 관측 {last['date']} · {last['price']:,} {source['currency']}/tCO₂")
    lines.extend(['','## 노르웨이 유·가스전별 생산 실적',''])
    if not packet['production']:
        lines.extend([f'해당 월 자료가 수록되지 않았다. 수록된 최근 실적은 {latest} 기준이다. 국가 합계는 개별 유전에 배분하지 않는다.',''])
    else:
        lines.extend(['|필드|원유 (백만 Sm³)|가스 (십억 Sm³)|','|---|---:|---:|'])
        def value(x):
            return '미보고' if x is None else f'{x:.5f}'
        for x in packet['production']:
            lines.append(f"|{x['field']}|{value(x['oil_million_Sm3'])}|{value(x['gas_billion_Sm3'])}|")
        lines.extend(['',md(items['sodir']),''])
    if packet['revisions']:
        lines.extend(['## 이번 달에 확인한 수정 사항','', '수집본 간 변경을 한국시간 기준으로 표시한다. 기관의 정정 공지일과 다를 수 있다.',''])
        for diff in packet['revisions']:
            r = items.get(diff['key'].split('/')[-1])
            if r:
                a,b = diff['before'],diff['after']
                change = ' · '.join(f"{field} {a[field]} → {b[field]}" for field in a if a[field]!=b[field])
                change = change.replace('date ', '기준일 ')
                lines.append(f"- {diff['day']}　{md(r)} · {change}")
            else:
                lines.append(f"- {diff['day']}　{diff['key']} · {diff['before']} → {diff['after']}")
    return '\n'.join(lines)+'\n'


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('month')
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    doc = json.loads((APP/'public/data/resource_monitor/ccus_ep.json').read_text())
    part = packet(doc, args.month)
    args.destination.mkdir(exist_ok=True,parents=True)
    path = args.destination / ('ccus-ep-'+args.month)
    path.with_suffix('.md').write_text(render(doc,part),encoding='utf8')
    path.with_suffix('.json').write_text(json.dumps(part,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
