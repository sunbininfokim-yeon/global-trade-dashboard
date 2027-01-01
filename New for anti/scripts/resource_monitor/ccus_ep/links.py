"""Join capture sites, transport and oil and gas fields into projects: links.json -> public/data/co2_links.json.

    python3 -B scripts/resource_monitor/ccus_ep/links.py

A link is written only where a named source says the CO2 goes there; distance never makes one. Positions come from
facilities and records already on the map. A share of plan is worked out only when both figures measure the same thing.
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[2] / 'public/data'
OUT = DATA / 'co2_links.json'
ROLES = {'source', 'transport', 'field', 'storage'}
KINDS = {'boost', 'depleted', 'gasfield'}
STAGES = {'running', 'building', 'stopped'}
YEARLY = {'capture', 'stored', 'injected'}


def read(path):
    return json.loads(path.read_text(encoding='utf8'))


def build():
    points = {r[0]: r for kind in ('power', 'oil_gas', 'steel') for r in read(DATA / f'resource_monitor/points/{kind}.json')}
    areas = {str(a['id']): a for a in read(DATA / 'ccus_ep.json')['areas']}
    out = []
    for link in read(HERE / 'links.json'):
        where = link['id']
        if link['kind'] not in KINDS or link['stage'] not in STAGES:
            raise ValueError((where, 'kind or stage'))
        for figure in [link['plan'], link['actual'], *link['more']]:
            if figure and (not figure['url'].startswith('https://') or figure['checked'] not in ('source', 'search')):
                raise ValueError((where, 'figure', figure['text']))
        if link['stage'] == 'running' and not link['actual']:
            raise ValueError((where, 'running without a reported figure'))
        for node in link['nodes']:
            if node['role'] not in ROLES:
                raise ValueError((where, node['role']))
            if 'facility' in node:
                p = points[node['facility']]
                if p[2] != link['iso']:
                    raise ValueError((where, 'country', p))
                node['pos'] = p[3:5]
            elif 'area' in node and areas[node['area']].get('pos'):
                node['pos'] = areas[node['area']]['pos']
        plan, actual = link['plan'], link['actual']
        if actual and plan['measure'] == actual['measure'] and plan['measure'] in YEARLY:
            link['share_pct'] = round(actual['t'] / plan['t'] * 100)
        out.append(link)
    linked = {n['area'] for l in out for n in l['nodes'] if 'area' in n}
    alone = [k for k, a in areas.items() if (a.get('co2') or {}).get('use') == 'eor' and k.startswith('epa-') and k not in linked]
    return dict(version=1, links=out, unlinked_eor=sorted(alone))


if __name__ == '__main__':
    doc = build()
    OUT.write_text(json.dumps(doc, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf8')
    print(len(doc['links']), 'projects,', len(doc['unlinked_eor']), 'EOR fields without a known CO2 source')
