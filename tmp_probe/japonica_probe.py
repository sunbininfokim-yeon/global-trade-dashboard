import re, sys, urllib.request
from pathlib import Path
UA={"User-Agent":"Mozilla/5.0 (compatible; rice-probe/1.0)"}
def get(u,t=60):
    with urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=t) as r: return r.read()
for u in ["https://www.ams.usda.gov/mnreports/lr_gr410.txt","https://www.ams.usda.gov/mnreports/LR_GR410.TXT",
          "https://www.ams.usda.gov/mnreports/ams_1655.txt","https://www.ams.usda.gov/mnreports/lswrice.txt"]:
    try:
        t=get(u).decode("utf-8","replace"); print("OK",u,len(t))
        for l in t.splitlines():
            if re.search(r"(?i)medium|calif|short", l): print("   ",l[:160])
    except Exception as e: print("fail",u,e)
for u in ["https://www.ams.usda.gov/mnreports/ams_1655.pdf","https://www.ams.usda.gov/mnreports/LSWRICE.pdf"]:
    try:
        b=get(u); print("OK pdf",u,len(b))
        import subprocess, tempfile
        p=tempfile.mktemp(suffix=".pdf"); open(p,"wb").write(b)
        out=subprocess.run(["pdftotext","-layout",p,"-"],capture_output=True,text=True).stdout
        for l in out.splitlines():
            if re.search(r"(?i)medium|calif|short", l): print("   ",l[:170])
    except Exception as e: print("fail",u,e)
sys.path.insert(0,str(Path("New for anti/scripts/macro_monitor").resolve()))
from macro_monitor import kosis
for kw in ("산지쌀값","쌀 가격 산지","양곡 소비자가격 쌀"):
    try:
        for h in kosis.search(kw,count=8): print(" K",h.get("ORG_ID"),h.get("TBL_ID"),h.get("TBL_NM"),h.get("STRT_PRD_DE"),h.get("END_PRD_DE"),h.get("PRD_SE"))
    except Exception as e: print("kosis",e)
try:
    h=get("https://www.maff.go.jp/j/seisan/keikaku/soukatu/aitaikakaku.html").decode("utf-8","replace")
    print("MAFF links",sorted(set(re.findall(r'href="([^"]+\.(?:xlsx|xls|pdf|csv))"',h)))[:30])
except Exception as e: print("maff",e)
