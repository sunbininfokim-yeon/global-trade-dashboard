"""Regulator records and reviewed links to existing assets. Never infer a link by distance."""
import csv
import io
import json
from datetime import datetime, date
from pathlib import Path
from zipfile import ZipFile

import openpyxl
from pyproj import Transformer

HERE = Path(__file__).resolve().parent
BSEE = 'https://www.data.bsee.gov/Well/Files/BoreholeRawData.zip'
EPA = 'https://www.epa.gov/system/files/other-files/2024-10/2023_data_summary_spreadsheets.zip'
CODES = {
    'DRL': ('drilling', '시추 중으로 등록됐다.'),
    'COM': ('completed', '완결된 시추공이다. 생산 개시나 상업성은 별도 확인이 필요하다.'),
    'ST': ('sidetrack', '우회 시추 기록이다. 같은 원공에서 갈라진 시추공을 신규 발견으로 세지 않는다.'),
    'TA': ('suspended', '시추공을 임시 폐공했다.'),
    'DSI': ('suspended', '시추를 중단했다.'),
    'PA': ('closed', '시추공을 영구 폐공했다.'),
}


def gulf(path):
    transform = Transformer.from_pipeline('urn:ogc:def:coordinateOperation:EPSG::15856')
    def day(v):
        return datetime.strptime(v, '%m/%d/%Y').date().isoformat() if v else None
    with ZipFile(path) as z, z.open('BoreholeRawData/mv_boreholes_all.txt') as file:
        for r in csv.DictReader(io.TextIOWrapper(file, encoding='latin1')):
            if r['WELL_TYPE_CODE'] != 'E' or r['REGION_CODE'] != 'G' or not r['WELL_SPUD_DATE']:
                continue
            start = day(r['WELL_SPUD_DATE'])
            if start < '2026-01-01':
                continue
            lat, lon = float(r['SURF_LATITUDE']), float(r['SURF_LONGITUDE'])
            if not (23.82 <= lat <= 30.25 and -97.22 <= lon <= -81.17):
                raise ValueError('Outside Gulf datum conversion area')
            lat, lon = transform.transform(lat, lon, errcheck=True)
            raw = r['BOREHOLE_STAT_CD'].strip()
            status, reason = CODES.get(raw, ('review', '상태 코드 추가 확인이 필요하다.'))
            if status in ('suspended','closed'):
                reason += ' 사유는 미기재로 건공 여부를 확정할 수 없다.'
            block = r['BOTM_AREA_CODE'].strip()+' '+r['BOTM_BLOCK_NUMBER'].strip()
            api = r['API_WELL_NUMBER'].strip()
            yield dict(id='bsee-'+api, iso='USA', name=block+' · '+r['WELL_NAME'].strip()+' '+r['WELL_NAME_SUFFIX'].strip(),
                       pos=[round(lon,6),round(lat,6)], basis='NAD27 → WGS84 · EPSG:15856',
                       theme='ep', area='멕시코만', raw=raw, status=status, operator=r['COMPANY_NAME'].strip(),
                       licence='API '+api, start=start, updated=day(r['BOREHOLE_STAT_DT']), reason=reason,
                       agency='BSEE', url='https://www.data.bsee.gov/Well/Borehole/Default.aspx')


def sequestration(path):
    with ZipFile(path) as z:
        book = openpyxl.load_workbook(io.BytesIO(z.read('ghgp_data_by_year_2023.xlsx')), read_only=True, data_only=True)
    try:
        records = iter(book['Geologic Sequestration of CO2'].iter_rows(min_row=4,values_only=True))
        header = next(records)
        years = list(range(2023,2015,-1))
        if header[8:10] != ('Latitude','Longitude') or list(header[12:20]) != [
                f'{year} Total Reported Mass of CO2 Sequestered' for year in years]:
            raise ValueError('EPA storage workbook layout')
        for r in records:
            if r[12] is None:
                continue
            series = [[y,v] for y,v in zip(years,r[12:20]) if v is not None]
            yield dict(id='epa-'+str(r[0]), iso='USA', name=r[2], pos=[r[9],r[8]], area=f'{r[3]}, {r[4]}',
                       theme='ccus', status='stored', basis='EPA GHGRP', licence='EPA '+str(r[0]),
                       metric=dict(kind='stored', value=r[12], period='2023년'), annual=series,
                       reason='미국 EPA에 보고한 지중 저장량이다. 시설 좌표이며 개별 주입정의 위치와 다를 수 있다.',
                       agency='EPA GHGRP · Subpart RR', url='https://www.epa.gov/ghgreporting/ghg-reporting-program-data-sets')
    finally:
        book.close()


def reviewed(doc, points):
    sources = {s['url']:s for s in doc['sources']}
    for filename in ('pacific.json','atlantic.json','asia.json'):
        for a in json.loads((HERE/filename).read_text(encoding='utf8')):
            date.fromisoformat(a['date'])
            if not a['url'].startswith('https://'):
                raise ValueError(a['id'])
            fid = a['facility']
            src = sources.get(a['url'])
            if src is None:
                src = dict(id='project-'+a['id'], region=a['iso'], kind='사업 자료', date=a['date'],
                           agency=a['agency'], title=a['name'], summary=a['reason'], url=a['url'],
                           facilities=[], topic=a['theme'])
                sources[a['url']] = src
                doc['sources'].append(src)
            else:
                if (src['region'],src['date'],src['topic']) != (a['iso'],a['date'],a['theme']):
                    raise ValueError('conflicting sources '+a['id'])
                src['title'] += ' · '+a['name']
                src['summary'] += ' '+a['reason']
            if a['status'] == 'discovery':
                a['result'] = dict(date=a['date'], url=a['url'], title=a['name'])
            if fid:
                ref = points[fid]
                if ref[2] != a['iso']:
                    raise ValueError(fid)
                a.update(pos=ref[3:5],basis='기존 시설 대표점')
                src['facilities'].append(fid)
                site = doc['sites'].setdefault(fid, dict(name=a['name'], iso=a['iso'], refs=[],
                    theme='CCUS' if a['theme']=='ccus' else 'E&P', view='power' if fid.startswith('gcpt:') else 'oil_gas'))
                site['refs'].append(src['id'])
            elif a.get('pos') and not a['coord_url'].startswith('https://'):
                raise ValueError(a['id'])
            yield a


def build(get, doc, points):
    rows = doc['areas']
    for a in rows:
        a['iso'] = 'NOR'
    rows.extend(gulf(get(BSEE,'bsee.zip')))
    rows.extend(sequestration(get(EPA,'usghg.zip')))
    rows.extend(reviewed(doc,points))
    for sid, region in [('parish','텍사스'),('bd3-2026Q3','서스캐처원')]:
        src = next(r for r in doc['sources'] if r['id']==sid)
        fid, = src['facilities']
        a = dict(id='power-'+sid, theme='ccus', iso=src['region'], area=region, status='captured',
                 name=src['title'], date=src['date'], agency=src['agency'], reason=src['summary'], url=src['url'],
                 facility=fid, pos=points[fid][3:5], basis='기존 시설 대표점')
        if 'value' in src:
            a['metric'] = dict(kind='captured',value=src['value'],period=src['period'])
        rows.append(a)
    src = next(r for r in doc['sources'] if r['id']=='posco')
    fid, = src['facilities']
    rows.append(dict(id='steel-posco', theme='ccus', iso='KOR', area='포항', status='pilot', name='포항제철소 CO₂ 재투입 실증',
                     date=src['date'], agency=src['agency'], reason=src['summary'], url=src['url'],
                     facility=fid, pos=points[fid][3:5], basis='기존 시설 대표점'))
    by_id = {a['id']:a for a in rows}
    # DOE documents this pair. The report does not allocate annual mass to a particular generator.
    plant, field = by_id['power-parish'], by_id['epa-1013810']
    if field['name'] != 'Petra Nova West Ranch' or plant['facility'] != 'gcpt:L100000104208':
        raise ValueError('check Petra Nova endpoints')
    plant.update(related=field['id'], relation_source='west-ranch')
    field.update(related=plant['id'], relation_source='west-ranch')
    if len(set(a['id'] for a in rows)) != len(rows) or not all(any(a['id'].startswith(key) for a in rows)
                                                              for key in ('epa-','bsee-')):
        raise ValueError('duplicate or missing area evidence')
    doc['sources'].sort(key=lambda r:(r['date'] or '',r['id']),reverse=True)
