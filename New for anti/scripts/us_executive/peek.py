from us_exec import web,reports
import re
b=web.get("https://www.gao.gov/products/gao-27-108621"); s=reports.soup_of(b)
print("PEEK",[ (t.name,t.get("id"),t.get("class")) for t in s.find_all(["main","article"])][:12])
for h in s.find_all(["h2","h3"]): print("PEEK H",h.get_text(" ",strip=True)[:60], "|", h.parent.name, h.parent.get("class"), "|", h.parent.get_text(" ",strip=True)[:260])
print("PEEK P",[ (p.get_text(" ",strip=True)[:90],[q.name+str(q.get("class")) for q in list(p.parents)[:4]]) for p in s.find_all("p")][:14])
print("PEEK A",reports.page_abstract(b,"x"))
