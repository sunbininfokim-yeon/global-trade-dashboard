import json,os,re
from concurrent.futures import ThreadPoolExecutor
from us_exec import web,reports,text
def P(t):
    try: return f"### {t[0]}\n{t[1]()}"
    except Exception as e: return f"### {t[0]}\nERR {type(e).__name__} {str(e)[:150]}"
def links(u,rx,n=14):
    s=reports.soup_of(web.get(u,timeout=30,retries=0)); A=[]
    for a in s.find_all('a',href=True):
        if re.search(rx,a['href'],re.I):
            b=a.find_parent(['tr','li','article']) or a.parent
            A.append((a.get_text(' ',strip=True)[:90],a['href'][-90:],re.sub(r'\s+',' ',b.get_text(' ',strip=True))[:230]))
    pg=[a['href'] for a in s.find_all('a',href=True) if 'page=' in a['href']][-3:]
    return f"{len(A)} pages {pg}\n"+"\n".join(map(str,A[:n]))
G="https://www.gao.gov/agency/"
def usgs():
    d=web.get_json("https://pubs.usgs.gov/pubs-services/publication?year=2026&typeName=Report&page_size=100&page_number=1")
    from collections import Counter
    c=Counter((r.get('seriesTitle') or {}).get('text') for r in d['records'])
    x=d['records'][0]; return f"{d.get('recordCount')} {len(d['records'])} {c}\n{ {k:str(x.get(k))[:150] for k in x} }"
T=[("gao-month",lambda:links("https://www.gao.gov/reports-testimonies/month-in-review/2026/October","products/")),
("gao-fy",lambda:links("https://www.gao.gov/reports-testimonies/month-in-review/2026","products/|month")),
("gao-agency",lambda:links("https://www.gao.gov/agencies","agency/",40)),
("gao-state",lambda:links(G+"department-state","products/")),
("gao-state1",lambda:links(G+"department-state?page=1","products/")),
("usgs",usgs),
("bea-y",lambda:links("https://www.bea.gov/news/archive?created_1=1","news/")),
("steo",lambda:links("https://www.eia.gov/outlooks/steo/outlook.php","archives|pdf")),
("eia-cab",lambda:links("https://www.eia.gov/analysis/reports.php","analysis|pdf",20)),
("isc",lambda:links("https://www.trade.gov/investment-climate-statements","climate",10)),
("isc2",lambda:links("https://www.trade.gov/country-commercial-guides","guide",10)),
("ntia",lambda:links("https://www.ntia.gov/reports-and-publications","report")),
("nccs",lambda:links("https://www.fhfa.gov/reports","report")),
]+[("gao-"+x,(lambda x=x:links(G+x,"products/",3))) for x in ["department-education","department-housing-and-urban-development","department-labor","department-agriculture","department-interior","department-defense","department-treasury","department-commerce","office-united-states-trade-representative","department-energy"]]
with ThreadPoolExecutor(8) as p:
    for r in p.map(P,T): print(r,flush=True)
