import json,os,re
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
from us_exec import web,reports,text
k=os.environ.get('DATA_GOV_API_KEY','')
def P(n,f):
    try: r=f()
    except Exception as e: r=f"ERR {type(e).__name__} {str(e)[:200]}"
    return f"### {n}\n{r}"
def html(u): return web.get(u,timeout=30,retries=0)
def crec():
    out=[];mark="*";G=[]
    for _ in range(6):
        d=json.loads(web.get("https://api.govinfo.gov/search",data=json.dumps({"query":'collection:CREC and title:"EXECUTIVE COMMUNICATIONS" and publishdate:range(2026-01-01,2026-12-31)',"pageSize":100,"offsetMark":mark,"sorts":[{"field":"publishdate","sortOrder":"DESC"}],"historical":True,"resultLevel":"default"}).encode(),headers={"X-Api-Key":k,"Content-Type":"application/json"}))
        G+=d['results']; n=d.get('offsetMark')
        if not d['results'] or n==mark: break
        mark=n
    out.append(f"count {d.get('count')} got {len(G)} {Counter(g.get('title') for g in G).most_common(5)}\n{json.dumps(G[0])[:900]}")
    c=Counter();S=[]
    def one(g):
        b=html(f"https://www.govinfo.gov/content/pkg/{g['packageId']}/html/{g['granuleId']}.htm").decode('utf8','replace')
        return g,re.sub(r'\s+',' ',re.sub(r'<[^>]+>','',b))
    H=[g for g in G if '-PgH' in g.get('granuleId','')][:25]
    with ThreadPoolExecutor(6) as p:
        for g,t in p.map(one,H):
            if len(S)==0 and not c: out.append(t[:1500])
            for e in re.split(r'(?=\bEC-\d+\. )',t)[1:]:
                dep=text.department_of(e[:260]); rule='rule' if re.search(r'final rule|interim rule|temporary rule|Airworthiness|Final Regulation',e) else 'rep'
                c[(dep,rule)]+=1
                if dep in('state','housing','education') and rule=='rep': S.append((g['dateIssued'],dep,e[:330]))
    out.append(str(c)); out+= [str(x) for x in S[:45]]
    return "\n".join(out)
def fr():
    d=web.get_json("https://www.federalregister.gov/api/v1/documents.json?per_page=100&conditions[agencies][]=state-department&conditions[publication_date][gte]=2026-01-01&conditions[term]=report&conditions[type][]=NOTICE&fields[]=title&fields[]=publication_date")
    return "\n".join(r['publication_date']+' '+r['title'][:120] for r in d['results'])
def ctx(u,rx,n=6,w=700):
    s=html(u).decode('utf8','replace'); m=[x.start() for x in re.finditer(rx,s)]
    return f"{len(s)} hits {len(m)}\n"+"\n----\n".join(re.sub(r'\s+',' ',s[max(0,i-w//2):i+w//2]) for i in m[:n])
def links(u,rx):
    s=reports.soup_of(html(u)); A=[(a.get_text(' ',strip=True)[:90],a['href'][-130:]) for a in s.find_all('a',href=True) if re.search(rx,a['href']+a.get_text(' '),re.I)]
    return f"{len(A)}\n"+"\n".join(map(str,A[:25]))
def eric():
    d=web.get_json("https://api.ies.ed.gov/eric/?search=publisher%3A%22Institute%20of%20Education%20Sciences%22%20AND%20publicationdateyear%3A2026&format=json&rows=100&fields=id,title,url,publicationtype,source,e_fulltextauth,publicationdate")
    return "\n".join(str(x)[:330] for x in d['response']['docs'][:40])
T=[("crec",crec),("fr",fr),("eric",eric),
("bls",lambda:ctx("https://www.bls.gov/bls/news-release/home.htm",r'2026')),
("bls2",lambda:links("https://www.bls.gov/bls/news-release/home.htm",r'2026')),
("bls-emp",lambda:links("https://www.bls.gov/bls/news-release/empsit.htm",r'2026')),
("doloig",lambda:ctx("https://www.oig.dol.gov/audit-reports-results.htm?s=&y=2026&a=all",r'Full Report',3,1500)),
("hudnews",lambda:ctx("https://www.hud.gov/news",r'hud-no-26-098|hud-no-26-037',2,900)),
("hudarch",lambda:links("https://www.hud.gov/news",r'archive|2026|hud-no-26')),
("gaomonth",lambda:links("https://www.gao.gov/reports-testimonies/month-in-review",r'products|month')),
("gaotopic",lambda:links("https://www.gao.gov/international-affairs",r'products')),
("gaotopic2",lambda:links("https://www.gao.gov/housing",r'products')),
("gaotopic3",lambda:links("https://www.gao.gov/education",r'products')),
("gaoagency",lambda:links("https://www.gao.gov/agency/department-state",r'products')),
("kremb",lambda:links("https://kr.usembassy.gov/policy-history/official-reports/",r'report')),
("kremb2",lambda:links("https://kr.usembassy.gov/official-reports/",r'report')),
("ukemb",lambda:links("https://uk.usembassy.gov/official-reports/",r'report')),
("bea",lambda:ctx("https://www.bea.gov/news/archive",r'2026',5,700)),
("beacur",lambda:links("https://www.bea.gov/news/current-releases",r'/news/')),
("gao1",lambda:json.dumps(reports.page_abstract(html("https://www.gao.gov/products/gao-26-107406"),"x"))),
("nces",lambda:json.dumps(reports.page_abstract(html("https://nces.ed.gov/use-work/resource-library/report/compendium/condition-education-2026"),"x"))),
("hudnum",lambda:json.dumps(reports.page_abstract(html("https://www.hud.gov/news/hud-no-26-037"),"x"))),
]
with ThreadPoolExecutor(8) as p:
    for r in p.map(lambda t:P(*t),T): print(r,flush=True)
