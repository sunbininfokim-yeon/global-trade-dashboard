"""Temporary: what do candidate report pages answer to our own client?"""
import json, os, re, sys
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin
from us_exec import web, reports
def show(t):
    name,u=t[0],t[1]; rx=t[2] if len(t)>2 else None; o=[f"### {name} {u}"]
    try:
        b=web.get(u,timeout=30,retries=0)
        if b[:1] in b'{[': return "\n".join(o+["JSON "+b[:3500].decode('utf8','replace')])
        if b[:5]==b'%PDF-': return "\n".join(o+[f"PDF {len(b)}"])
        if re.search(rb'<(rss|feed|urlset|sitemapindex)\b',b[:3000]):
            ts=re.findall(rb'<(?:title|loc)>(.*?)</(?:title|loc)>',b,re.S); ds=re.findall(rb'<(?:pubDate|updated|lastmod)>(.*?)<',b)
            return "\n".join(o+[f"FEED n={len(ts)} dates {ds[:1]} {ds[-1:]}"]+["  "+x.decode('utf8','replace').strip()[:130] for x in ts[:8]+ts[-3:]]+(['  M '+x.decode() for x in ts if re.search(rx.encode(),x)][:25] if rx else []))
        s=reports.soup_of(b); title=s.title.get_text(strip=True) if s.title else ''
        A=[(re.sub(r'\s+',' ',a.get_text(' ',strip=True)),a['href']) for a in s.find_all('a',href=True)]
        o.append(f"HTML {len(b)} '{title[:70]}' links={len(A)}")
        o+= ["  P "+h[:150] for h in dict.fromkeys(h for _,h in A if re.search(r'[?&](page|start|paged)=|/page/\d',h))][:4]
        o+= ["  X "+(l.get('href') or '')[:150] for l in s.find_all('link',type=re.compile('rss|atom'))][:3]
        if rx:
            hits=[a for a in s.find_all('a',href=True) if re.search(rx,a['href']+' '+a.get_text(' '),re.I)]
            o.append(f"  hits={len(hits)}")
            for a in hits[:14]:
                b2=a.find_parent(['tr','li','article']) or a.parent; h0=a.find_previous(['h2','h3','h4','strong','button'])
                o.append(f"  {re.sub(chr(92)+'s+',' ',a.get_text(' ',strip=True))[:80]} | {a['href'][-90:]} | near: {re.sub(chr(92)+'s+',' ',b2.get_text(' ',strip=True))[:110]} | head: {h0.get_text(' ',strip=True)[:40] if h0 else ''}")
            return "\n".join(o)
        good=[(x,h) for x,h in A if re.search(r'report|public|\.pdf|2026|release|archive|quarter',x+h,re.I)]
        step=max(1,len(good)//14); o+=[f"  {x[:75]} | {h[-110:]}" for x,h in good[::step][:15]]
    except Exception as e: o.append(f"ERR {type(e).__name__} {str(e)[:150]}")
    return "\n".join(o)
T=[l.split(' ',2) for l in open('probe.txt').read().splitlines() if l.strip()]
with ThreadPoolExecutor(10) as p:
    for r in p.map(show,T): print(r,flush=True)
