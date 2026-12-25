import json,base64,gzip,collections
from concurrent.futures import ThreadPoolExecutor
from us_exec import web,pdftext
R=json.load(open('state/reports.json'))['rows'];c=collections.Counter();P=[]
for r in R:
    s=r['source_id']; mis='Industry Survey' in r['title']
    k=(s,r['title'].split(':')[0],mis) if s=='nmic' else (s,'')
    cap=(3 if mis else 1) if s=='nmic' else 4 if s in('cmr','doj-oig','tigta','dhs-oig') else 3
    if (r.get('abstract_source')=='pdf' or (not r.get('abstract') and '.pdf' in r['url'])) and c[k]<cap and not(s=='nmic' and not mis and sum(v for q,v in c.items() if q[0]=='nmic' and not q[2])>=20):
        c[k]+=1;P.append(r)
def f(r):
    try:
        b=web.get(r.get('landing_url') or r['url'],timeout=25,retries=0)
        if b[:5]!=b'%PDF-' or len(b)>12e6: return None
        return {'id':r['id'],'text':pdftext.read(b,24 if r['flagship'] else 6)['text']}
    except Exception as e: return {'id':r['id'],'err':str(e)[:80]}
with ThreadPoolExecutor(12) as p: out=[x for x in p.map(f,P) if x]
print('N',len(P),len(out),sum('err' in x for x in out))
z=base64.b64encode(gzip.compress(json.dumps(out).encode())).decode()
for i in range(0,len(z),4000): print('Z:'+z[i:i+4000])
