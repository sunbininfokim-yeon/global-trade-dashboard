"""Norway wellbore evidence. A plugged exploration well does not condemn its reservoir."""
import csv
import re
from datetime import datetime
from email.utils import parsedate_to_datetime
import xml.etree.ElementTree as ET
from pyproj.transformer import TransformerGroup

BASE = 'https://factpages.sodir.no/public?/Factpages/external/tableview/'
PARAMS = '&rs:Command=Render&rc:Toolbar=false&rc:Parameters=f&IpAddress=not_used&CultureCode=en&rs:Format=CSV&Top100=false'
FILES = {'exploration.csv':'wellbore_exploration_all', 'storage.csv':'wellbore_co2_storage'}
REASONS = {
    '25/9-5 S':'사암의 저류 특성은 양호했지만 저류층에 물이 차 있었다. 해양청은 건공으로 분류하고 영구 봉쇄를 발표했다.',
    '35/6-7 S':'사암의 저류 특성은 보통 이상이었지만 탄화수소를 확인하지 못했다.',
}
STORAGE = {
    '9/6-1':('96-1/', 'Havstjerne · 저장층의 주입·저장 적합성을 확인했다.'),
    '32/7-1':('327-1-and-324-4-', '평가정 두 곳의 조사에서 주입·저장에 적합한 특성을 확인했다.'),
    '32/4-4':('327-1-and-324-4-', '평가정 두 곳의 조사에서 주입·저장에 적합한 특성을 확인했다.'),
    '31/5-7':('315-7/', 'Cook·Johansen 지층의 저장 후보 평가 결과다. 같은 좌표에 후속 주입정이 있다.'),
}
SOURCE = 'https://www.sodir.no/en/whats-new/news/rss/exploration-drilling-results/'
NL_REPORT = 'https://norlights.com/wp-content/uploads/2024/04/Northern-Lights-4061-SF8-Arsrapport-2023.pdf#page=44'


def iso(s):
    return datetime.strptime(s, '%d.%m.%Y').date().isoformat() if s else None


def classify(row, storage, result, permit):
    well, status, content = (row[k] for k in ('wlbWellboreName','wlbStatus','wlbContent'))
    if storage:
        if status == 'INJECTING':
            return 'inject', '등록부에 주입 중으로 표시된 주입정이다. 개별 주입량은 미확인이다.'
        if status == 'CLOSED':
            return 'closed', '해당 주입정의 폐쇄 사유는 원자료에 없다. 사업 전체의 중단 여부는 별도 확인이 필요하다.'
        if well in STORAGE and result:
            return 'suitable', STORAGE[well][1]+' 상업 가동과는 별도다.'
        return 'review', '평가 결과 확인 필요'
    dry = (result and len(result['wells']) == 1 and result['title'].lower().startswith('dry ')
           and (not row['wlbEntryDate'] or result['date'] >= iso(row['wlbEntryDate'])))
    if dry or content == 'DRY':
        return 'dry', REASONS.get(well,'해양청이 건공으로 분류했다. 구체적인 지질 원인은 추가 확인이 필요하다.')
    if status == 'DRILLING':
        return 'drilling', '등록부 기준 시추 중이다. 최종 결과는 미확인이다.'
    if not row['wlbEntryDate'] and permit:
        return 'permit', '시추 허가는 발표됐다. 착수일은 등록부에 없다.'
    if content in ('OIL','GAS','OIL/GAS','GAS/CONDENSATE','OIL/GAS/CONDENSATE'):
        if row['wlbDiscoveryWellbore']=='YES':
            return 'discovery', '발견정으로 등록됐다. 개발 승인이나 상업 생산을 뜻하지 않는다.'
        return 'appraised', '평가정의 탄화수소 확인 기록이다. 신규 발견으로 중복 집계하지 않는다.'
    return 'review', '시추공 기록만으로 상업성이나 실패 사유를 확정할 수 없다.'


def build(get, doc, points):
    # PROJ words the description differently by version, so only the operation's name is read.
    ops = {}
    for t in TransformerGroup(4230,4326,always_xy=True).transformers:
        if m := re.search(r'ED50 to WGS 84 \((?:23|24)\)', t.description):
            ops[m[0]] = t
    evidence = {}
    for r in doc['sources']:
        for name in r.get('wells',[]):
            evidence.setdefault((name,r['feed']),[]).append(r)
    def only(name, feed):
        rr = evidence.get((name,feed),[])
        if len(rr) == 1:
            return {k:rr[0][k] for k in ['url','date','title','wells']}
    # Reuse the exact feed collected for this build, including historical storage trials.
    rss = ET.parse(get(SOURCE,'explore.xml')).findall('./channel/item')
    out = []
    for file, name in FILES.items():
        storage = file == 'storage.csv'
        with get(BASE + name + PARAMS, file).open(encoding='utf-8-sig',newline='') as f:
            for row in csv.DictReader(f):
                well = row['wlbWellboreName']
                result, permit = only(well,'explore.xml'), only(well,'permits.xml')
                if not storage and (row['wlbPurpose'].endswith('CCS') or
                    not (row['wlbEntryYear'] >= '2026' or (permit and not row['wlbEntryDate'] and not row['wlbStatus']))):
                    continue
                if storage and well in STORAGE:
                    hits = [i for i in rss if STORAGE[well][0] in i.findtext('link')
                            and well in i.findtext('title') and i.findtext('link').startswith('https://www.sodir.no/')]
                    if len(hits)==1:
                        result = dict(url=hits[0].findtext('link'),title=hits[0].findtext('title'),
                                      date=parsedate_to_datetime(hits[0].findtext('pubDate')).date().isoformat())
                code, reason = classify(row,storage,result,permit)
                lon,lat = float(row['wlbEwDecDeg']),float(row['wlbNsDecDeg'])
                if row['wlbGeodeticDatum'] != 'ED50' or not (-6<lon<40 and 55<lat<78):
                    raise ValueError(('unverified coordinates',well))
                op = 'ED50 to WGS 84 (23)' if lat>=62 else 'ED50 to WGS 84 (24)'
                x,y = ops[op].transform(lon,lat,errcheck=True)
                uid = row['wlbNpdidWellbore']
                if not uid.isdigit():
                    raise ValueError(well)
                link = 'https://factpages.sodir.no/en/storage/PageView/Wellbores/All/'+uid if storage else row['wlbFactPageUrl']
                if not link.startswith('https://factpages.sodir.no/'):
                    raise ValueError(link)
                out.append(dict(id=uid, name=well, pos=[round(x,6),round(y,6)], basis=op,
                    area=row['wlbMainArea'], theme='ccus' if storage else 'ep', status=code,
                    raw=row['wlbStatus'], content=row['wlbContent'], purpose=row['wlbPurpose'],
                    licence=row.get('wlbProductionLicence') or row['wlbLicenceTargetName'],
                    operator=row['wlbDrillingOperator'], discovery=row['wlbDiscovery'],
                    start=iso(row['wlbEntryDate']), end=iso(row['wlbCompletionDate']),
                    updated=iso(row['wlbDateUpdated']), sync=iso(row['datesyncNPD']),
                    reason=reason, permit=permit, result=result, url=link))
    if len({r['id'] for r in out})!=len(out) or not all(any(r['theme']==t for r in out) for t in ['ep','ccus']):
        raise ValueError('incomplete or duplicate wells')
    # Project-level evidence. No injection well or geologic outcome at this facility.
    ref = points['ct:3144042']
    if 'Mongstad' not in ref[1] or ref[2]!='NOR':
        raise ValueError('Mongstad reference')
    out.append(dict(id=ref[0],name='Mongstad · 대규모 포집 계획',theme='ccus',status='stopped',
        pos=ref[3:5],area='Mongstad',raw='2013',operator='Gassnova · 사업 자료',
        reason='열병합발전소가 계획 대비 절반 수준으로 운전해 톤당 포집비가 높아졌다. 정부는 기존 정유시설과의 통합 위험과 사용기간 불확실성도 지적했다. 정유소 대표점이며 실증센터 폐쇄나 저장층 부적합을 뜻하지 않는다.',
        url='https://www.regjeringen.no/no/dokumenter/prop-1-s-20132014/id741408/?ch=2'))
    doc['areas'] = out
    doc['abatement'] = dict(project='Northern Lights',scope='운송·저장 1·2단계 전 생애 · 2023년 사업자 전망',
                            stored_mt=127.8,emitted_mt=3.32,net_mt=124.5,ratio_pct=97.4,url=NL_REPORT)
