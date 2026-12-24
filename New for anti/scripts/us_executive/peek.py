import re,json
from concurrent.futures import ThreadPoolExecutor
from us_exec import web,reports
def links(u,rx,n=22):
    b=web.get(u,timeout=30,retries=0)
    if b.lstrip()[:5] in(b"<?xml",b"<rss ") :
        T=re.findall(rb"<title>(.*?)</title>.*?(?:<pubDate>(.*?)</pubDate>|$)",b,re.S)
        return f"FEED {len(T)}\n"+"\n".join("  "+t.decode('utf8','replace')[:130]+" | "+d.decode()[:25] for t,d in T[:n])
    if b.lstrip()[:1] in b"{[" : return "JSON "+b[:5200].decode()
    s=reports.soup_of(b); L={}
    for t in s(['nav','header','footer']):
        if not t.decomposed: t.decompose()
    for a in s.find_all('a',href=True):
        if re.search(rx,a['href']+' '+a.get_text(' '),re.I) and a['href'] not in L:
            box=a.find_parent(['tr','li','article']) or a.parent
            L[a['href']]=(re.sub(r'\s+',' ',a.get_text(' ',strip=True))[:100],re.sub(r'\s+',' ',box.get_text(' ',strip=True))[:110])
    return f"HTML {len(b)} hits {len(L)} title {(s.title.get_text(strip=True) if s.title else '')[:50]}\n"+"\n".join(f"  {t} | {h[-95:]} | {x}" for h,(t,x) in list(L.items())[:n])
T=[l.split(' ',2) for l in open('peek.txt').read().strip().splitlines()]
def one(t):
    try: r=links(t[1],t[2] if len(t)>2 else '.')
    except Exception as e: r=f"ERR {type(e).__name__} {str(e)[:100]}"
    return f"### {t[0]} {t[1]}\n{r}"
with ThreadPoolExecutor(16) as p:
    for r in p.map(one,T): print(r,flush=True)
print("### NASS")
import json as j
rows=[]
for p in range(0,101):
    pass
def pg(p):
    try: return j.loads(web.get(f"https://esmis.nal.usda.gov/api/v1/publication/findAll?page={p}",timeout=30,retries=1))["results"]
    except Exception as e: return []
with ThreadPoolExecutor(6) as p:
    for r in p.map(pg,range(101)): rows+=r
for r in rows:
    a=r.get("agency_acronym") or []
    if r.get("status")=="Active" and not any(x.startswith("AMS") for x in a): print(" ",a,r["title"],"|",r["frequency"],"|",(r.get("upcoming_releases") or [""])[0])
