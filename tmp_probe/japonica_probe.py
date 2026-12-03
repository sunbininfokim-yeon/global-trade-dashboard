import re, subprocess, tempfile, urllib.request
UA={"User-Agent":"Mozilla/5.0 (compatible; rice-probe/1.0)"}
def get(u,t=60):
    with urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=t) as r: return r.read()
b=get("https://www.ams.usda.gov/mnreports/ams_1655.pdf"); p=tempfile.mktemp(suffix=".pdf"); open(p,"wb").write(b)
out=subprocess.run(["pdftotext","-layout",p,"-"],capture_output=True,text=True).stdout
print("\n".join(out.splitlines()[:45]))
h=get("https://www.maff.go.jp/j/seisan/keikaku/soukatu/aitaikakaku.html").decode("utf-8","replace")
for m in re.finditer(r'href="([^"]+\.csv)"', h):
    ctx=re.sub(r"<[^>]+>"," ",h[max(0,m.start()-300):m.end()+50]); print("LINK",m.group(1),"|",re.sub(r"\s+"," ",ctx)[-200:])
for l in ["./attach/other/aitaikakaku-281.csv","./attach/other/aitaikakaku-293.csv","./attach/other/aitaikakaku-294.csv","./attach/other/aitaikakaku-285.csv"]:
    t=get("https://www.maff.go.jp/j/seisan/keikaku/soukatu/"+l[2:]).decode("utf-8-sig","replace")
    print("==",l); print("\n".join(t.splitlines()[:14]))
