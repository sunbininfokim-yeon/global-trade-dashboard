import io, urllib.request, csv, sys
UA = {"User-Agent": "Mozilla/5.0 (compatible; rice-probe/1.0)"}
def get(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60).read()
W = "https://catalog.oae.go.th/dataset/d0c2c691-06b6-472f-98b9-3052478e6c63/resource/dba34f73-8bbe-41ad-8edd-0f55a3e125db/download/untitled-42.csv"
D = "https://catalog.oae.go.th/dataset/78d7a42f-2dfb-4e25-ae0c-521ad065bd0b/resource/fe0fcc99-8d05-4953-a2cb-88b4918cc8b7/download/untitled-21.xlsx"
b = get(W); print("WET bytes", len(b))
t = b.decode("utf-8-sig", errors="replace")
rows = list(csv.reader(io.StringIO(t)))
print("rows", len(rows)); [print(r) for r in rows[:6]]
print("...", rows[-2:])
for j in range(len(rows[0])):
    vals = sorted({r[j] for r in rows[1:] if len(r) > j})
    print("col", j, rows[0][j], len(vals), vals[:5], vals[-3:])
b = get(D); print("DRY bytes", len(b))
open("/tmp/dry.xlsx", "wb").write(b)
import subprocess; subprocess.run([sys.executable, "-m", "pip", "install", "-q", "openpyxl"])
import openpyxl
wb = openpyxl.load_workbook("/tmp/dry.xlsx", read_only=True)
for ws in wb.worksheets:
    rs = list(ws.iter_rows(values_only=True)); print("sheet", ws.title, len(rs))
    for r in rs[:6]: print(r)
    print("...", rs[-2:])
    for j in range(len(rs[0])):
        vals = sorted({str(r[j]) for r in rs[1:] if len(r) > j})
        print("col", j, rs[0][j], len(vals), vals[:5], vals[-3:])
