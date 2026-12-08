"""Build the calculator data contract from pinned industry research commits."""
import argparse
import json
from pathlib import Path
import re
import subprocess

BANDS = [[1,5],[6,10],[11,20],[21,40],[41,60],[61,120],[121,180]]
CODE = re.compile(r'^\d{6}$')
REFERENCE = {'industry_value_chain', 'historical_partnership', 'historical_contract'}
CATEGORY = {
    'equity_control': ('ownership','지분 관계'), 'equity_and_platform': ('ownership','지분·서비스'),
    'indirect_equity': ('ownership','지분 관계'), 'ownership_and_reported_distribution': ('other','지분·유통'),
    'service_integration': ('other','서비스 연동'), 'joint_development': ('other','공동개발'),
    'license_and_royalty': ('other','기술이전·수익 배분'),
    'license_and_joint_development': ('other','공동개발·기술이전'),
    'project_owner_to_participant': ('other','프로젝트 참여'),
    'subsidiary_distribution': ('other','유통권 계약'),
    'supplier_to_distributor': ('other','공급·유통'), 'distribution_channel': ('other','해외 유통'),
}
DISPLAY_GROUPS = ['legacy','nuclear','materials','robot','kosdaq','network','beauty']


def read_git(repo, ref, path):
    data = subprocess.check_output(['git','-C',str(repo),'show',ref+':'+path], stderr=subprocess.PIPE)
    return json.loads(data)


def node_record(key, data):
    name = data.get('name_ko') or data.get('label_ko') or data.get('name') or key
    market = data.get('market')
    if market not in ('KOSPI','KOSDAQ'):
        market = 'KRX' if CODE.fullmatch(key) else None
    if CODE.fullmatch(key) and name == key:
        return None
    return {'name':name,'code':key if CODE.fullmatch(key) else None,'market':market}


def observed(card):
    rows = {}
    for lo, hi in BANDS:
        key = f'{lo}-{hi}'
        raw = card.get('price_history',{}).get(key,{}).get('periods',{}).get('last_1y')
        if raw is not None:
            rows[key] = {
                'n': raw['n'], 'up': round(raw['up'], 4), 'down': round(raw['down'], 4),
                'r': round(raw['partial_r'], 4),
                **{name: [sample['n'], round(sample['up'], 4), round(sample['down'], 4)]
                   for name in ('on_weak_source', 'on_strong_source')
                   if (sample := raw.get(name)) and sample['n']},
            }
    return rows


def qualification(audit):
    if not audit:
        return None
    status = audit.get('research_disposition',audit.get('status'))
    order = audit.get('selected_lag')
    if not order:
        return {'state':'no_eligible_window','selected':None}
    result = next((r['later'] for r in audit['details'] if r['lag']==order),None)
    # Earlier positive labels do not include the later cross-route confirmation checks.
    state = 'watch' if status in ('monitor_only','positive_in_held_out_period','confirmation_candidate') else 'history_only'
    return {'state':state,'selected':order,'n':result['n'] if result else None,
            'independent':(audit.get('selected_lag_overlap') or {}).get('max_disjoint_outcome_windows')}


def edge(a,b,category,label,note,url):
    if not url or not url.startswith('https://'):
        return None
    return {'from':a,'to':b,'category':category,'label':label,'note':note,'source':url}


def explicit_routes(document, mapped):
    selected = {}
    for row in document.get('paths',[]):
        steps = []
        for s in row['steps']:
            label = s['kind_ko']
            category = ('ownership' if label in ('지분','상장 모회사') else
                        'other' if label in ('해외 유통','서비스 이용','업계 자료 유통') else 'supply')
            steps.append(edge(mapped(s['from']),mapped(s['to']),category,label,s['summary_ko'],s['source_url']))
        if all(steps):
            selected[row['id']] = steps
    return selected


def tags_for_row(row, catalogue):
    tags = []
    if row.get('program_label_ko'):
        tags.append(row['program_label_ko'])
    if use := catalogue.get('uses', {}).get(row.get('use_id')):
        tags.append(use)
    ids = row.get('segment_ids') or [row.get('segment_id')]
    for key in ids:
        entry = catalogue.get('segments', {}).get(key)
        if isinstance(entry, str):
            tags.append(entry)
        elif isinstance(entry, dict):
            if domain := catalogue.get('domains', {}).get(entry.get('domain_id')):
                tags.append(domain)
            if label := entry.get('label_ko'):
                tags.append(label)
    return list(dict.fromkeys(tags))


def paths_from_cards(group, catalogue, display, validation, nodes, themes, account):
    portfolio = []
    joinable = []
    skipped = 0

    def map_id(code):
        return code if CODE.fullmatch(code) else group + ':' + code

    companies = dict(catalogue.get('companies',{}))
    for k, record in {**catalogue.get('unlisted',{}),**catalogue.get('external_entities',{}),
                      **display.get('nodes',{})}.items():
        if k not in companies:
            companies[k] = {'name_ko':record} if isinstance(record,str) else record
    for key,row in companies.items():
        k=map_id(key)
        node = node_record(key,row)
        if node and (k not in nodes or (nodes[k]['market'] == 'KRX' and node['market'] != 'KRX')):
            nodes[k]=node
    audit_by_id = {r['id']:r for r in validation.get('records',[])}
    display_paths = explicit_routes(display, map_id)
    themes.update({k:v for k,v in catalogue['themes'].items() if not (group=='kosdaq' and k=='k_beauty')})
    cards = [*catalogue['cards'],*(c for c in catalogue.get('price_comparisons',[]) if c['id'] in display_paths)]
    for row in cards:
        theme = row['theme_id']
        if group=='kosdaq' and theme=='k_beauty':
            continue
        key = row['id']
        tags = tags_for_row(row, catalogue)
        relation = row['business_relation']
        relation_type = relation['type']
        dest = row['candidate_code']
        audit = audit_by_id.get(key)
        measure = {'driver':row.get('measured_driver_ko', ''),'target':dest,
                   'target_name':row['candidate_name_ko'],'observations':observed(row),
                   'validation':qualification(audit),'as_of':catalogue.get('as_of')}
        nodes.setdefault(dest,{'name':row['candidate_name_ko'],'code':dest,'market':'KRX'})
        for idx,a in enumerate(row['anchor_codes']):
            if a not in nodes and len(row['anchor_codes']) == 1:
                nodes[a] = {'name':account.get(a,row['measured_driver_ko']), 'code':a,'market':'KRX'}
            if a not in nodes and a in account:
                nodes[a] = {'name':account[a],'code':a,'market':'KRX'}
            if a not in nodes:
                skipped += 1
                continue
            primary, label = CATEGORY.get(relation_type,('supply','공급·협력'))
            via = row.get('via_entity_id') or row.get('actual_buyer_id') or row.get('actual_customer_id')
            if relation_type in REFERENCE:
                primary, label = 'reference', '업종 참고' if relation_type=='industry_value_chain' else '과거 협력'
            steps = display_paths.get(key)
            if not steps:
                from_id = row.get('actual_buyer_id') or row.get('actual_customer_id')
                to_id = row.get('actual_supplier_id')
                if relation_type == 'supplier_to_distributor':
                    from_id, to_id = to_id, from_id
                if not from_id and via and via != a:
                    from_id = via
                url = relation.get('evidence_url')
                intermediates = []
                if from_id and from_id != a and map_id(from_id) in nodes:
                    x=map_id(from_id)
                    intermediates.append(x)
                actual_from = intermediates[-1] if intermediates else a
                actual_to = map_id(to_id) if to_id and to_id!=dest and map_id(to_id) in nodes else dest
                steps = []
                if actual_from!=a:
                    steps.append(edge(a,actual_from,'ownership','계열사 경유','공시상 거래 주체와 상장 주가 입력을 연결합니다.',url))
                steps.append(edge(actual_from,actual_to,primary,label,relation['label_ko'],url))
                if actual_to!=dest:
                    steps.append(edge(actual_to,dest,'ownership','상장 주가 연결','공시상 거래 주체의 상장 관계입니다.',url))
            if not all(steps):
                skipped +=1
                continue
            if any(x['from'] not in nodes or x['to'] not in nodes for x in steps):
                skipped +=1
                continue
            path = {'id':group+':'+key+(':'+str(idx) if len(row['anchor_codes'])>1 else ''),
                    'theme':theme,'category':primary,'nodes':[steps[0]['from'],*(s['to'] for s in steps)],
                    'steps':steps,'measures':[measure], 'tags': tags}
            if len(set(path['nodes']))!=len(path['nodes']):
                continue
            portfolio.append(path)
            program=row.get('program_id')
            if (primary!='reference' and program and row.get('source_tier') is not None
                    and row.get('candidate_tier') == row['source_tier']+1):
                joinable.append(((theme,program,row['source_tier'],a),path))
    # Disclosed ownership and private-brand links can be displayed without price observations.
    if len(catalogue['themes']) == 1:
        theme = next(iter(catalogue['themes']))
        ownership_types = {
            'subsidiary': '자회사', 'major_shareholder': '주요 주주',
            'consolidated_subsidiary': '연결 종속회사',
        }
        for row in catalogue.get('ownership_links', []):
            owner = row.get('owner_id') or row['owner_code']
            company = row.get('company_id') or row.get('company_code') or row['entity_id']
            a, b = map_id(owner), map_id(company)
            label = ownership_types.get(row.get('type'), '지분 관계')
            step = edge(a, b, 'ownership', label,
                        f"공개 자료의 {label} 연결", row.get('source_url') or row.get('url'))
            if step:
                portfolio.append({'id': f'{group}:{theme}:owner:{owner}:{company}', 'theme': theme,
                                  'category': 'ownership', 'nodes': [a, b], 'steps': [step], 'measures': []})
        for row in catalogue.get('service_relationships', []):
            a, b = row['source_code'], row['related_code']
            step = edge(a, b, 'other', '서비스 협력', '공개 자료의 서비스·정비 관계', row['source_url'])
            if step:
                portfolio.append({'id': f'{group}:{theme}:service:{a}:{b}', 'theme': theme,
                                  'category': 'other', 'nodes': [a, b], 'steps': [step], 'measures': []})
        for row in display.get('context_edges', []):
            a, b = map_id(row['from']), map_id(row['to'])
            step = edge(a, b, 'other', row['kind_ko'], row['summary_ko'], row['source_url'])
            if step:
                portfolio.append({'id': f"{group}:{row['from']}:{row['to']}:context", 'theme': theme,
                                  'category': 'other', 'nodes': [a, b], 'steps': [step], 'measures': []})

    # Only the same stated program and consecutive documented levels may extend an existing path.
    index={}
    for key,path in joinable:
        index.setdefault(key,[]).append(path)
    for (theme,program,tier,code),path in joinable:
        for other in index.get((theme,program,tier+1,path['nodes'][-1]),[]):
            if path['category']!=other['category']:
                continue
            route_nodes=path['nodes']+other['nodes'][1:]
            if len(route_nodes)>4 or len(set(route_nodes))!=len(route_nodes):
                continue
            portfolio.append({'id':path['id']+'>'+other['id'],'theme':theme,'category':path['category'],
                              'nodes':route_nodes,'steps':path['steps']+other['steps'],
                              'measures':path['measures']+other['measures'],
                              'tags':list(dict.fromkeys(path['tags']+other['tags']))})
    return portfolio,skipped


def build(repo, manifest):
    nodes={}
    themes={}
    paths=[]
    omissions=0
    account=manifest['known_names']
    for source in manifest['sources']:
        prefix='docs/research/'+source['directory']+'/'
        ref=source['ref']
        display=read_git(repo,ref,prefix+source['display']) if source.get('display') else {}
        validation=read_git(repo,ref,prefix+source['validation']) if source.get('validation') else {}
        for file in source['catalogues']:
            raw=read_git(repo,ref,prefix+file)
            batch,missing=paths_from_cards(source['key'],raw,display,validation,nodes,themes,account)
            paths.extend(batch)
            omissions+=missing
    ids={p['id'] for p in paths}
    if len(ids)!=len(paths):
        raise ValueError('Duplicate path identifiers')
    for path in paths:
        links = [(step['from'], step['to']) for step in path['steps']]
        if links != list(zip(path['nodes'], path['nodes'][1:])):
            raise ValueError(f"Disconnected path: {path['id']}")
    used={k for p in paths for k in p['nodes']}
    return {'schema':'calculator_industry_relations_v1','bands':BANDS,'themes':themes,
            'nodes':{k:nodes[k] for k in sorted(used)},'paths':paths,'skipped_unresolved':omissions}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo',type=Path,required=True)
    parser.add_argument('--sources',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    manifest=json.loads(args.sources.read_text())
    output=build(args.repo,manifest)
    args.out.write_text(json.dumps(output,ensure_ascii=False,separators=(',',':'),allow_nan=False)+'\n')
    print(len(output['themes']),'themes',len(output['nodes']),'nodes',len(output['paths']),'paths',
          'skipped=',output['skipped_unresolved'])


if __name__=='__main__':
    main()
