"""UK oil and gas fields from the North Sea Transition Authority, compared with Global Energy Monitor.

    python3 -B scripts/resource_monitor/uk_nsta.py <cache folder outside the repository> [--refresh]

Three NSTA sources, joined to GEM by name or by a reviewed spelling. Never by distance.
  outlines  field register with outline, status, discovery and first production (offshore), and the onshore outlines,
            which carry a name and type only
  PPRS      monthly production by reporting unit since 1975
  consents  workbook of offshore development consents since 1976, with the block

NSTA also publishes a workbook of fields "in production". It still lists fields whose register entry says production
ceased (Hewett, Tern), so it is not used.
Volumes stay in NSTA's units: oil and condensate m³, gas thousand Sm³. A month NSTA leaves blank is null, not zero.
"""
import argparse
import collections
import concurrent.futures
import hashlib
import json
import math
import re
import subprocess
import urllib.parse
from pathlib import Path

import openpyxl
from shapely.geometry import Point, shape
from shapely.ops import nearest_points

APP = Path(__file__).resolve().parents[2]
GEM = APP / "public/data/resource_monitor/countries/GBR.json"
OUT = APP / "public/data/uk_fields_nsta.json"
DIFF = Path(__file__).with_name("review") / "uk_nsta_diff.md"
PAGE = "https://open-data-ukcs-transition.hub.arcgis.com/"
REST = "https://services-eu1.arcgis.com/OZMfUznmLTnWccBc/arcgis/rest/services/"
LAYERS = dict(offshore="Offshore_hydrocarbon_fields_(WGS84)", onshore="Onshore_hydrocarbon_fields_(WGS84)")
PPRS = "UKCS_hydrocarbon_field_production_reports_PPRS_points_(WGS84)"
CONSENTS = "https://www.nstauthority.co.uk/data-and-insights/data/themes/fields/"
FLOWS = ("OILPRODM3", "GCONDVOL", "AGASPROKSM", "DGASPROKSM")
STEP = 2000
RECENT = 36  # months kept in the monthly table
STAGE = {
    "PRODUCING": "operating", "CONSTRUCTION-FDP APPROV": "development", "PRODUCTION CEASED": "ended", "POST-COP": "ended",
    "PRODUCTION CEASED - VENT CONSENT NEEDED": "ended", "PRODUCTION SUSPENDED": "ended",
    "PRODUCTION SUSPENDED - POSSIBLE RESERVES REMAIN": "ended",
}
GEM_STAGE = {"operating": "operating", "development": "development", "discovered": "discovered"}
# One field, several spellings across NSTA's own tables. Left after key(), right the one kept.
SAME = {
    "NUGGET N1": "NUGGETS N1", "NUGGET N4": "NUGGETS N4", "MORECAMBE NORTH": "NORTH MORECAMBE", "MORECAMBE SOUTH": "SOUTH MORECAMBE",
    "SEAN NORTH": "NORTH SEAN", "SEAN SOUTH": "SOUTH SEAN", "CORMORANT SOUTH": "SOUTH CORMORANT", "LOMOND COLUMBUS": "COLUMBUS",
    "ALLIGN": "ALLIGIN", "ORLANDO REVISION": "ORLANDO", "PENGUIN EAST PENGUIN C D E": "PENGUIN EAST",
    "PENGUIN WEST PENGUIN A": "PENGUIN WEST", "BELL PERENCO PART OF BELL": "BELL PERENCO", "BELL": "BELL PERENCO",
    "C HANWORTH": "COLD HANWORTH", "BRAE EAST": "EAST BRAE", "NORTH ALWYN": "ALWYN NORTH", "INDE SOUTH WEST": "INDEFATIGABLE SOUTH WEST",
    "INDEFATIGABLE AMOCO": "INDEFATIGABLE", "INDEFATIGABLE SHELL": "INDEFATIGABLE", "LEMAN AMOCO": "LEMAN", "LEMAN SHELL": "LEMAN",
}
# GEM name after key(): (register entry, production unit, note). None where NSTA has no such record.
REVIEWED = {
    "BRAE SOUTH": ("BRAE", "BRAE SOUTH", "part"), "CLAIR PHASE 1": ("CLAIR", "CLAIR PHASE 1", "part"),
    "CLAIR RIDGE": ("CLAIR", "CLAIR RIDGE", "part"), "INDEFATIGABLE PERENCO": ("INDEFATIGABLE", "INDEFATIGABLE PERENCO", "part"),
    "LEMAN PERENCO": ("LEMAN", "LEMAN PERENCO", "part"), "LEMAN": ("LEMAN", "LEMAN", "part"),
    "RAVENSPURN N": ("RAVENSPURN NORTH", "RAVENSPURN N", "name"), "RAVENSPURN S": ("RAVENSPURN SOUTH", "RAVENSPURN S", "name"),
    "MARNOCK": ("MARNOCK SKUA COND", "MARNOCK", "name"), "MURLACH REDEVELOPMENT": (None, "MURLACH", "name"),
    "LENNOX": ("LENNOX GAS", "LENNOX", "name"), "FORVIE NORTH": ("FORVIE", "FORVIE NORTH", "part"),
    # NSTA splits these two by fluid. Both halves carry the same status and dates.
    "SCOTER": ("SCOTER GAS", "SCOTER", "name"), "STRATHSPEY": ("STRATHSPEY COND", "STRATHSPEY", "name"),
    "GRYPHON REDEVELOPMENT": ("GRYPHON", None, "part"), "HARDING REDEVELOPMENT": ("HARDING", None, "part"),
}
# Register entries already spoken for by a reviewed row, or that are the other half of one.
# Runs under both land and sea, so both registers hold a part. The offshore entry has the status.
BOTH = {"WYTCH FARM"}
COVERED = {"SCOTER OIL", "STRATHSPEY OIL"}


def key(name):
    s = re.sub(r"\(United Kingdom\)|[\[(]+\s*UK\s*[\])]|\[\s*(pt\.? ?of|part of)[^\]]*\]", "", name, flags=re.I).upper()
    s = re.sub(r"\b(OIL AND GAS|OIL|GAS)\s+(FIELD|PHASE)\b", "", s).replace("&", " AND ").replace("'", "")
    s = re.sub(r"[^A-Z0-9/]+", " ", s).strip()
    s = re.sub(r"\bPT OF\b", "PART OF", s)
    return SAME.get(s, s)


def curl(url, path):
    subprocess.run(["curl", "-fsSL", "--compressed", "--max-time", "90", "--retry", "3", "--proto", "=https",
                    "--proto-redir", "=https", url, "-o", str(path)], check=True)


def layer(name, path, **more):
    query = dict(where="1=1", outFields="*", f="geojson", orderByFields="OBJECTID", resultRecordCount=STEP)
    curl(REST + urllib.parse.quote(name) + "/FeatureServer/0/query?" + urllib.parse.urlencode({**query, **more}), path)
    d = json.loads(path.read_text(encoding="utf8"))
    if "count" not in d and "features" not in d:
        raise ValueError(("NSTA service", name, str(d)[:300]))
    return d


def refresh(cache):
    for where, name in LAYERS.items():
        d = layer(name, cache / (where + ".json"))
        if len(d["features"]) != layer(name, cache / "count.json", returnCountOnly="true", f="json")["count"]:
            raise ValueError(("NSTA page cut short", name))
    total = layer(PPRS, cache / "count.json", returnCountOnly="true", f="json")["count"]
    fields = "FIELDNAME,LOCATION,UNITTYPDES,PERIODYRMN," + ",".join(FLOWS)

    def page(at):
        return [f["attributes"] for f in layer(PPRS, cache / f"pprs-{at}.part", outFields=fields, returnGeometry="false",
                                                resultOffset=at, f="json")["features"]]
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        rows = [r for part in pool.map(page, range(0, total, STEP)) for r in part]
    if len(rows) != total:
        raise ValueError(("NSTA production rows", len(rows), total))
    (cache / "pprs.json").write_text(json.dumps(rows), encoding="utf8")
    for part in cache.glob("pprs-*.part"):
        part.unlink()
    curl(CONSENTS, cache / "fields.html")
    links = set(re.findall(r"/media/[a-z0-9]+/offshore-field-consents-as-at-\w+-\d{4}\.xlsx", (cache / "fields.html").read_text(encoding="utf8")))
    if len(links) != 1:
        raise ValueError(("NSTA consents link", links))
    url = urllib.parse.urljoin(CONSENTS, links.pop())
    curl(url, cache / "consents.xlsx")
    (cache / "consents.url").write_text(url, encoding="utf8")


def consents(cache):
    book = openpyxl.load_workbook(cache / "consents.xlsx", data_only=True)
    rows = list(book.active.iter_rows(values_only=True))
    if [str(v or "").strip() for v in rows[1][:5]] != ["Field Name", "Block Number", "Consent Date", "Operator at time of consent", "HC Type"]:
        raise ValueError(("NSTA columns", rows[1]))
    out = collections.defaultdict(lambda: dict(blocks=[], consents=[]))
    for name, block, date, operator, *_ in rows[2:]:
        if not name:
            continue
        r = out[key(name)]
        for q, b, part in re.findall(r"(\d{1,3})/(\d{1,2})\s*([A-Za-z]?)", str(block or "")):
            text = f"{int(q)}/{int(b)}{part.lower()}"
            if text not in r["blocks"]:
                r["blocks"].append(text)
        r["consents"].append([date.date().isoformat(), str(operator or "").strip()])
    for r in out.values():
        r["consents"].sort()
    return out


def month(v):
    v = (v or "").strip()
    return v.replace("/", "-") if re.fullmatch(r"\d{4}/\d{2}", v) else None


def register(cache):
    out = {}
    for where in LAYERS:
        for f in json.loads((cache / (where + ".json")).read_text(encoding="utf8"))["features"]:
            p = f["properties"]
            k = key(p["FIELDNAME"])
            if k in out:
                if k not in BOTH or where == "offshore":
                    raise ValueError(("two register entries", k))
                out[k]["shape"] = out[k]["shape"].union(shape(f["geometry"]))
                continue
            r = dict(name=p["FIELDNAME"].strip(), setting=where, type=p["FIELDTYPE"], shape=shape(f["geometry"]))
            if where == "offshore":
                r.update(status=p["STATUS"], stage=STAGE[p["STATUS"]], discovered=month(p["DISC_DATE"]),
                         well=re.sub(r"\s*-\s*", "-", (p["DISC_WELL"] or "").strip()) or None,
                         first=month(p["PROD_DATE"]), operator=(p["CURR_OPER"] or "").strip() or None)
            out[k] = r
    return out


def add(a, b):
    return b if a is None else a if b is None else a + b


def production(cache):
    units = collections.defaultdict(dict)
    for r in json.loads((cache / "pprs.json").read_text(encoding="utf8")):
        if "COAL" in r["FIELDNAME"].upper() or "VENT" in r["FIELDNAME"].upper().split():
            continue
        m = r["PERIODYRMN"]
        months = units[key(r["FIELDNAME"])]
        months[f"{m[:4]}-{m[4:]}"] = [add(a, r[c]) for a, c in zip(months.get(f"{m[:4]}-{m[4:]}", [None] * 4), FLOWS)]
    through = max(m for months in units.values() for m in months)
    return units, through


def output(months, through):
    """Yearly sums, the last months, and the last month in which anything was produced."""
    # The first month with a volume: NSTA fills earlier ones with zeros for some units.
    live = [m for m, v in months.items() if any(v)]
    if not live:
        return {}
    first, last = min(live), max(live)
    years = {}
    for m in sorted(m for m in months if first <= m <= last):
        y = years.setdefault(int(m[:4]), [0, None, None, None, None])
        y[0] += 1
        y[1:] = [add(a, b) for a, b in zip(y[1:], months[m])]
    clean = lambda v: None if v is None else round(v, 1) if v % 1 else int(v)
    since = int(through[:4]) * 12 + int(through[5:]) - RECENT
    near = [[m, *map(clean, months[m])] for m in sorted(months) if first <= m <= last and int(m[:4]) * 12 + int(m[5:]) > since]
    return dict(first_output=first, last_output=last, annual=[[y, v[0], *map(clean, v[1:])] for y, v in years.items()],
                **(dict(monthly=near) if near else {}))


def away(outline, lon, lat):
    p = Point(lon, lat)
    q = nearest_points(outline, p)[0]
    return math.hypot((q.x - p.x) * math.cos(math.radians(p.y)), q.y - p.y) * 111.2


def differences(f, months):
    """GEM's own m³ and thousand m³ rows against the same year of PPRS."""
    same, diff = 0, []
    column = {"oil": 0, "gas condensate": 1, "associated gas": 2, "dry gas": 3}
    for m in f["metrics"]:
        what = m["basis"].split(" / ")[0]
        if m["kind"] != "production" or what not in column or m["unit"] not in ("m³/y", "thousand m³/y"):
            continue
        got = [v[column[what]] for k, v in months.items() if k.startswith(str(m["year"]))]
        total = sum(v or 0 for v in got)
        if abs(total - m["value"]) <= max(1, abs(total) * 0.001):
            same += 1
        else:
            diff.append([what, m["year"], m["value"], round(total, 1)])
    return same, diff


def build(cache):
    reg, granted = register(cache), consents(cache)
    units, through = production(cache)
    sites = [f for f in json.loads(GEM.read_text(encoding="utf8")) if f["facility_type"] == "oil_gas_field"]
    names = {key(f["name"]) for f in sites}
    if REVIEWED.keys() - names or {r for r, _, _ in REVIEWED.values() if r} - reg.keys() or {u for _, u, _ in REVIEWED.values() if u} - units.keys():
        raise ValueError("REVIEWED names a record that is gone")
    year = int(through[:4]) * 12 + int(through[5:]) - 12
    active = lambda o: bool(o.get("last_output")) and int(o["last_output"][:4]) * 12 + int(o["last_output"][5:]) > year
    out, used, unmatched = {}, set(COVERED), []

    def record(k, unit):
        r = {a: b for a, b in reg.get(k, {}).items() if a != "shape" and b is not None}
        r.update({a: b for a, b in granted.get(k, {}).items() if b})
        made = output(units[unit], through) if unit in units else {}
        r.update(made)
        # The onshore register has no status. A field that produced within the year is called producing, and says why.
        if "stage" not in r:
            r.update(stage="operating" if active(made) else "ended", stage_from="output") if made else None
        return r
    for f in sites:
        n = key(f["name"])
        k, unit, how = REVIEWED.get(n, (n, n, "name"))
        if k not in reg and unit not in units:
            unmatched.append(f)
            continue
        used |= {k, unit}
        r = record(k, unit) if k else record(unit, unit)
        r["how"] = how
        d = f["detail"]
        raw = d.get("location_raw") or f["location"]
        if k in reg and raw["lon"] is not None and how != "part":
            r["km"] = round(away(reg[k]["shape"], raw["lon"], raw["lat"]), 1)
        r["same"], r["diff"] = differences(f, units[unit]) if unit in units else (0, [])
        gem_stage = GEM_STAGE.get(f["status"], "ended")
        # A phase or a share has its own life; the field's status and dates are not its own.
        if how == "part":
            for a in ("status", "stage", "discovered", "well", "first", "consents"):
                r.pop(a, None)
            if "last_output" in r:
                r.update(stage="operating" if active(r) else "ended", stage_from="output")
        if r.get("stage") and r["stage"] != gem_stage:
            r["gem_stage"] = gem_stage
        for field, mine, theirs in (("discovery_diff", r.get("discovered"), d.get("discovery_year")), ("start_diff", r.get("first"), d.get("start_year"))):
            if mine and theirs and int(mine[:4]) != theirs:
                r[field] = [theirs, int(mine[:4])]
        out[f["id"]] = r
    extra = {}
    for k in sorted(reg.keys() - used):
        r = record(k, k)
        if "stage" not in r:
            continue  # an onshore outline with neither status nor output
        p = reg[k]["shape"].representative_point()
        extra["nsta:" + re.sub(r"[^a-z0-9]+", "-", k.lower()).strip("-")] = dict(r, pos=[round(p.x, 5), round(p.y, 5)])
        used.add(k)
    if len({tuple(e["pos"]) for e in extra.values()}) != len(extra):
        raise ValueError("two extra fields share a point")
    receipt = lambda p: hashlib.sha256((cache / p).read_bytes()).hexdigest()
    doc = dict(version=2, page=PAGE, licence="NSTA Open User Licence", output_through=through,
               consents_url=(cache / "consents.url").read_text(encoding="utf8"),
               columns=["oil m3", "condensate m3", "associated gas thousand Sm3", "dry gas thousand Sm3"],
               receipts={p: receipt(p) for p in ("offshore.json", "onshore.json", "pprs.json", "consents.xlsx")},
               fields=out, extra=extra)
    return doc, sites, unmatched, sorted(units.keys() - used), sorted(reg.keys() - used)


WORD = {"operating": "생산 중", "ended": "중단 · 해체", "development": "개발 중", "discovered": "발견"}


def report(doc, sites, unmatched, loose, silent):
    by = {f["id"]: f for f in sites}
    short = lambda f: re.sub(r" (Oil and Gas|Oil|Gas) Field| \(United Kingdom\)", "", f["name"]).strip()
    F = doc["fields"]
    pick = lambda test: sorted((k for k, r in F.items() if test(r)), key=lambda k: short(by[k]))
    placed = [r["km"] for r in F.values() if "km" in r]
    judged = [r for r in F.values() if r.get("stage")]
    found = [r for k, r in F.items() if r.get("discovered") and by[k]["detail"].get("discovery_year")]
    began = [r for k, r in F.items() if r.get("first") and by[k]["detail"].get("start_year")]
    same, wrong = sum(r["same"] for r in F.values()), [(k, d) for k, r in F.items() for d in r["diff"]]
    count = collections.Counter(e["stage"] for e in doc["extra"].values())
    L = ["# 영국 유·가스전: NSTA 원본 대조", "",
         f"`uk_nsta.py`가 만든다. NSTA 유전 등록부(경계, 상태, 연도), 월별 생산량({doc['output_through']}까지), 개발 승인 목록을 "
         "Global Energy Monitor(GEM) 자료와 비교했다. 이름으로만 연결했고 거리는 쓰지 않았다.", "",
         "|항목|비교|같음|다름|", "|---|---:|---:|---:|",
         f"|위치(등록 경계 안이거나 1 km 안)|{len(placed)}|{sum(k <= 1 for k in placed)}|{sum(k > 1 for k in placed)}|",
         f"|단계|{len(judged)}|{sum('gem_stage' not in r for r in judged)}|{sum('gem_stage' in r for r in judged)}|",
         f"|발견 연도|{len(found)}|{sum('discovery_diff' not in r for r in found)}|{sum('discovery_diff' in r for r in found)}|",
         f"|생산 개시 연도|{len(began)}|{sum('start_diff' not in r for r in began)}|{sum('start_diff' in r for r in began)}|",
         f"|연간 생산량|{same + len(wrong)}|{same}|{len(wrong)}|", "",
         f"- GEM {len(sites)}곳 중 {len(F)}곳을 연결했다. 나머지 {len(unmatched)}곳은 NSTA 등록부와 생산 자료에 이름이 없다. 대부분 개발되지 않은 발견지다.",
         f"- NSTA에만 있는 곳은 {len(doc['extra'])}곳이다(" + ", ".join(f"{WORD[s]} {n}" for s, n in count.most_common()) + ").",
         "- 육상 등록부에는 상태와 연도가 없다. 최근 12개월 안에 생산했으면 생산 중으로 적고 그렇게 판단했다고 표시한다.",
         "- GEM의 매장량은 NSTA가 유전별로 공개하지 않아 비교하지 않았다. 단위가 m³가 아닌 GEM 생산량도 비교하지 않았다.", "",
         "## 위치가 1 km 넘게 벗어난 곳 (GEM 원래 좌표)", "", "|유·가스전|거리|처리|", "|---|---:|---|"]
    L += [f"|{short(by[k])}|{F[k]['km']} km|{'시추공 위치로 바로잡음' if by[k]['detail'].get('location_raw') else '그대로 둠'}|" for k in sorted(pick(lambda r: r.get("km", 0) > 1), key=lambda k: -F[k]["km"])]
    L += ["", "NSTA 등록부에 없어 여기 나오지 않는 Isabella, Murlach, Leverett, Cheviot은 시추공 등록부와 블록으로 확인했다(`site_fixes.py`).", "",
          "## 단계가 다른 곳", "", "|유·가스전|GEM|NSTA|마지막 생산|", "|---|---|---|---|"]
    L += [f"|{short(by[k])}|{WORD[F[k]['gem_stage']]}|{WORD[F[k]['stage']]}{' (생산량 기준)' if F[k].get('stage_from') else ''}|{F[k].get('last_output', '')}|" for k in pick(lambda r: "gem_stage" in r)]
    L += ["", "## 연도가 다른 곳", "", "|유·가스전|항목|GEM|NSTA|", "|---|---|---:|---:|"]
    L += [f"|{short(by[k])}|{t}|{F[k][a][0]}|{F[k][a][1]}|" for a, t in (("discovery_diff", "발견"), ("start_diff", "생산 개시")) for k in pick(lambda r: a in r)]
    L += ["", "## 연간 생산량이 다른 값", "", "|유·가스전|항목|연도|GEM|NSTA|", "|---|---|---:|---:|---:|"]
    L += [f"|{short(by[k])}|{d[0]}|{d[1]}|{d[2]:,}|{d[3]:,}|" for k, d in sorted(wrong, key=lambda x: short(by[x[0]]))]
    L += ["", "## 연결하지 못한 곳", "", ", ".join(sorted(short(f) for f in unmatched)), "",
          "## 지도에 넣지 못한 NSTA 기록", "", "경계가 없는 생산 단위: " + ", ".join(loose), "",
          "상태와 생산 기록이 모두 없는 육상 유전: " + (", ".join(silent) or "없음"), ""]
    return "\n".join(L)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("cache", type=Path)
    p.add_argument("--refresh", action="store_true")
    a = p.parse_args()
    a.cache.mkdir(parents=True, exist_ok=True)
    if a.refresh:
        refresh(a.cache)
    made = build(a.cache)
    OUT.write_text(json.dumps(made[0], ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf8")
    DIFF.write_text(report(*made), encoding="utf8")
    print(len(made[0]["fields"]), "joined,", len(made[2]), "not joined,", len(made[0]["extra"]), "only at NSTA")
