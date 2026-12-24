from us_exec import web,reports
import re
u="https://www.dodig.mil/Reports/Audits-and-Evaluations/Article/4591331/x/"
b=web.get(u); t=b.decode("utf8","replace"); s=reports.soup_of(b)
print("PEEK",[(x.name,x.get("class"),len(x.get_text())) for x in s.find_all(["main","article"])][:9])
for m in list(re.finditer(r"20(26|27)",t))[:40]: print("PEEK D",re.sub(r"\s+"," ",t[max(0,m.start()-90):m.end()+30]))
b=web.get("https://www.dodig.mil/Reports/Audits-and-Evaluations/"); t=b.decode("utf8","replace")
print("PEEK L",re.findall(r"[^\"' ]*RSS[^\"' ]*",t)[:6])
i=t.find("Audits-and-Evaluations/Article/"); print("PEEK R",re.sub(r"\s+"," ",t[i-600:i+1500]))
