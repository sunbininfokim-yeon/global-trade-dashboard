"""Where the CO2 goes. Every CCUS record must say so, "unknown" included."""
import json
from pathlib import Path

CCU = Path(__file__).with_name('ccu.json')
FILE = Path(__file__).with_name('co2_use.json')
USES = {'product', 'direct', 'process', 'eor', 'egr', 'storage', 'unknown'}


def projects(doc):
    """Plants that turn CO2 into a product or supply it directly. City points only; no plant coordinates were found."""
    for a in json.loads(CCU.read_text(encoding='utf8')):
        if a['output']['kind'] not in ('설비 용량', '실적', '사업자가 밝힌 연간 공급 규모') or bool(a.get('pos')) != bool(a.get('approx')):
            raise ValueError(('CCU project', a['id']))
        doc['areas'].append(a)
        doc['sources'].append(dict(id='project-'+a['id'], region=a['iso'], kind='CO₂ 활용 사업', date=a['date'], agency=a['agency'],
                                   title=a['name'], summary=a['co2']['note']+' '+a['reason'], url=a['url'], facilities=[], topic='ccus'))
    doc['sources'].sort(key=lambda r: (r['date'] or '', r['id']), reverse=True)


def apply(areas):
    known = json.loads(FILE.read_text(encoding='utf8'))
    used = set()
    for a in areas:
        if a['theme'] != 'ccus':
            continue
        if 'co2' in a:
            if a['co2']['use'] not in USES:
                raise ValueError(('unknown CO2 use', a['id']))
            continue
        # The Boundary Dam record carries its quarter in the id.
        key = next((k for k in known if k == str(a['id']) or (k.endswith('-') and str(a['id']).startswith(k))), None)
        if key is None:
            raise ValueError(('CO2 use not reviewed', a['id']))
        if known[key]['use'] not in USES:
            raise ValueError(('unknown CO2 use', a['id']))
        used.add(key)
        a['co2'] = known[key]
    if set(known) - used:
        raise ValueError(('CO2 use without a record', sorted(set(known) - used)))
