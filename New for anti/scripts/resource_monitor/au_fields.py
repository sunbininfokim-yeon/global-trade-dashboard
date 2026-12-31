"""Australian oil and gas fields from state and Commonwealth registers, compared with Global Energy Monitor.

    python3 -B scripts/resource_monitor/au_fields.py <cache folder outside the repository> [--refresh]

Each state keeps its own books, so each record names its agency and date. Nothing is summed across states.
  Queensland          half-yearly production by field and permit, reserves at 31 December 2025, and boreholes.
                      Splits conventional output from coal seam gas. No field outlines: a field is placed on the
                      borehole called exactly "<field> 1", or not at all.
  Western Australia   field register with point, status and discovery (DMIRS-089), offshore Commonwealth fields
                      included. The published extract is dated 2019-04-11, so its status is history, not news.
  Commonwealth        NOPIMS wells. Confirms the discovery year and that a field lies in Australian waters. The list
                      carries no coordinates.
Victoria, South Australia and the Northern Territory have no field file this environment can read.
A field joins by name or by a reviewed spelling, never by distance.
"""
import argparse
import collections
import datetime
import hashlib
import json
import math
import re
import subprocess
import urllib.parse
from pathlib import Path

import openpyxl

APP = Path(__file__).resolve().parents[2]
GEM = APP / "public/data/resource_monitor/countries/AUS.json"
OUT = APP / "public/data/au_fields_official.json"
DIFF = Path(__file__).with_name("review") / "au_fields_diff.md"
QLD = "https://www.data.qld.gov.au/dataset/petroleum-gas-production-and-reserve-statistics"
QLD_API = "https://www.data.qld.gov.au/api/3/action/package_show?id=petroleum-gas-production-and-reserve-statistics"
BORES = "https://spatial-gis.information.qld.gov.au/arcgis/rest/services/GeoscientificInformation/Boreholes/MapServer/8/query?"
WA = "https://public-services.slip.wa.gov.au/public/rest/services/SLIP_Public_Services/Industry_and_Mining/MapServer/38/query?"
WA_PAGE = "https://catalogue.data.wa.gov.au/dataset/oil-and-gas-fields-dmirs-089"
WELLS = "https://data.neats.nopta.gov.au/public/nopims/well/PublicNopimsWells"
WELLS_PAGE = "https://public.neats.nopta.gov.au/"
STEP = 2000
WA_STAGE = {"Producing": "operating", "Shut in": "ended", "Depleted": "ended", "Undeveloped": "discovered"}
WA_KO = {"Producing": "생산 중", "Shut in": "생산 중단", "Depleted": "고갈", "Undeveloped": "미개발"}
GEM_STAGE = {"operating": "operating", "development": "development", "discovered": "discovered"}
# Commonwealth fields whose discovery well is not "<field> 1". GEM name after key() -> NOPIMS well.
WELL = {"CASINO HENRY NETHERBY": "Casino 1"}


def key(name):
    s = re.sub(r" \((Queensland|Western Australia|Victoria|Northern Territory|South Australia|New South Wales)[^)]*\)|\(PCA ?\d+\)", "", name)
    s = re.sub(r"\b(Oil and Gas|Oil|Gas and Condensate|Gas|Coal Seam Gas)\s+(Field|Project)\b", "", s)
    return re.sub(r"[^A-Z0-9]+", " ", s.upper()).strip()


def curl(url, path):
    subprocess.run(["curl", "-fsSL", "--compressed", "--max-time", "100", "--retry", "3", "--proto", "=https",
                    "--proto-redir", "=https", url, "-o", str(path)], check=True)


def refresh(cache, wanted):
    curl(QLD_API, cache / "qld.json")
    files = json.loads((cache / "qld.json").read_text(encoding="utf8"))["result"]["resources"]
    for name, pattern in dict(production=r"publication_pg_production", reserves=r"publication_pg_reserves_20\d\d").items():
        urls = [r["url"] for r in files if re.search(pattern, r["url"])]
        if len(urls) != 1:
            raise ValueError(("Queensland file", name, urls))
        curl(urls[0], cache / (name + ".xlsx"))
    curl(WA + urllib.parse.urlencode(dict(where="1=1", outFields="*", outSR=4326, f="geojson")), cache / "wa.json")
    # Only the boreholes a field could be named after.
    bores, at = [], 0
    while True:
        q = dict(where="bore_name LIKE '% 1'", outFields="bore_name,latitude,longitude,rig_release_date,borehole_pid", returnGeometry="false",
                 orderByFields="objectid", resultOffset=at, resultRecordCount=STEP, f="json")
        curl(BORES + urllib.parse.urlencode(q), cache / "page.json")
        d = json.loads((cache / "page.json").read_text(encoding="utf8"))
        bores += [f["attributes"] for f in d["features"]]
        if len(d["features"]) < STEP and not d.get("exceededTransferLimit"):
            break
        at += len(d["features"])
    (cache / "bores.json").write_text(json.dumps(bores), encoding="utf8")
    wells = {}
    for i in range(0, len(wanted), 12):
        test = " or ".join("Well eq '%s'" % w.replace("'", "''") for w in wanted[i:i + 12])
        curl(WELLS + "?" + urllib.parse.urlencode({"$filter": test, "$top": 200}), cache / "page.json")
        for w in json.loads((cache / "page.json").read_text(encoding="utf8"))["value"]:
            old = wells.get(w["Well"])
            if not old or (w["Kick_Off_Date"] or "9") < (old["Kick_Off_Date"] or "9"):
                wells[w["Well"]] = {k: w[k] for k in ("Well", "Kick_Off_Date", "Offshore", "State", "Jurisdiction", "Title")}
    (cache / "nopims.json").write_text(json.dumps(wells), encoding="utf8")
    (cache / "page.json").unlink()


def add(a, b):
    return b if a is None else a if b is None else a + b


def number(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def queensland(cache):
    """field -> kinds, half-years and permits. The older sheet repeats rows; an exact repeat is counted once."""
    book = openpyxl.load_workbook(cache / "production.xlsx", read_only=True, data_only=True)
    out = collections.defaultdict(lambda: dict(kinds=collections.Counter(), checked=collections.Counter(), halves={}, permits=set()))
    seen, repeats, through = set(), 0, ""
    for sheet in ("pg_prod_v4.9.3", "pg_prod_cleaned"):
        rows = book[sheet].iter_rows(values_only=True, max_col=25)
        head = [str(h) for h in next(rows)]
        col = {h: i for i, h in enumerate(head)}
        for r in rows:
            if not isinstance(r[0], datetime.datetime):
                continue
            if r in seen:
                repeats += 1
                continue
            seen.add(r)
            name = (r[col["field_name_prod_corr"]] if "field_name_prod_corr" in col else None) or r[col["field_name"]]
            if not name:
                continue
            f = out[key(str(name))]
            what = str(r[col["production_type"]] or "").upper()
            got = [number(r[col[c]]) for c in ("oil_cum_volume_mmbbl", "condensate_cum_volume_mmbbl", "gas_cum_volume_mm3")]
            coal = "SEAM" in what
            f["kinds" if sheet == "pg_prod_v4.9.3" else "checked"]["unconventional" if coal else "conventional"] += 1
            values = [got[0], got[1], None if coal else got[2], got[2] if coal else None]
            half = (r[0].year, 1 if r[0].month <= 6 else 2)
            f["halves"][half] = [add(a, b) for a, b in zip(f["halves"].get(half, [None] * 4), values)]
            f["permits"].add(str(r[col["permit_number"]]).strip())
            through = max(through, f"{half[0]}-{half[1] * 6:02d}")
    book.close()
    return out, through, repeats


UNITS = {"PETAJOULES (PJ)": "PJ", "MILLION BBLS OIL EQUIV. (MMBOE)": "백만 boe", "KILOTONNES (KT)": "천 톤", "MILLION BARRELS (MMBBL)": "백만 배럴"}
GOODS = {"GAS": "가스", "OIL": "원유", "CONDENSATE": "콘덴세이트", "LPG": "LPG", "COAL SEAM GAS": "탄층가스"}


def reserves(cache):
    book = openpyxl.load_workbook(cache / "reserves.xlsx", read_only=True, data_only=True)
    rows = book["Data"].iter_rows(values_only=True)
    col = {str(h): i for i, h in enumerate(next(rows))}
    out = collections.defaultdict(dict)
    for r in rows:
        if not r[0]:
            continue
        product, unit = str(r[col["product_type"]]).upper(), str(r[col["sales_unit"]]).upper()
        k = (GOODS.get(product, product.title()), UNITS.get(unit, unit))
        got = [number(r[col[c]]) for c in ("1p_total", "2p_total", "3p_total", "2c_total")]
        field = out[key(str(r[col["field_name_rese_corr"]] or r[col["field_name"]]))]
        field[k] = [add(a, b) for a, b in zip(field.get(k, [None] * 4), got)]
    book.close()
    return {f: {k: v for k, v in rows.items() if any(v)} for f, rows in out.items()}


def tidy(v):
    return None if v is None else round(v, 4)


def output(halves):
    live = [h for h, v in halves.items() if any(v)]
    if not live:
        return {}
    first, last = min(live), max(live)
    years = {}
    for h in sorted(h for h in halves if first <= h <= last):
        y = years.setdefault(h[0], [0, None, None, None, None])
        y[0] += 6
        y[1:] = [add(a, b) for a, b in zip(y[1:], halves[h])]
    end = lambda h: f"{h[0]}-{h[1] * 6:02d}"
    return dict(first_output=end(first), last_output=end(last), annual=[[y, v[0], *map(tidy, v[1:])] for y, v in years.items()])


def western(cache):
    d = json.loads((cache / "wa.json").read_text(encoding="utf8"))
    if d.get("exceededTransferLimit") or d.get("properties", {}).get("exceededTransferLimit"):
        raise ValueError("Western Australia page cut short")
    out, dates = {}, set()
    for f in d["features"]:
        p = f["properties"]
        k = key(p["field_name"])
        if k in out:
            raise ValueError(("two register entries", k))
        ms = p["discovery_date"]
        found = (datetime.datetime(1970, 1, 1) + datetime.timedelta(milliseconds=ms)).year if ms is not None else None
        # 1899 and 1900 are the empty date of the source system.
        out[k] = dict(name=p["field_name"].strip(), status=p["current_status"], discovered=str(found) if found and found > 1901 else None,
                      well=(p["discovery_well"] or "").strip() or None, pos=[round(p["longitude"], 5), round(p["latitude"], 5)], oil=p["field_type"])
        dates.add((datetime.datetime(1970, 1, 1) + datetime.timedelta(milliseconds=p["extract_date"])).date().isoformat())
    if len(dates) != 1:
        raise ValueError(("extract dates", dates))
    return out, dates.pop()


def km(a, b):
    return math.hypot((a[0] - b[0]) * math.cos(math.radians(a[1])), a[1] - b[1]) * 111.2


def differences(f, halves):
    """GEM's own yearly rows in the state's units, against both halves of the same year."""
    same, diff = 0, []
    for m in f["metrics"]:
        what = {("oil / production", "million bbl/y"): 0, ("gas / production", "million m³/y"): 2}.get((m["basis"], m["unit"]))
        if m["kind"] != "production" or what is None:
            continue
        rows = [halves.get((m["year"], h)) for h in (1, 2)]
        if not all(rows):
            continue
        total = sum(sum(r[i] or 0 for i in ((0,) if what == 0 else (2, 3))) for r in rows)
        if abs(total - m["value"]) <= max(0.006, abs(total) * 0.005):
            same += 1
        else:
            diff.append(["oil" if what == 0 else "gas", m["year"], m["value"], round(total, 4)])
    return same, diff


def build(cache):
    made, through, repeats = queensland(cache)
    booked = reserves(cache)
    wa, wa_date = western(cache)
    wells = json.loads((cache / "nopims.json").read_text(encoding="utf8"))
    bores = {}
    for b in json.loads((cache / "bores.json").read_text(encoding="utf8")):
        bores.setdefault(re.sub(r"[^A-Z0-9]+", " ", b["bore_name"].upper()).strip(), []).append(b)
    sites = [f for f in json.loads(GEM.read_text(encoding="utf8")) if f["facility_type"] == "oil_gas_field"]
    recent = int(through[:4]) - 1

    def bore(k):
        """The borehole named after the field, when there is exactly one."""
        hits = bores.get(k + " 1", [])
        if len(hits) != 1 or not hits[0]["latitude"]:
            return None
        b = hits[0]
        return dict(name=b["bore_name"], id=b["borehole_pid"], pos=[round(float(b["longitude"]), 5), round(float(b["latitude"]), 5)])

    def in_queensland(k):
        q = made[k]
        # The department standardised the type for 2025; the older sheet is as each company typed it.
        kinds = q["checked"] or q["kinds"]
        kind = kinds.most_common(1)[0][0]
        r = dict(name=k.title(), agency="퀸즐랜드 정부", setting="onshore", kind=kind, url=QLD, **output(q["halves"]))
        if len(kinds) > 1:
            r["notes"] = ["퀸즐랜드 정부 자료에 전통형과 탄층가스 생산이 함께 있습니다."]
        elif len(q["kinds"] + q["checked"]) > 1:
            r["notes"] = ["예전 보고에는 전통형과 탄층가스가 섞여 적혀 있어, 정부가 정리한 최근 자료의 유형을 썼습니다."]
        # Many holders' reports after 2023 are not in the file yet, so a missing half-year says nothing. Only a
        # report within the last year decides: something produced, or a row that says nothing was.
        last = max(q["halves"])
        r["last_report"] = f"{last[0]}-{last[1] * 6:02d}"
        now = [v for h, v in q["halves"].items() if h[0] >= recent + 1]
        if now:
            if any(any(v) for v in now):
                r.update(stage="operating", stage_from="output")
            elif "last_output" in r:  # zeros alone, from a field that never produced, are not an ending
                r.update(stage="ended", stage_from="output")
        else:
            r.setdefault("notes", []).append(f"퀸즐랜드 정부 자료의 마지막 보고가 {last[0]}년이라 지금 생산하는지 알 수 없습니다. 그 뒤 보고가 아직 공개되지 않았을 수 있습니다.")
        r["facts"] = [["광구", ", ".join(sorted(q["permits"])[:8])]]
        rows = [[p, u, *map(tidy, v)] for (p, u), v in sorted(booked.get(k, {}).items())]
        if rows:
            r["tables"] = [dict(title="매장량 · 2025.12.31 기준(퀸즐랜드 정부)", head=["", "단위", "1P", "2P", "3P", "2C"], rows=rows,
                                note="1P는 확인, 2P는 확인+추정, 3P는 가능까지 더한 매장량입니다. 2C는 조건부 자원량이며 매장량이 아닙니다.")]
        return r

    def in_west(k):
        w = wa[k]
        return {a: b for a, b in dict(name=w["name"], agency="서호주 정부", status=w["status"], as_of=wa_date, discovered=w["discovered"],
                                      well=w["well"], url=WA_PAGE).items() if b}
    out, used, unmatched = {}, set(), []
    for f in sites:
        k, d, state = key(f["name"]), f["detail"], f["detail"].get("subnational")
        if state == "Queensland" and k in made:
            r = in_queensland(k)
            r["same"], r["diff"] = differences(f, made[k]["halves"])
            b = bore(k)
            if b:
                r["bore"] = b
                if f["location"]["lon"] is None:
                    r["pos"] = b["pos"]
                else:
                    r["km"] = round(km(b["pos"], (f["location"]["lon"], f["location"]["lat"])), 1)
            if d.get("production_type") and d["production_type"] != r["kind"]:
                r["gem_kind"] = d["production_type"]
            if r.get("stage") and r["stage"] != GEM_STAGE.get(f["status"], "ended") and f["status"] != "unknown":
                r["gem_stage"] = GEM_STAGE.get(f["status"], "ended")
        elif state == "Western Australia" and k in wa:
            r = in_west(k)
            r.update(same=0, diff=[])
            if f["location"]["lon"] is not None:
                r["km"] = round(km(wa[k]["pos"], (f["location"]["lon"], f["location"]["lat"])), 1)
            # The register is older than GEM's release, so it speaks for the stage only where GEM does not.
            if f["status"] == "unknown":
                r["stage"] = WA_STAGE[r["status"]]
            r["facts"] = [["2019년 4월 상태", WA_KO[r["status"]]]]
        else:
            w = wells.get(WELL.get(k, k.title() + " 1"))
            if not w or w["Offshore"] != "Yes" or state == "Queensland":
                unmatched.append(f)
                continue
            r = dict(name=w["Well"], agency="호주 연방(NOPIMS)", discovered=(w["Kick_Off_Date"] or "")[:4] or None, well=w["Well"], url=WELLS_PAGE,
                     same=0, diff=[], facts=[["시추 당시 광구", w["Title"] or "미기재"], ["관할", "호주 연방 해역" if w["Jurisdiction"] == "Commonwealth" else w["Jurisdiction"]]])
            r = {a: b for a, b in r.items() if b is not None}
        r["how"] = "name"
        used.add(k)
        # NOPIMS dates the start of drilling, which can fall in the year before the find.
        slack = 1 if r["agency"].startswith("호주 연방") else 0
        if r.get("discovered") and d.get("discovery_year") and abs(int(r["discovered"][:4]) - d["discovery_year"]) > slack:
            r["discovery_diff"] = [d["discovery_year"], int(r["discovered"][:4])]
        out[f["id"]] = r
    extra = {}
    slug = lambda s: re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
    for k, w in wa.items():
        if k in used:
            continue
        r = in_west(k)
        r.update(stage=WA_STAGE[w["status"]], stage_from="register", pos=w["pos"], products=dict(O=["oil"], G=["gas"], OG=["oil", "gas"], GC=["gas", "condensate"], OGC=["oil", "gas", "condensate"])[w["oil"]],
                 setting="unknown", placed="서호주 등록부의 대표점")
        extra["wa:" + slug(k)] = r
    unplaced = []
    for k in sorted(made):
        if k in used or not any(any(v) for v in made[k]["halves"].values()):
            continue
        b = bore(k)
        if not b:
            unplaced.append(k)
            continue
        extra["qld:" + slug(k)] = dict({"stage": "unknown", **in_queensland(k)}, pos=b["pos"], placed=f"시추공 {b['name']} 위치", products=["oil", "gas"])
    receipt = lambda p: hashlib.sha256((cache / p).read_bytes()).hexdigest()
    doc = dict(version=2, page=QLD, output_through=through, wa_as_of=wa_date,
               columns=["oil million bbl", "condensate million bbl", "gas million m3", "coal seam gas million m3"],
               receipts={p: receipt(p) for p in ("production.xlsx", "reserves.xlsx", "wa.json", "bores.json", "nopims.json")}, fields=out, extra=extra)
    return doc, sites, unmatched, unplaced, repeats


def report(doc, sites, unmatched, unplaced, repeats):
    by, F = {f["id"]: f for f in sites}, doc["fields"]
    short = lambda f: re.sub(r" (Oil and Gas|Oil|Gas and Condensate|Gas) Field| \([^()]*Australia\)", "", f["name"]).strip()
    pick = lambda test: sorted((k for k, r in F.items() if test(r)), key=lambda k: short(by[k]))
    agency = collections.Counter(r["agency"] for r in F.values())
    west = [r["km"] for r in F.values() if "km" in r and r["agency"].startswith("서")]
    north = [r["km"] for r in F.values() if "km" in r and r["agency"].startswith("퀸")]
    found = [r for k, r in F.items() if r.get("discovered") and by[k]["detail"].get("discovery_year")]
    typed = [k for k, r in F.items() if r.get("kind")]
    said = [k for k in typed if by[k]["detail"].get("production_type")]
    same, wrong = sum(r["same"] for r in F.values()), [(k, d) for k, r in F.items() for d in r["diff"]]
    judged = [k for k, r in F.items() if r.get("stage_from") == "output" and by[k]["status"] != "unknown"]
    L = ["# 호주 유·가스전: 공식 자료 대조", "",
         "`au_fields.py`가 만든다. 호주는 주마다 자료의 뜻, 단위, 기준일이 달라 출처별로 따로 비교했다. 이름으로만 연결했고 거리는 쓰지 않았다.", "",
         f"- Global Energy Monitor {len(sites)}곳 중 {len(F)}곳을 연결했다: " + ", ".join(f"{a} {n}곳" for a, n in agency.most_common()) + f". {len(unmatched)}곳은 연결하지 못했다.", "",
         "|항목|비교|같음|다름|", "|---|---:|---:|---:|",
         f"|서호주 위치(1 km 안)|{len(west)}|{sum(k <= 1 for k in west)}|{sum(k > 1 for k in west)}|",
         f"|퀸즐랜드 위치(같은 이름 1번 시추공에서 20 km 안)|{len(north)}|{sum(k <= 20 for k in north)}|{sum(k > 20 for k in north)}|",
         f"|발견 연도|{len(found)}|{sum('discovery_diff' not in r for r in found)}|{sum('discovery_diff' in r for r in found)}|",
         f"|생산 유형(퀸즐랜드)|{len(said)}|{sum('gem_kind' not in F[k] for k in said)}|{sum('gem_kind' in F[k] for k in said)}|",
         f"|단계(퀸즐랜드 생산 기록)|{len(judged)}|{sum('gem_stage' not in F[k] for k in judged)}|{sum('gem_stage' in F[k] for k in judged)}|",
         f"|연간 생산량(퀸즐랜드)|{same + len(wrong)}|{same}|{len(wrong)}|", "",
         f"- 유형이 비어 있던 {sum(not by[k]['detail'].get('production_type') for k in typed)}곳은 퀸즐랜드 자료로 전통형 {sum(F[k]['kind'] == 'conventional' and not by[k]['detail'].get('production_type') for k in typed)}곳, 탄층가스 {sum(F[k]['kind'] == 'unconventional' and not by[k]['detail'].get('production_type') for k in typed)}곳으로 확인했다.",
         f"- 좌표가 없던 {sum('pos' in r for r in F.values())}곳은 유전 이름과 같은 1번 시추공의 좌표를 화면에 쓴다.",
         f"- 서호주 등록부는 {doc['wa_as_of']} 추출본이다. 그 뒤에 바뀐 단계를 모르므로 Global Energy Monitor의 단계가 비어 있을 때만 쓴다.",
         f"- 퀸즐랜드의 2014~2024년 자료는 회사가 낸 그대로이고 정부가 중복을 고치는 중이다. 모든 칸이 같은 줄 {repeats:,}개는 한 번만 셌다. 2025년은 정부가 정리한 자료다.",
         f"- 공식 자료에만 있는 {len(doc['extra'])}곳을 더했다(서호주 {sum(k.startswith('wa:') for k in doc['extra'])}, 퀸즐랜드 {sum(k.startswith('qld:') for k in doc['extra'])}). 퀸즐랜드의 {len(unplaced)}개 이름은 같은 이름의 시추공이 없거나 둘 이상이라 지도에 넣지 못했다.", "",
         "## 국가와 맞지 않는다고 표시됐던 5곳", "",
         "모두 오류가 아니었다. 호주 본토보다 인도네시아나 애슈모어 카르티에(호주령)에 가까워 그렇게 표시됐다.", "",
         "|유·가스전|확인|", "|---|---|", "|Ichthys, Laminaria East, Prelude|서호주 등록부의 좌표와 같다|", "|Crux|호주 배타적 경제수역 안에 있고, NOPIMS에 호주 연방 해역(광구 AC/P23)으로 나온다|",
         "|Barossa|호주 배타적 경제수역 안에 있고, NOPIMS에 호주 연방 해역으로 나온다|", "",
         "Laminaria East의 바닷물은 인도네시아 수역이지만 해저는 1972년 해저 경계에 따라 호주 관할이다.", "",
         "## 위치가 떨어진 곳", "", "|유·가스전|거리|", "|---|---:|"]
    L += [f"|{short(by[k])}|{F[k]['km']} km|" for k in sorted(pick(lambda r: r.get("km", 0) > (1 if r["agency"].startswith("서") else 20)), key=lambda k: -F[k]["km"])]
    L += ["", "퀸즐랜드의 거리는 유전 대표점이 아니라 시추공까지의 거리다. 넓은 탄층가스전에서는 멀어도 오류가 아닐 수 있다.", "", "## 발견 연도가 다른 곳", "", "|유·가스전|GEM|공식 자료|", "|---|---:|---:|"]
    L += [f"|{short(by[k])}|{F[k]['discovery_diff'][0]}|{F[k]['discovery_diff'][1]} ({F[k]['agency']})|" for k in pick(lambda r: "discovery_diff" in r)]
    L += ["", "퀸즐랜드의 2024년 이후 보고가 없는 곳은 판정하지 않았다.", "", "## 단계가 다른 곳", "", "|유·가스전|GEM|마지막 생산|", "|---|---|---|"]
    W = {"operating": "생산 중", "ended": "중단 · 해체", "development": "개발 중", "discovered": "발견"}
    L += [f"|{short(by[k])}|{W[F[k]['gem_stage']]}|{F[k].get('last_output', '')}|" for k in pick(lambda r: "gem_stage" in r)]
    L += ["", "## 생산 유형이 다른 곳", "", ", ".join(short(by[k]) for k in pick(lambda r: "gem_kind" in r)) or "없음", "",
          "## 연간 생산량이 다른 값", "", "|유·가스전|항목|연도|GEM|퀸즐랜드 정부|", "|---|---|---:|---:|---:|"]
    L += [f"|{short(by[k])}|{d[0]}|{d[1]}|{d[2]}|{d[3]}|" for k, d in sorted(wrong, key=lambda x: short(by[x[0]]))]
    L += ["", "단위는 원유 백만 배럴, 가스 백만 m³다.", "", "## 연결하지 못한 곳", "", ", ".join(sorted(f"{short(f)}({f['detail'].get('subnational')})" for f in unmatched)), ""]
    return "\n".join(L)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("cache", type=Path)
    p.add_argument("--refresh", action="store_true")
    a = p.parse_args()
    a.cache.mkdir(parents=True, exist_ok=True)
    if a.refresh:
        names = [key(f["name"]) for f in json.loads(GEM.read_text(encoding="utf8")) if f["facility_type"] == "oil_gas_field" and f["detail"].get("subnational") != "Queensland"]
        refresh(a.cache, sorted({WELL.get(n, n.title() + " 1") for n in names}))
    result = build(a.cache)
    OUT.write_text(json.dumps(result[0], ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf8")
    DIFF.write_text(report(*result), encoding="utf8")
    print(len(result[0]["fields"]), "joined,", len(result[2]), "not joined,", len(result[0]["extra"]), "only official")
