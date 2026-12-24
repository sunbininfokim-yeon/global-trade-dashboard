import json,sys
from us_exec import reports,focus
from concurrent.futures import ThreadPoolExecutor
src=reports.expand(json.load(open('config/report_sources.json'))['sources'])
i=next(k for k,s in enumerate(src) if s['id']=='nmic'); src=src[i:]
E={'fr':reports.from_fr,'usgs':reports.from_usgs,'nmic':reports.from_nmic,'current':reports.from_current}
def run(s):
    try: rows=E[s['adapter']](s) if s['adapter'] in E else reports.from_list(s,{})
    except Exception as e: return s,[],f'{type(e).__name__} {str(e)[:90]}'
    for r in rows: r.setdefault('dept',s.get('dept'))
    return s,rows,''
with ThreadPoolExecutor(10) as p: res=list(p.map(run,src))
for s,rows,e in res:
    print(f"## {s['id']} {len(rows)} {e}")
    n=60 if s['adapter'] in('fr','usgs') or s['id'] in('ustr-press','ustr-art') else 4
    for r in rows[:n]:
        t=[a['id']+'.'+str(focus.topic_of(a,r)) for a in focus.AREAS if focus.topic_of(a,r)]
        print('  ',r['date'],r['title'][:95],'<'+r['url'][-45:]+'>',t,(r['abstract'] or '')[:60] if s['adapter']=='current' else '')
def en(s,rows):
    r=reports.enrich(rows[0]); return s['id'],r['date'],r['title'][:40],r.get('fetch_error'),(r['abstract'] or '')[:170]
print('## ENRICH')
with ThreadPoolExecutor(10) as p:
    for x in p.map(lambda z: en(z[0],z[1]),[(s,r) for s,r,e in res if r and s['adapter'] not in('current','fr')]): print('  ',x)
from us_exec import web
for u in ('https://fiscal.treasury.gov/accounting/monthly-treasury-statement/previous','https://fiscal.treasury.gov/accounting/treasury-bulletin/previous','https://www.tigta.gov/reports/list'):
    try:
        so=reports.soup_of(web.get(u)); [t.decompose() for t in so(['nav','header','footer']) if not t.decomposed]
        print('##',u); print('\n'.join('   '+a['href'][:130]+' | '+a.get_text(' ',strip=True)[:40] for a in so.find_all('a',href=True) if ('page' in a['href'] or 'pdf' in a['href'] or '20' in a['href'] or 'mts' in a['href']))[:2500])
    except Exception as e: print(u,e)
