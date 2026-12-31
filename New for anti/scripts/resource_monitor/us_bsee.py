"""US federal Gulf fields from BSEE and BOEM, compared with Global Energy Monitor.

    python3 -B scripts/resource_monitor/us_bsee.py <cache folder outside the repository> [--refresh]

Files, all from data.bsee.gov: OGOR-A (monthly output of every completion since 1947, with the official field number),
the field reserve history and Table 4 of the yearly reserves report, the block index of fields, and all boreholes.
GEM lists assets, one operator's part of a field, and writes the BSEE field or block number in the name. So the join is
by that number. Several assets on one field are parts: they get the field's output but no stage of their own.
Units stay BSEE's: oil and condensate in barrels, gas in thousand cubic feet. BSEE does not class
production as conventional or not, and GEM does so for some assets only.
"""
import argparse
import collections
import concurrent.futures
import csv
import glob
import hashlib
import io
import json
import math
import re
import subprocess
from pathlib import Path
from zipfile import ZipFile

import openpyxl
from pyproj import Transformer

APP = Path(__file__).resolve().parents[2]
DATA = APP / "public/data/resource_monitor"
GEM = DATA / "countries/USA.json"
OUT = APP / "public/data/us_gulf_fields_bsee.json"
DIFF = Path(__file__).with_name("review") / "us_bsee_diff.md"
SITE = "https://www.data.bsee.gov"
PAGE = SITE + "/Main/FieldReserves.aspx"
FIXED = {
    "bore.zip": "/Well/Files/BoreholeRawData.zip", "appendix_a.zip": "/FieldReserves/Files/appendadelimit.zip",
    "master.zip": "/FieldReserves/Files/mastdatadelimit.zip", "tables.zip": "/FieldReserves/Files/2024%20Tables%20xlsx%20Public.zip",
    "history.zip": "/FieldReserves/Files/2024%20Hist.zip",
}
RECENT = 36
FAR = 10  # km from the field's nearest producing well; blocks are 4.8 km wide
CODE = re.compile(r"\b(?:WLD)?([A-Z]{2}\d{3}[A-Z]?)\b")
# Same block number, another field: BSEE's KC964 is Hadrian South, found in 2008. Kosmos drilled Tiberius there in 2023.
APART = {"gem-goget:L100000320669"}
GEM_STAGE = {"operating": "operating", "development": "development", "discovered": "discovered"}


def curl(url, path):
    part = path.with_name(path.name + ".part")
    part.unlink(missing_ok=True)
    subprocess.run(["curl", "-fsSL", "--max-time", "300", "--retry", "3", "--proto", "=https", "--proto-redir", "=https", url, "-o", str(part)], check=True)
    part.replace(path)


def refresh(cache, everything):
    curl(SITE + "/Main/Production.aspx", cache / "production.html")
    links = sorted(set(re.findall(r'href="(/Production/Files/ogora\w*delimit\.zip)"', (cache / "production.html").read_text(encoding="utf8", errors="replace"))))
    if len(links) < 34:
        raise ValueError(("OGOR-A files", len(links)))
    (cache / "ogor.json").write_text(json.dumps([u.rsplit("/", 1)[1] for u in links]), encoding="utf8")
    late = {str(max(int(y) for u in links for y in re.findall(r"20\d\d", u)) - k) for k in (0, 1)}
    # Closed years are kept from the last run. Operators still amend the newest ones.
    due = [u for u in links if everything or not (cache / u.rsplit("/", 1)[1]).exists() or "ogoradelimit" in u or any(y in u for y in late)]
    jobs = [(SITE + u, cache / u.rsplit("/", 1)[1]) for u in due] + [(SITE + u, cache / n) for n, u in FIXED.items()]
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda j: curl(*j), jobs))


def one(path):
    """(field, month) -> [oil, gas], (field, year) -> operator -> [oil, gas], field -> producing API numbers."""
    months, shares, wells = {}, {}, collections.defaultdict(set)
    with ZipFile(path) as z:
        name, = [n for n in z.namelist() if n.endswith(".txt")]
        with z.open(name) as f:
            for r in csv.reader(io.TextIOWrapper(f, encoding="latin1")):
                if len(r) != 19:
                    raise ValueError(("OGOR-A row", path.name, len(r)))
                oil, gas, field, month = int(r[5] or 0), int(r[6] or 0), r[13].strip(), r[2].strip()
                m = f"{month[:4]}-{month[4:6]}"
                cell = months.setdefault((field, m), [0, 0])
                part = shares.setdefault((field, m[:4]), {}).setdefault(r[12].strip(), [0, 0])
                for c in (cell, part):
                    c[0] += oil
                    c[1] += gas
                if oil > 0 or gas > 0:
                    wells[field].add(r[8].strip())
    return months, shares, dict(wells)


def output(cache):
    names = json.loads((cache / "ogor.json").read_text(encoding="utf8"))
    months, shares, wells, owner = collections.defaultdict(dict), {}, collections.defaultdict(set), {}
    with concurrent.futures.ProcessPoolExecutor(4) as pool:
        for name, (a, b, c) in zip(names, pool.map(one, [cache / n for n in names])):
            for (field, m), v in a.items():
                if owner.setdefault(m, name) != name:
                    raise ValueError(("month in two files", m, name, owner[m]))
                months[field][m] = v
            shares.update(b)
            for field, got in c.items():
                wells[field] |= got
    return months, shares, wells, max(owner)


def delimited(path):
    with ZipFile(path) as z:
        name, = [n for n in z.namelist() if n.endswith(".txt")]
        return [[c.strip() for c in r] for r in csv.reader(io.TextIOWrapper(io.BytesIO(z.read(name)), encoding="latin1"))]


def sheet(path, inside, name):
    with ZipFile(path) as z:
        member, = [n for n in z.namelist() if n.endswith(".xlsx") and inside in n]
        book = openpyxl.load_workbook(io.BytesIO(z.read(member)), read_only=True, data_only=True)
    return book[name].iter_rows(values_only=True)


def history(cache):
    """field -> [year, discovery year, original oil, original gas, remaining oil, remaining gas], barrels and Mcf."""
    rows = sheet(cache / "history.zip", "Reserve History", "2024 OFFLDHIST")
    head = next(rows)
    want = ["FIELD", "YEAR", "DISCYR", "Orig Oil Reserves", "Orig Gas Reserves", "Oil Reserves", "Gas Reserves"]
    at = [head.index(w) for w in want]
    out = collections.defaultdict(list)
    for r in rows:
        if r[at[0]] and r[at[1]]:
            out[r[at[0]].strip()].append([r[i] for i in at[1:]])
    names = {}
    for r in sheet(cache / "tables.zip", "Tables", "2024 - Table 4, All"):
        if isinstance(r[1], int) and r[2]:
            names[r[2].strip()] = dict(nick=(r[3] or "").strip(), depth=r[5], type=r[6])
    return out, names


def boreholes(cache):
    """API -> name and WGS84 position of the well bottom."""
    move, out = Transformer.from_pipeline("urn:ogc:def:coordinateOperation:EPSG::15856"), {}
    with ZipFile(cache / "bore.zip") as z, z.open("BoreholeRawData/mv_boreholes_all.txt") as f:
        for r in csv.DictReader(io.TextIOWrapper(f, encoding="latin1")):
            if r["REGION_CODE"] == "G" and all(re.fullmatch(r"-?\d+\.\d+", r[c]) for c in ("BOTM_LATITUDE", "BOTM_LONGITUDE")):  # blank or ***** where not given
                lat, lon = move.transform(float(r["BOTM_LATITUDE"]), float(r["BOTM_LONGITUDE"]))
                out[r["API_WELL_NUMBER"].strip()] = dict(pos=[lon, lat], block=r["BOTM_AREA_CODE"].strip() + r["BOTM_BLOCK_NUMBER"].strip().zfill(3),
                                                         lease=r["BOTM_LEASE_NUMBER"].strip())
    return out


def km(a, b):
    return math.hypot((a[0] - b[0]) * math.cos(math.radians(a[1])), a[1] - b[1]) * 111.2


def middle(points):
    """The well nearest to the average of all of them, so the point is a real well."""
    x, y = (sum(p[1][i] for p in points) / len(points) for i in (0, 1))
    return min(points, key=lambda p: (km(p[1], (x, y)), p[0]))


def words(nick):
    return re.sub(r"[A-Za-z]+", lambda m: m[0].capitalize(), nick.lower()) if nick else ""


def series(months, through):
    live = [m for m, v in months.items() if v[0] > 0 or v[1] > 0]
    if not live:
        return {}
    first, last, years = min(live), max(live), {}
    for m in sorted(months):
        if first <= m <= last:
            y = years.setdefault(int(m[:4]), [0, 0, 0])
            for i, v in enumerate((1, *months[m])):
                y[i] += v
    since = int(through[:4]) * 12 + int(through[5:]) - RECENT
    near = [[m, *months[m]] for m in sorted(months) if first <= m <= last and int(m[:4]) * 12 + int(m[5:]) > since]
    return dict(first_output=first, last_output=last, annual=[[y, *v] for y, v in years.items()], **(dict(monthly=near) if near else {}))


def differences(metrics, code, months, shares):
    """GEM's yearly output against the field and against each operator's part of it."""
    same, diff = 0, []
    for m in metrics:
        i = {("oil / production", "bbl/y"): 0, ("gas / production", "thousand cubic feet/y"): 1}.get((m["basis"], m["unit"]))
        if i is None or m["kind"] != "production":
            continue
        got = [v[i] for k, v in months.items() if k.startswith(str(m["year"]))]
        if not got:
            continue
        parts = [v[i] for v in shares.get((code, str(m["year"])), {}).values()]
        if any(abs(v - m["value"]) <= max(1, v * 0.02) for v in [sum(got), *parts]):
            same += 1
        else:
            diff.append([("oil", "gas")[i], m["year"], m["value"], sum(got)])
    return same, diff


def left(metrics, rows):
    """GEM's remaining reserves against BOEM's for the same year end: [same, different]."""
    got, out = {r[0]: r for r in rows}, [0, []]
    for m in metrics:
        i = {"oil / remaining reserves": (4, 1e6, "million bbl"), "gas / remaining reserves": (5, 1e6, "billion cubic feet")}.get(m["basis"])
        if not i or m["unit"] != i[2] or m["year"] not in got or got[m["year"]][i[0]] is None:
            continue
        ours = got[m["year"]][i[0]] / i[1]
        if abs(ours - m["value"]) <= max(0.06, ours * 0.01):
            out[0] += 1
        else:
            out[1].append([m["basis"].split(" / ")[0], m["year"], m["value"], round(ours, 2)])
    return out


def build(cache):
    months, shares, producing, through = output(cache)
    past, names = history(cache)
    bores = boreholes(cache)
    index, leases = collections.defaultdict(set), collections.defaultdict(set)
    for area, block, field, lease, _ in delimited(cache / "appendix_a.zip"):
        index[area + block.replace(" ", "").zfill(3)].add(field)
        leases[field].add((area + block.replace(" ", "").zfill(3), lease))
    known = past.keys() | {f for f, v in months.items() if series(v, through)}
    details = {}
    for p in glob.glob(str(DATA / "facility_details/USA/*.json")):
        details.update(json.loads(Path(p).read_text(encoding="utf8")))
    sites = [dict(f, metrics=details[f["id"]]["metrics"], detail=details[f["id"]]["detail"], owners=details[f["id"]]["owners"])
             for f in json.loads(GEM.read_text(encoding="utf8")) if f["facility_type"] == "oil_gas_field" and "Federal offshore" in f["name"]]
    join, unmatched = {}, []
    for f in sites:
        found = CODE.search(f["name"])
        code = found and f["id"] not in APART and found[1]
        if code in known:
            join[f["id"]] = (code, "field")
        elif code and len(index[code]) == 1 and next(iter(index[code])) in known:
            join[f["id"]] = (next(iter(index[code])), "block")
        else:
            unmatched.append(f)
    many = collections.Counter(c for c, _ in join.values())
    limit = int(through[:4]) * 12 + int(through[5:]) - 12

    def record(code):
        made, rows, n = series(months.get(code, {}), through), sorted(past.get(code, [])), names.get(code, {})
        r = dict(name=f"{words(n['nick'])} ({code})" if n.get("nick") else code, setting="offshore", **made)
        if rows:
            if rows[-1][1]:
                r["discovered"] = str(rows[-1][1])
            # Original oil and gas, then what was left at year end: million barrels and billion cubic feet. The screen heads it.
            r["reserves_history"] = [[y, *(None if v is None else round(v / 1e6, 2) for v in vs)] for y, _, *vs in rows[-6:][::-1]]
        if n:
            r["facts"] = ([["수심", f"{n['depth'] * 0.3048:,.0f} m"]] if n["depth"] is not None else []) + ([["BOEM 구분", {"O": "유전", "G": "가스전"}[n["type"]]]] if n["type"] else [])
        now = collections.Counter()
        for y in {m[:4] for m in months.get(code, {}) if int(m[:4]) * 12 + int(m[5:]) > limit}:
            for who, (oil, gas) in shares.get((code, y), {}).items():
                now[who] += oil + gas / 6000  # only to order the names
        if now := [who for who, v in now.most_common() if v > 0]:
            r["producers"] = now
        if made:
            late = int(made["last_output"][:4]) * 12 + int(made["last_output"][5:]) > limit
            r.update(stage="operating" if late else "ended", stage_from="output")
        return r

    def spot(code):
        """A well of the field: one that produced, or else one in the field's own block and lease."""
        got = [(a, bores[a]["pos"]) for a in producing.get(code, ()) if a in bores]
        kind = "생산 시추공"
        if not got:
            got, kind = [(a, b["pos"]) for a, b in bores.items() if (b["block"], b["lease"]) in leases[code]], "유전 구역의 시추공"
        if not got:
            return None
        api, p = middle(got)
        return dict(pos=[round(p[0], 5), round(p[1], 5)], bore=dict(name=f"API {api}", kind=kind))
    fields, extra, unplaced = {}, {}, []
    for f in sites:
        # The country file holds only the light columns, so what the screen needs of GEM's detail travels here.
        gem = dict(metrics=f["metrics"], owners=f["owners"] or [], detail={k: f["detail"].get(k) for k in ("discovery_year", "start_year", "fid_year", "status_year", "production_type", "location_raw", "location_source_key", "location_name") if k in f["detail"]})
        if f["id"] not in join:
            fields[f["id"]] = dict(gem=gem, how="none")
            continue
        code, by = join[f["id"]]
        whole = by == "field" and many[code] == 1
        r = dict(record(code), code=code, how="name" if whole else "part", gem=gem)
        r["same"], r["diff"] = differences(f["metrics"], code, months.get(code, {}), shares)
        r["left"] = left(f["metrics"], past.get(code, []))
        notes = []
        if by == "block":
            notes.append(f"{CODE.search(f['name'])[1]}은 구역 번호입니다. BSEE 색인에서 이 구역은 {r['name']} 유전에 들어 있습니다.")
        if not whole:
            notes.append("아래 생산량과 매장량 이력은 유전 전체 값입니다. 같은 유전의 다른 자산과 더하면 안 됩니다.")
            for k in ("stage", "stage_from", "discovered"):
                r.pop(k, None)
        r["notes"] = notes
        # GEM's own point, also after site_fixes.py moved it.
        raw = f["detail"].get("location_raw") or f["location"]
        at = [raw["lon"], raw["lat"]]
        near = [bores[a]["pos"] for a in producing.get(code, ()) if a in bores]
        if at[0] is None:
            r.update(spot(code) or {} if whole else {})
        elif near and by == "field":
            r["km"] = round(min(km(p, at) for p in near), 1)
        theirs = GEM_STAGE.get(f["status"], "ended")
        if r.get("stage") and f["status"] != "unknown" and r["stage"] != theirs:
            r["gem_stage"] = theirs
        if r.get("discovered") and f["detail"].get("discovery_year") and int(r["discovered"]) != f["detail"]["discovery_year"]:
            r["discovery_diff"] = [f["detail"]["discovery_year"], int(r["discovered"])]
        if whole and r.get("first_output") and f["detail"].get("start_year") and int(r["first_output"][:4]) != f["detail"]["start_year"]:
            r["start_diff"] = [f["detail"]["start_year"], int(r["first_output"][:4])]
        fields[f["id"]] = {k: v for k, v in r.items() if v not in ([], None)} | dict(diff=r["diff"], same=r["same"])
    # A field held in several assets gets a row of its own, so its output is ranked once.
    for code in sorted(known - {r["code"] for r in fields.values() if r["how"] == "name"}):
        at = spot(code)
        if not at:
            unplaced.append(code)
            continue
        r = record(code)
        r.setdefault("stage", "unknown")
        r.pop("monthly", None)
        if many[code]:
            r["notes"] = [f"Global Energy Monitor는 이 유전을 자산 {many[code]}곳으로 나눠 적었습니다. 그 자산들도 이 목록에 따로 있습니다."]
        extra["bsee:" + code] = dict(r, code=code, products=["oil", "gas"], **at)
    used = [*FIXED, *json.loads((cache / "ogor.json").read_text(encoding="utf8"))]
    doc = dict(version=2, page=PAGE, output_through=through, columns=["oil and condensate bbl", "gas Mcf"],
               receipts={n: hashlib.sha256((cache / n).read_bytes()).hexdigest() for n in used}, fields=fields, extra=extra)
    total = [sum(v[i] for f in months.values() for m, v in f.items() if m.startswith("2024")) for i in (0, 1)]
    return doc, sites, unmatched, unplaced, spot, total


def report(doc, sites, unmatched, unplaced, spot, total):
    by, F = {f["id"]: f for f in sites}, {k: r for k, r in doc["fields"].items() if r["how"] != "none"}
    W = {"operating": "생산 중", "ended": "중단", "development": "개발 중", "discovered": "발견", "unknown": "생산 기록 없음"}
    short = lambda f: re.sub(r" (Oil and Gas|Oil|Gas) (Asset|Field)| \(Federal offshore, United States\)$", "", f["name"]).strip()
    pick = lambda test: sorted((k for k, r in F.items() if test(r)), key=lambda k: short(by[k]))
    placed = [r["km"] for r in F.values() if "km" in r]
    judged = [r for r in F.values() if "stage" in r]
    found = [r for k, r in F.items() if r.get("discovered") and by[k]["detail"].get("discovery_year")]
    began = [r for k, r in F.items() if r["how"] == "name" and r.get("first_output") and by[k]["detail"].get("start_year")]
    same, wrong = sum(r["same"] for r in F.values()), [(k, d) for k, r in F.items() for d in r["diff"]]
    held, off = sum(r["left"][0] for r in F.values()), [(k, d) for k, r in F.items() for d in r["left"][1]]
    count = collections.Counter(e["stage"] for e in doc["extra"].values())
    line = lambda what, n, bad: f"|{what}|{n}|{n - bad}|{bad}|"
    L = ["# 미국 멕시코만 연방 해역 유·가스전: BSEE·BOEM 원본 대조", "",
         f"`us_bsee.py`가 만든다. 1947년부터 {doc['output_through']}까지의 시추공별 월 생산량(OGOR-A), 2024년 말 매장량 이력, 구역별 유전 색인, 시추공 좌표를 유전 번호로 묶어 Global Energy Monitor와 비교했다. 번호로만 연결했다.", "",
         "|항목|비교|같음|다름|", "|---|---:|---:|---:|",
         line(f"위치(그 유전의 생산 시추공에서 {FAR} km 안)", len(placed), sum(k > FAR for k in placed)),
         line("단계(유전 하나에 자산 하나인 곳)", len(judged), sum("gem_stage" in r for r in judged)),
         line("발견 연도", len(found), sum("discovery_diff" in r for r in found)),
         line("생산 개시 연도", len(began), sum("start_diff" in r for r in began)),
         line("연간 생산량(유전 전체나 한 운영사 합계와 2% 안)", same + len(wrong), len(wrong)),
         line("2019년 말 남은 매장량(1% 안)", held + len(off), len(off)), "",
         f"- Global Energy Monitor 자산 {len(sites)}곳 중 {len(F)}곳을 연결했다. 이 가운데 {sum(r['how'] == 'part' for r in F.values())}곳은 유전의 일부라 단계를 견주지 않았다.",
         f"- 유전 {len(doc['extra'])}곳을 더했다. BSEE에만 있는 곳과, 자산 여럿으로 나뉘어 유전 전체 줄이 없던 {sum('notes' in e for e in doc['extra'].values())}곳이다(" + ", ".join(f"{W[s]} {n}" for s, n in count.most_common()) + ").",
         f"- 다 더한 2024년 생산량은 원유 하루 {total[0] / 366:,.0f}배럴, 가스 하루 {total[1] / 366 / 1e6:,.2f}십억 세제곱피트다.",
         f"- 생산 유형은 Global Energy Monitor가 {sum(bool(f['detail'].get('production_type')) for f in sites)}곳에만 적었고 모두 전통형이다. BSEE는 나누지 않는다. 나머지는 유형 미기재로 두며 전통형으로 추정하지 않는다.",
         "- 단계는 최근 12개월 생산 기록으로 판단했다. 폐쇄 여부가 아니다.", "",
         f"## 위치가 {FAR} km 넘게 벗어난 곳", "", "모두 그 자산의 시추공 위치로 옮겼다(`site_fixes.py`). Tiberius(KC964)도 171 km 벗어나 있어 옮겼다. 같은 구역 번호의 BSEE 유전은 2008년에 발견된 Hadrian South라 생산량은 연결하지 않았다.", "", "|자산|거리|", "|---|---:|"]
    L += [f"|{short(by[k])}|{F[k]['km']} km|" for k in sorted(pick(lambda r: r.get("km", 0) > FAR), key=lambda k: -F[k]["km"])]
    L += ["", "## 단계가 다른 곳", "", "|자산|GEM|BSEE 생산 기록|마지막 생산|", "|---|---|---|---|"]
    L += [f"|{short(by[k])}|{W[F[k]['gem_stage']]}|{W[F[k]['stage']]}|{F[k]['last_output']}|" for k in pick(lambda r: "gem_stage" in r)]
    for what, tag in (("발견 연도", "discovery_diff"), ("생산 개시 연도", "start_diff")):
        L += ["", f"## {what}가 다른 곳", "", "|자산|GEM|BSEE·BOEM|", "|---|---:|---:|"] + [f"|{short(by[k])}|{F[k][tag][0]}|{F[k][tag][1]}|" for k in pick(lambda r: tag in r)]
    L += ["", "## 연간 생산량이 다른 값", "", "BSEE 값은 유전 전체다.", "", "|자산|항목|연도|GEM|BSEE|", "|---|---|---:|---:|---:|"]
    L += [f"|{short(by[k])}|{'원유(배럴)' if d[0] == 'oil' else '가스(천 세제곱피트)'}|{d[1]}|{d[2]:,.0f}|{d[3]:,}|" for k, d in sorted(wrong, key=lambda x: short(by[x[0]]))]
    L += ["", "## 남은 매장량이 다른 값", "", "|자산|항목|연말|GEM|BOEM|", "|---|---|---:|---:|---:|"]
    L += [f"|{short(by[k])}|{'원유(백만 배럴)' if d[0] == 'oil' else '가스(십억 세제곱피트)'}|{d[1]}|{d[2]:,}|{d[3]:,}|" for k, d in sorted(off, key=lambda x: short(by[x[0]]))]
    L += ["", "## 연결하지 못한 곳", "", ", ".join(sorted(short(f) for f in unmatched)), "", "## 좌표가 없는 BSEE 유전", "", ", ".join(unplaced) or "없음", ""]
    return "\n".join(L)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("cache", type=Path)
    p.add_argument("--refresh", action="store_true")
    p.add_argument("--all", action="store_true", help="download closed years again too")
    a = p.parse_args()
    a.cache.mkdir(parents=True, exist_ok=True)
    if a.refresh:
        refresh(a.cache, a.all)
    result = build(a.cache)
    OUT.write_text(json.dumps(result[0], ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf8")
    DIFF.write_text(report(*result), encoding="utf8")
    for k, r in result[0]["fields"].items():
        if r.get("km", 0) > FAR:
            print("far", k, r["name"], r["km"], result[4](r["code"]))
    print(sum(r["how"] != "none" for r in result[0]["fields"].values()), "joined,", len(result[2]), "not joined,", len(result[0]["extra"]), "fields added")
