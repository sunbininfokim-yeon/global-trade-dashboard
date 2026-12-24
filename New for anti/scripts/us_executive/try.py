import re
from us_exec import web,reports
B='https://www.usgs.gov/centers/national-minerals-information-center/'
for m in ('copper','nickel','lithium','rare-earths','titanium','lead'):
    try:
        s=reports.soup_of(web.get(B+m+'-statistics-and-information'))
        L=[a['href'] for a in s.find_all('a',href=True) if re.search(r'mis|mcs|survey',a['href'],re.I)]
        print('##',m,len(L),[x for x in L if '2026' in x or '2025' in x][:30],L[:6])
    except Exception as e: print('##',m,e)
