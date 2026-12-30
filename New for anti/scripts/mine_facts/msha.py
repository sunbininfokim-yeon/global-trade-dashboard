"""US mines: operator, controller and coal output from the Mine Safety and Health Administration's open data.

Works of the US government, public domain. A mine is matched only when its name is the same and the two
coordinates are within MAX_KM; two candidates mean no match. Nothing is guessed.

    python msha.py            # needs arlweb.msha.gov
"""
import csv
import io
import math
import re
import sys
import urllib.request
import zipfile
from datetime import date

import store

BASE = "https://arlweb.msha.gov/OpenGovernmentData/DataSets/"
PAGE = "https://arlweb.msha.gov/OpenGovernmentData/OGIMSHA.asp"
MAX_KM = 15
YEARS = 5
DROP = re.compile(r"\b(?:coal|mine|mines|mining|surface|underground|deep|complex|no|number|the|gold|copper|silver|project|operations?)\b")
STATUS_KO = {"Active": "가동", "Abandoned": "폐광", "Abandoned and Sealed": "폐광", "Temporarily Idled": "일시 중단", "NonProducing": "생산 안 함", "Intermittent": "간헐 가동", "New Mine": "신규"}


def core(name):
    s = re.sub(r"\([^)]*\)", " ", name.lower()).replace("#", " ")
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return " ".join(DROP.sub(" ", s).split())


def km(a, b):
    la, lo, ma, mo = map(math.radians, (*a, *b))
    h = math.sin((ma - la) / 2) ** 2 + math.cos(la) * math.cos(ma) * math.sin((mo - lo) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


def table(name):
    req = urllib.request.Request(BASE + name + ".zip", headers={"User-Agent": "Mozilla/5.0 (compatible; Chokemonitor/1.0; public-reference-collector)"})
    with urllib.request.urlopen(req, timeout=180) as r:
        z = zipfile.ZipFile(io.BytesIO(r.read()))
    with z.open(z.namelist()[0]) as f:
        yield from csv.DictReader(io.TextIOWrapper(f, "latin-1", newline=""), delimiter="|")


def place(row):
    try:
        lat, lon = float(row["LATITUDE"]), float(row["LONGITUDE"])
    except (KeyError, TypeError, ValueError):
        return None
    return (lat, -abs(lon)) if lat else None


def match(sites, mines):
    """facility id -> MSHA row. Same name core, near enough, and only one such mine both ways."""
    names = {}
    for m in mines:
        p, c = place(m), core(m["CURRENT_MINE_NAME"])
        if p and c:
            names.setdefault(c, []).append((p, m))
    out, used = {}, {}
    for f in sites:
        loc = f.get("location") or {}
        if loc.get("lat") is None:
            continue
        coal = f["facility_type"] == "coal_mine"
        near = [m for p, m in names.get(core(f["name"]), []) if (m.get("COAL_METAL_IND") == "C") == coal and km((loc["lat"], loc["lon"]), p) <= MAX_KM]
        if len(near) == 1:
            out[f["id"]] = near[0]
            used.setdefault(near[0]["MINE_ID"], []).append(f["id"])
    for ids in used.values():
        if len(ids) > 1:
            for i in ids:
                del out[i]
    return out


def output(rows, wanted):
    """MSHA mine id -> {year: short tons}, all parts of the mine added up."""
    out, year_col, tons_col = {}, None, None
    for r in rows:
        if year_col is None:
            year_col = next((c for c in r if c and re.search(r"YEAR|_YR|^YR", c)), None)
            tons_col = next((c for c in r if c and "COAL_PROD" in c), None)
            if not year_col or not tons_col or "MINE_ID" not in r:
                raise SystemExit(f"MinesProdYearly changed its columns: {list(r)}")
        if r["MINE_ID"] in wanted:
            try:
                year, tons = int(r[year_col]), float(r[tons_col] or 0)
            except ValueError:
                continue
            out.setdefault(r["MINE_ID"], {}).setdefault(year, 0)
            out[r["MINE_ID"]][year] += tons
    return out


def record(row, tons, today):
    source = dict(title="Mines Data Set · Address/Employment Data Set", publisher="미국 광산안전보건청(MSHA)", url=PAGE, date=today.isoformat()[:7])
    controller, operator = row.get("CURRENT_CONTROLLER_NAME", "").strip(), row.get("CURRENT_OPERATOR_NAME", "").strip()
    status = STATUS_KO.get(row.get("CURRENT_MINE_STATUS", "").strip(), row.get("CURRENT_MINE_STATUS", "").strip())
    rec = dict(basis="msha", msha_id=row["MINE_ID"])
    if controller or operator:
        gone = " 문을 닫은 광산이라 마지막으로 신고한 회사이며 현재 소유주가 아닐 수 있음." if status == "폐광" else ""
        rec.update(owners=[[controller or operator, None]], operator=operator or None, owners_as_of=today.isoformat()[:7], owners_source=source,
                   owners_note=f"MSHA에 신고된 지배회사(controller). 지분율은 신고 항목에 없음. MSHA 상태: {status}." + gone)
    last = max((y for y, t in (tons or {}).items() if t > 0), default=None)
    if last and last >= store.RECENT:
        rec["production"] = [dict(commodity="coal", value=round(t), unit="short tons", year=y, reporting_period=None, scope="mine", source=source,
                                  basis="광산이 MSHA에 신고한 연간 석탄 생산량") for y, t in sorted(tons.items(), reverse=True) if t > 0 and y > last - YEARS and y < today.year]
    return rec


def merge(old, new, today):
    out = {**old, **new}
    checked = dict(old.get("checked") or {})
    for k in ("owners", "production"):
        if new.get(k):
            checked[k] = dict(state="found", date=today.isoformat())
    out["checked"] = checked
    return out


def main():
    today = date.today()
    sites = [f for f in store.facilities() if f["country_iso3"] == "USA" and f["facility_type"] in store.MINES]
    hit = match(sites, list(table("Mines")))
    wanted = {r["MINE_ID"] for r in hit.values()}
    tons = output(table("MinesProdYearly"), wanted)
    records = store.found()
    has_owner = {f["id"] for f in sites if f.get("owners") or f.get("operator")}
    for i, row in hit.items():
        new = record(row, tons.get(row["MINE_ID"]), today)
        if i in has_owner:
            new = {k: v for k, v in new.items() if not k.startswith("owners") and k != "operator"}
        if new.get("owners") or new.get("production"):
            records[i] = merge(records.get(i, {}), new, today)
    index = store.save(records, {f["id"]: f["country_iso3"] for f in store.facilities()})
    print("US mines", len(sites), "matched", len(hit), "with output", sum(bool(records.get(i, {}).get("production")) for i in hit), index["totals"])
    if len(hit) < 200:
        sys.exit("too few matches: the file layout may have changed")


if __name__ == "__main__":
    main()
