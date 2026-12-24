import re
from us_exec import web,reports
for u in ('https://www.tigta.gov/reports/audit','https://www.tigta.gov/reports/inspection-evaluation','https://www.tigta.gov/reports/list?page=2','https://www.tigta.gov/sitemap.xml','https://www.tigta.gov/reports/list'):
    try:
        b=web.get(u); so=reports.soup_of(b)
        L=[a['href'] for a in so.find_all('a',href=True) if re.search(r'reports/(audit|inspection)[^/]*/.',a['href'])]
        print('##',u,len(b),len(L),L[:3],L[-2:]); t=b.decode('utf8','replace')
        print(re.findall(r'<loc>(.*?)</loc>',t)[:8], [x[:160] for x in re.findall(r'<(?:button|a|input|select)[^>]*(?:pag|next|more|offset)[^>]*>',t,re.I)][:14], re.findall(r'(?:fetch|ajax|src)\W{1,4}["\'/][^"\' ]{5,90}',t)[:14])
        i=t.find('2026-09'); print(t[i-300:i+300] if i>0 else '')
    except Exception as e: print('##',u,e)
