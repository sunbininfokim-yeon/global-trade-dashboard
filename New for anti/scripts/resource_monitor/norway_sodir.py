"""Join GEM's conventional Norwegian fields to the Norwegian Offshore Directorate's register.

    python3 -B norway_sodir.py <cache dir outside the repository> [--refresh] [--summary changes.md] [--dry-run]

Writes public/data/norway_fields_sodir.json and review/norway_sodir_diff.md. The CSVs stay in the
cache. GEM's own figures are never rewritten: the screen reads both and names the source of each.
Nothing is written when only the sync date moved. The well register is also compared with ccus_ep.json;
differences are listed for review and that file is left alone.
"""
import argparse
import csv
import io
import hashlib
import json
import math
import re
import subprocess
import tempfile
import zipfile
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from pyproj.transformer import TransformerGroup
from shapely import from_wkt

import site_fixes

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[1] / "public/data"
WELLS = DATA / "ccus_ep.json"
GEM = DATA / "resource_monitor/countries/NOR.json"
GEM_UK = GEM.with_name("GBR.json")
OUT = DATA / "norway_fields_sodir.json"
REPORT = HERE / "review/norway_sodir_diff.md"
BASE = "https://factpages.sodir.no/public?/Factpages/external/tableview/"
QUERY = "&rs:Command=Render&rc:Toolbar=false&rc:Parameters=f&IpAddress=not_used&CultureCode=en&rs:Format=CSV&Top100=false"
TABLES = ("field", "field_activity_status_hst", "field_pdo_hst", "field_reserves", "field_production_monthly",
          "field_description", "discovery", "discovery_reserves", "wellbore_exploration_all", "wellbore_co2_storage")
AREAS = "https://factpages.sodir.no/downloads/csv/fldArea.zip"  # field outlines, ED50
# Net saleable. The register's oil equivalent is the plain sum of the four.
FLOWS = ("prfPrdOilNetMillSm3", "prfPrdGasNetBillSm3", "prfPrdNGLNetMillSm3", "prfPrdCondensateNetMillSm3", "prfPrdOeNetMillSm3")
GOODS = {"oil": "Oil", "gas": "Gas", "NGL": "NGL", "condensate": "Condensate"}
MONTHS = 36
MOVED_KM = 50  # a single discovery this far from its own well is misplaced, not imprecise
TOLERANCE = 0.0055  # GEM publishes two decimals

# Names the register spells another way. Each needs evidence other than distance.
REVIEWED = {
    "gem-goget:L100000304506": ("field", "43457", "Sleipner Vest(노르웨이어)와 Sleipner West(영어)는 같은 이름"),
    "gem-goget:L100000313909": ("discovery", "35315268", "개발계획 기록에 ‘Lunde, 이전 이름 Shrek’으로 적혀 있음"),
    "gem-goget:L100000313908": ("discovery", "37086976", "시추공 34/4-15 S의 발견(Dugong). 34/4-15 A의 발견은 등록부가 여기에 포함"),
}
UNLINKED = {
    "gem-goget:L100000323335": ("등록부에는 Countach S2(7122/8-1 S)와 Countach S3(7122/8-2 S)가 따로 있어 하나로 정할 수 없음", ["42002464", "42002511"]),
}
# Discovery names that appear in a host field's plan records.
PLAN_NAMES = {"gem-goget:L100000313909": "Lunde, tidligere Shrek", "gem-goget:L100000304509": "Ærfugl", "gem-goget:L100000313902": "Dvalin Nord"}
# What the register's own field description adds to a bare status.
NOTES = {"gem-goget:L100000318203": ("Øst Frigg is redeveloped as part of Hugin", "해양청 설명에는 옛 생산이 1997년에 끝났고 지금은 Hugin의 일부로 다시 개발 중이라고 적혀 있습니다.")}
PRODUCTS = {"OIL": "oil", "GAS": "gas", "CONDENSATE": "condensate"}
WORDS = dict(zip("one two three four five six seven eight nine ten".split(), range(1, 11)))
STAGE = {"Producing": "operating", "Shut down": "ended", "Approved for production": "development"}
WELL_KO = dict(raw="상태", content="내용물", discovery="발견", start="착수일", end="완료일")
GEM_STAGE = {"discovered": "discovered", "development": "development", "operating": "operating"}


def norm(s):
    return " ".join(s.casefold().split())


def clean(s):
    s = re.sub(r" \(Norway\)$", "", s.strip())
    return re.sub(r" (Oil and Gas|Oil|Gas and Condensate|Gas) Field$", "", s)


def iso(s):
    return datetime.strptime(s, "%d.%m.%Y").date().isoformat() if s else None


def number(s):
    """The resource table prints a negative as '(0.03)'; the oil-equivalent column confirms the sign."""
    if not s.strip():
        return None
    return -float(s[1:-1]) if s.startswith("(") else float(s)


def wgs84():
    """The register is in ED50. Same operations as ccus_ep/areas.py: 23 north of 62 degrees, 24 south."""
    ops = {}
    for t in TransformerGroup(4230, 4326, always_xy=True).transformers:
        code = re.search(r"ED50 to WGS 84 \((23|24)\)", t.description)
        if code:
            ops[code.group(1)] = t
    return lambda x, y: [round(v, 5) for v in ops["23" if y >= 62 else "24"].transform(x, y, errcheck=True)]


def bare(name, well):
    """'35/2-1 (Peon)' -> 'peon'."""
    rest = name.removeprefix(well).strip()
    return norm(rest.removeprefix("(").removesuffix(")"))


def link(rows, fields, discoveries):
    """GEM id -> (kind, register id, how). Name or well number only; never distance."""
    by_field = {norm(r["fldName"]): r["fldNpdidField"] for r in fields.values()}
    full, well, short = defaultdict(set), defaultdict(set), defaultdict(set)
    for key, r in discoveries.items():
        full[norm(r["dscName"])].add(key)
        well[norm(r["wlbName"])].add(key)
        if bare(r["dscName"], r["wlbName"]):
            short[bare(r["dscName"], r["wlbName"])].add(key)
    out = {}
    for f in rows:
        name = norm(clean(f["name"]))
        if f["id"] in REVIEWED:
            out[f["id"]] = REVIEWED[f["id"]]
        elif name in by_field:
            out[f["id"]] = ("field", by_field[name], "유·가스전 이름 일치")
        else:
            number = re.match(r"\d+/\d+-[\w-]+(?: [a-z]{1,2}\b)?", name)
            local = norm(f["detail"].get("local_name") or "")
            tries = [(full[name], "발견 이름 일치"), (well[number.group()] if number else (), "발견 시추공 번호 일치"),
                     (short[name], "발견 이름 일치"), (short[local] if local else (), "현지어 발견 이름 일치")]
            hit = next(((ids, how) for ids, how in tries if ids), None)
            if hit and len(hit[0]) == 1:
                out[f["id"]] = ("discovery", next(iter(hit[0])), hit[1])
    if len({v[:2] for v in out.values()}) != len(out):
        raise ValueError("two facilities joined to one record")
    return out


def production(rows):
    """carrier -> {month: five values}. Zero and negative figures stay as published."""
    out = defaultdict(dict)
    for r in rows:
        month = f"{int(r['prfYear'])}-{int(r['prfMonth']):02}"
        series = out[r["prfNpdidInformationCarrier"]]
        if month in series:
            raise ValueError(("duplicate month", r["prfInformationCarrier"], month))
        series[month] = [float(r[k]) if r[k].strip() else None for k in FLOWS]
    return out


def add(rows):
    return [None if any(r[i] is None for r in rows) else round(sum(r[i] for r in rows), 5) for i in range(len(FLOWS))]


def back(month, n):
    y, m = map(int, month.split("-"))
    q = y * 12 + m - 1 - n
    return f"{q // 12}-{q % 12 + 1:02}"


def output(series):
    """Years, recent months, peak and the last twelve months against the twelve before."""
    years = defaultdict(list)
    for month in sorted(series):
        years[month[:4]].append(series[month])
    annual = [[int(y), len(v), *add(v)] for y, v in sorted(years.items())]
    used = [a for a in annual if (a[-1] or 0) > 0]
    last = max(series)
    out = dict(annual=annual, monthly=[[m, *series[m]] for m in sorted(series)[-MONTHS:]],
               first=next((m for m in sorted(series) if (series[m][-1] or 0) > 0), None), last=last)
    if used:
        top = max(used, key=lambda a: a[-1])
        out["peak"] = dict(year=top[0], months=top[1], oe=top[-1])
    windows = [[back(last, i + k * 12) for i in range(12)] for k in (0, 1)]
    if all(m in series for w in windows for m in w):
        now, before = (add([series[m] for m in w]) for w in windows)
        out["recent"] = dict(to=last, now=now, before=before)
    return out


def norwegian_share(text):
    """'The Norwegian share of the field is 18 per cent' -> 18.0"""
    m = re.search(r"Norwegian share of the field (?:is|was) ([\w.]+) per cent", text)
    return None if not m else float(WORDS.get(m[1], m[1]))


def load(folder, refresh):
    receipts, tables = {}, {}
    csv.field_size_limit(1 << 26)  # one outline is longer than the default field limit
    for name in (*TABLES, "fldArea"):
        path = folder / (name + (".zip" if name == "fldArea" else ".csv"))
        url = AREAS if name == "fldArea" else BASE + name + QUERY
        if refresh:
            with tempfile.TemporaryDirectory(dir=folder) as tmp:
                part = Path(tmp) / "part"
                subprocess.run(["curl", "-fsSL", "--max-time", "120", "--retry", "2", "--proto", "=https",
                                "--proto-redir", "=https", url, "-o", str(part)], check=True)
                part.replace(path)
        raw = path.read_bytes()
        text = raw
        if name == "fldArea":
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                if z.getinfo("fldArea.csv").file_size > 1 << 26:
                    raise ValueError("outline file is far larger than expected")
                text = z.read("fldArea.csv")
        rows = list(csv.DictReader(text.decode("utf-8-sig").splitlines(keepends=True)))
        if not rows:
            raise ValueError(("empty table", name))
        tables[name] = rows
        receipts[name] = dict(url=url, bytes=len(raw), rows=len(rows), sha256=hashlib.sha256(raw).hexdigest())
    return tables, receipts


def differences(gem, rec):
    """Only like with like: same product, unit, meaning and year. Everything else is listed as not compared."""
    out, same, skipped = [], 0, []
    annual = {a[0]: a for a in rec.get("annual", [])}
    last_year = int(rec["last"][:4]) if "last" in rec else None
    for m in gem["metrics"]:
        good, basis = m["basis"].split(" / ")
        ours = None
        if rec["kind"] == "field" and good in GOODS and basis == "production" and m["unit"].endswith("Sm³/y"):
            row = annual.get(m["year"])
            if row is None:
                skipped.append([m["basis"], m["year"], "해양청에 같은 해 값이 없음"])
                continue
            if m["year"] == last_year and row[1] < 12:
                skipped.append([m["basis"], m["year"], "해가 끝나지 않아 집계 기간이 다름"])
                continue
            ours = row[2 + list(GOODS).index(good)]
        elif rec["kind"] == "field" and good in GOODS and basis in ("remaining reserves", "remaining recoverable reserves"):
            ours = rec["_versions"].get(m["year"], {}).get(good)
        if ours is None:
            skipped.append([m["basis"], m["year"], "같은 정의·연도·단위의 해양청 값이 없음"])
        elif abs(ours - m["value"]) > TOLERANCE:
            out.append(dict(item=m["basis"], year=m["year"], unit=m["unit"], gem=m["value"], sodir=ours))
        else:
            same += 1
    return out, same, skipped


def build(tables, receipts, gem, uk):
    fields = {r["fldNpdidField"]: r for r in tables["field"]}
    discoveries = {r["dscNpdidDiscovery"]: r for r in tables["discovery"]}
    if len(fields) != len(tables["field"]) or len(discoveries) != len(tables["discovery"]):
        raise ValueError("duplicate register id")
    synced = {iso(r["DatesyncNPD"]) for r in tables["field"]}
    if len(synced) != 1:
        raise ValueError("mixed sync dates")
    rows = [f for f in gem if f["facility_type"] == "oil_gas_field" and f["detail"]["production_type"] == "conventional"]
    links = link(rows, fields, discoveries)
    missing = {f["id"] for f in rows} - links.keys()
    if missing != UNLINKED.keys():
        raise ValueError(("review these names", [f["name"] for f in rows if f["id"] in missing ^ UNLINKED.keys()]))
    flows = production(tables["field_production_monthly"])
    status, plans, versions, resources = (defaultdict(list) for _ in range(4))
    for r in tables["field_activity_status_hst"]:
        status[r["fldNpdidField"]].append([iso(r["fldStatusFromDate"]), iso(r["fldStatusToDate"]), r["fldStatus"]])
    for r in tables["field_pdo_hst"]:
        plans[r["fldNpdidField"]].append([iso(r["fldPudApproved"]), r["fldPudType"], " ".join(r["fldPudDescription"].split())])
    for r in tables["field_reserves"]:
        versions[r["fldNpdidField"]].append(r)
    for r in tables["discovery_reserves"]:
        resources[r["dscNpdidDiscovery"]].append(dict(
            rc=r["dscReservesRC"], as_of=iso(r["dscDateOffResEstDisplay"]),
            **{k: number(r["dscRecoverable" + v]) for k, v in GOODS.items()}, oe=number(r["dscRecoverableOe"])))
    wells = {r["wlbNpdidWellbore"]: r for r in tables["wellbore_exploration_all"]}
    by_well = {r["wlbNpdidWellbore"]: r for r in discoveries.values() if r["wlbNpdidWellbore"]}
    areas = {r["fldNpdidField"]: r for r in tables["fldArea"]}
    said = {r["fldNpdidField"]: r["fldDescriptionText"] for r in tables["field_description"] if r["fldDescriptionHeading"] == "Development"}
    convert = wgs84()
    owner = {v[1]: k for k, v in links.items() if v[0] == "field"}

    def field(key):
        """What the register says of one field, whoever else lists it."""
        r = fields[key]
        # The open-ended row is the current one. Ekofisk's plan was approved after test output began.
        steps = sorted(status[key], key=lambda x: (x[1] or "9999", x[0]))
        if steps[-1][2] != r["fldCurrentActivitySatus"]:
            raise ValueError(("status history", r["fldName"]))
        on = [s[0] for s in steps if s[2] == "Producing"]
        approved = sorted(p for p in plans[key] if p[0])
        latest = max(versions[key], key=lambda v: int(v["fldVersion"]), default=None)
        rec = dict(kind="field", name=r["fldName"], status=r["fldCurrentActivitySatus"], status_from=steps[-1][0],
                   stage=STAGE[r["fldCurrentActivitySatus"]], history=steps, producing_from=min(on, default=None),
                   pdo=approved, pdo_undated=[p[1:] for p in plans[key] if not p[0]],
                   pdo_first=next((p[0] for p in approved if p[1] == "PDO"), None),
                   reserves=latest and dict(as_of=iso(latest["fldDateOffResEstDisplay"]),
                                            **{part: {**{k: number(latest[col + v]) for k, v in GOODS.items()}, "oe": number(latest[col + "OE"])}
                                               for part, col in (("original", "fldRecoverable"), ("remaining", "fldRemaining"))}))
        share = norwegian_share(said.get(key, ""))
        if share:
            rec["norwegian_share"] = share
        return rec

    out = {}
    for f in rows:
        if f["id"] not in links:
            continue
        kind, key, how = links[f["id"]]
        if kind == "field":
            r = fields[key]
            first = by_well[r["wlbNpdidWellbore"]]
            rec = field(key)
            rec["_versions"] = {int(v["fldVersion"]): {k: number(v["fldRemaining" + c]) for k, c in GOODS.items()} for v in versions[key]}
            url = r["fldFactPageUrl"]
            if f["id"] in NOTES:
                phrase, rec["note"] = NOTES[f["id"]]
                if phrase not in said[key]:
                    raise ValueError(("register text changed", r["fldName"]))
        else:
            r = first = discoveries[key]
            rec = dict(kind=kind, name=r["dscName"], status=r["dscCurrentActivityStatus"],
                       stage=STAGE.get(r["dscCurrentActivityStatus"], "discovered"), resources=resources[key])
            url = r["dscFactPageUrl"]
            if r["dscCurrentActivityStatus"] == "Included in other discovery":
                # No status of its own any more, so GEM's stage stands and the host is named.
                rec["stage"] = GEM_STAGE.get(f["status"], "ended")
                host = fields.get(r["fldNpdidField"])
                rec["host"] = dict(name=host["fldName"] if host else r["dscResInclInDiscoveryName"], field=bool(host),
                                   gem=owner.get(r["fldNpdidField"]) if host else next(
                                       (k for k, v in links.items() if v[0] == "discovery" and discoveries[v[1]]["dscName"] == r["dscResInclInDiscoveryName"]), None))
            named = PLAN_NAMES.get(f["id"])
            if named:
                hits = [p for ps in plans.values() for p in ps if re.search(rf"\b{named}\b", p[2]) and p[1] == "PDO"]
                if len(hits) != 1:
                    raise ValueError(("plan record", named, hits))
                rec["plan"] = hits[0]
        if not url.startswith("https://factpages.sodir.no/"):
            raise ValueError(url)
        year = int(first["dscDiscoveryYear"])
        theirs = f["detail"]["discovery_year"]
        # A well number in GEM's own name settles the join; a bare name needs the year to agree.
        if year != theirs and first["wlbName"].casefold() not in f["name"].casefold():
            raise ValueError(("discovery year, check the join", f["name"], year))
        w = wells[first["wlbNpdidWellbore"]]
        if w["wlbGeodeticDatum"] != "ED50":
            raise ValueError(("datum", w["wlbWellboreName"]))
        x, y = convert(float(w["wlbEwDecDeg"]), float(w["wlbNsDecDeg"]))
        told = f["detail"].get("location_raw") or f["location"]  # GEM's own point, also where site_fixes.py moved it
        km = math.hypot((x - told["lon"]) * math.cos(math.radians(y)), y - told["lat"]) * 111.2
        rec.update(id=key, how=how, url=url, discovery_year=year, discovery_well=first["wlbName"], well_km=round(km, 1),
                   operator=r["cmpLongName"])
        if kind == "discovery" and km > MOVED_KM:
            rec["pos"] = [x, y]
            fix = site_fixes.FIXES.get(f["id"], {})
            if (fix.get("well_id"), fix.get("point")) != (first["wlbNpdidWellbore"], (x, y)):
                raise ValueError(("misplaced site, review site_fixes.py", f["name"], first["wlbNpdidWellbore"], x, y))
        if year != theirs:
            rec["discovery_diff"] = dict(gem=theirs, sodir=year)
        if key in flows:
            rec.update(output(flows[key]))
        rec["diff"], rec["same"], rec["not_compared"] = differences(f, rec)
        rec.pop("_versions", None)
        gem_stage = GEM_STAGE.get(f["status"], "ended")
        if gem_stage != rec["stage"]:
            rec["gem_stage"] = gem_stage
        start = f["detail"]["start_year"]
        ours = int(rec["producing_from"][:4]) if rec.get("producing_from") else None
        if kind == "field" and start != ours:
            rec["start_diff"] = dict(gem=start, sodir=ours, first_output=rec.get("first"))
        out[f["id"]] = rec
    for f in rows:
        rec = out.get(f["id"])
        host = out.get((rec or {}).get("host", {}).get("gem"))
        # GEM gives some absorbed discoveries the whole host field's output.
        made = [m for m in f["metrics"] if m["kind"] == "production" and m["unit"].endswith("Sm³/y") and m["value"]]
        if host and made and all(any(a[0] == m["year"] and abs(a[2 + list(GOODS).index(m["basis"].split(" / ")[0])] - m["value"]) <= TOLERANCE
                                     for a in host.get("annual", [])) for m in made):
            rec["gem_output_is_host"] = made[0]["year"]
    used = {v[1] for v in links.values()}
    extra = {}
    for key, r in sorted(fields.items(), key=lambda kv: kv[1]["fldName"]):
        if key in used:
            continue
        rec, area, label = field(key), areas[key], r["fldName"].title()
        shape, w = from_wkt(area["fldAreaGeometryWKT"]), wells.get(r["wlbNpdidWellbore"])
        inside = None if shape.is_empty else shape.representative_point()
        # Two fields can share an outline (Frøy inside Hugin Satellites); the second takes its discovery well.
        if inside and [inside.x, inside.y] not in [e["_raw"] for e in extra.values()]:
            raw, basis = [inside.x, inside.y], "area"
        elif w and w["wlbGeodeticDatum"] == "ED50":
            raw, basis = [float(w["wlbEwDecDeg"]), float(w["wlbNsDecDeg"])], "well"
        else:
            raise ValueError(("no position", r["fldName"]))
        rec.update(id=key, label=label, url=r["fldFactPageUrl"], operator=r["cmpLongName"], discovery_year=int(area["fldDiscoveryYear"]),
                   discovery_well=r["wlbName"], products=[PRODUCTS[p] for p in r["fldHcType"].split("/")], pos=convert(*raw), pos_from=basis, _raw=raw)
        if not rec["url"].startswith("https://factpages.sodir.no/"):
            raise ValueError(rec["url"])
        if any(clean(x["name"].replace("(United Kingdom)", "(Norway)")) == label for x in uk if x["facility_type"] == "oil_gas_field"):
            rec["also_uk"] = True
        if key in flows:
            rec.update(output(flows[key]))
        extra["sodir:" + key] = rec
    for rec in extra.values():
        del rec["_raw"]
    return dict(
        version=1, synced=synced.pop(), output_through=max(m for s in flows.values() for m in s),
        source=dict(agency="Norwegian Offshore Directorate", dataset="FactPages", url="https://factpages.sodir.no/",
                    license="NLOD", license_url="https://data.norge.no/nlod/en",
                    attribution="Contains data under the Norwegian licence for Open Government data (NLOD) distributed by the Norwegian Offshore Directorate."),
        gem_release=rows[0]["source"]["release"],
        columns=dict(annual=["year", "months", "oil_million_Sm3", "gas_billion_Sm3", "ngl_million_Sm3", "condensate_million_Sm3", "oe_million_Sm3"],
                     monthly=["month", "oil_million_Sm3", "gas_billion_Sm3", "ngl_million_Sm3", "condensate_million_Sm3", "oe_million_Sm3"],
                     reserves="oil, condensate and oe in million Sm3, gas in billion Sm3, NGL in million tonnes"),
        fields=out, extra=extra,
        unlinked=[dict(id=k, why=why, candidates=[discoveries[c]["dscName"] for c in ids]) for k, (why, ids) in UNLINKED.items()],
        register_only=sorted([r["fldName"], r["fldCurrentActivitySatus"]] for k, r in fields.items() if k not in used),
        receipts=receipts)




def well_changes(tables, wells):
    """Wells in ccus_ep.json whose register entry moved on, and new ones of the same scope."""
    known = {a["id"]: a for a in wells["areas"] if a.get("iso") == "NOR" and a["id"].isdigit()}
    out, seen = [], set()
    for table, year in (("wellbore_exploration_all", "2026"), ("wellbore_co2_storage", "")):
        for r in tables[table]:
            key = r["wlbNpdidWellbore"]
            now = dict(raw=r["wlbStatus"], content=r["wlbContent"], discovery=r["wlbDiscovery"],
                       start=iso(r["wlbEntryDate"]), end=iso(r["wlbCompletionDate"]))
            if key in known:
                seen.add(key)
                out += [[r["wlbWellboreName"], WELL_KO[k], known[key][k] or "없음", v or "없음"] for k, v in now.items() if (known[key][k] or None) != (v or None)]
            elif (table == "wellbore_co2_storage" or r["wlbEntryYear"] >= year) and not (year and r["wlbPurpose"].endswith("CCS")):
                out.append([r["wlbWellboreName"], "새 시추공", "없음", " ".join(filter(None, (now["raw"], now["content"], now["start"])))])
    return out + [[known[k]["name"], "등록부에서 사라짐", known[k]["raw"], "없음"] for k in sorted(known.keys() - seen)]


def changes(old, new, names):
    """What a reviewer needs before merging, in the order it matters."""
    was, now, out = old["fields"], new["fields"], []
    label = lambda k: names.get(k, now[k]["name"])
    if old["output_through"] != new["output_through"]:
        out.append(f"생산량이 {old['output_through']}까지에서 {new['output_through']}까지로 늘었다.")
    for k in now:
        a, b = was.get(k), now[k]
        if a is None:
            out.append(f"{label(k)}: 새로 연결됐다.")
            continue
        if a["status"] != b["status"]:
            out.append(f"{label(k)}: 상태가 {a['status']}에서 {b['status']}로 바뀌었다.")
        if a["id"] != b["id"] or a["name"] != b["name"]:
            out.append(f"{label(k)}: 해양청 기록이 {a['name']}에서 {b['name']}로 바뀌었다.")
        for p in b.get("pdo", []):
            if p not in a.get("pdo", []):
                out.append(f"{label(k)}: 개발 계획 기록이 더해졌다. {p[0]} · {p[1]} · {p[2]}")
        if [r["rc"] for r in a.get("resources", [])] != [r["rc"] for r in b.get("resources", [])]:
            out.append(f"{label(k)}: 자원 등급이 {', '.join(r['rc'] for r in a['resources']) or '없음'}에서 {', '.join(r['rc'] for r in b['resources']) or '없음'}로 바뀌었다.")
        if a.get("reserves") != b.get("reserves") or [r["oe"] for r in a.get("resources", [])] != [r["oe"] for r in b.get("resources", [])]:
            out.append(f"{label(k)}: 매장량이나 자원량 추정치가 바뀌었다.")
        months = {m[0]: m[1:] for m in b.get("monthly", [])}
        fixed = [m[0] for m in a.get("monthly", []) if m[0] in months and months[m[0]] != m[1:]]
        if fixed:
            out.append(f"{label(k)}: 이미 실린 달의 생산량이 고쳐졌다({', '.join(fixed)}).")
    for n, s in new["register_only"]:
        if [n, s] not in old["register_only"]:
            out.append(f"{n}: 해양청에만 있는 곳의 상태가 {s}(으)로 바뀌었거나 새로 생겼다.")
    return out


def same(a, b):
    """Equal apart from the daily sync date and file hashes."""
    return all(a.get(k) == b.get(k) for k in a.keys() | b.keys() if k not in ("synced", "receipts"))


def report(doc, gem, wells):
    names = {f["id"]: clean(f["name"]) for f in gem}
    recs = [(names[k], r) for k, r in doc["fields"].items()]
    full = {f["id"]: f for f in gem}
    num = lambda v: "없음" if v is None else f"{v:g}"
    lines = [f"# 노르웨이 유·가스전: Global Energy Monitor와 해양청 대조", "",
             "`norway_sodir.py`가 만든 표다. 손으로 고치지 않는다.", "",
             f"해양청 {doc['synced']} 동기화, 생산 {doc['output_through']}까지. Global Energy Monitor {doc['gem_release']}판.", "",
             f"- 전통형 {len(recs) + len(doc['unlinked'])}곳 중 {len(recs)}곳 연결: 유·가스전 {sum(r['kind'] == 'field' for _, r in recs)}곳, 발견 {sum(r['kind'] == 'discovery' for _, r in recs)}곳",
             f"- 같은 정의·연도·단위로 비교한 값 {sum(r['same'] + len(r['diff']) for _, r in recs)}개 중 {sum(r['same'] for _, r in recs)}개 일치, {sum(len(r['diff']) for _, r in recs)}개 차이. 비교하지 않은 값 {sum(len(r['not_compared']) for _, r in recs)}개",
             "- 발견 연도가 다른 곳: " + (", ".join(f"{n}(Global Energy Monitor {r['discovery_diff']['gem']}, 해양청 {r['discovery_diff']['sodir']})"
                                             for n, r in recs if "discovery_diff" in r) or "없음"), "",
             "## 단계가 다른 곳", "", "|이름|Global Energy Monitor|해양청|해양청 상태 시작일|", "|---|---|---|---|"]
    for n, r in recs:
        if "gem_stage" in r:
            lines.append(f"|{n}|{r['gem_stage']}|{r['status']}|{r.get('status_from') or ''}|")
    lines += ["", "## 생산 개시 연도가 다른 곳", "", "해양청 생산 상태의 시작일과 생산량이 처음 기록된 달은 다를 수 있다.", "",
              "|이름|Global Energy Monitor|해양청 생산 상태 시작|해양청 첫 생산량|", "|---|---|---|---|"]
    lines += [f"|{n}|{num(r['start_diff']['gem'])}|{num(r['start_diff']['sodir'])}|{r['start_diff']['first_output'] or '없음'}|" for n, r in recs if "start_diff" in r]
    lines += ["", "## 생산량·잔여 매장량이 다른 값", "", "|이름|항목|연도|Global Energy Monitor|해양청|단위|", "|---|---|---|---|---|---|"]
    lines += [f"|{n}|{d['item']}|{d['year']}|{num(d['gem'])}|{num(d['sodir'])}|{d['unit']}|" for n, r in recs for d in r["diff"]]
    lines += ["", "## 위치가 다른 발견", "", f"발견 시추공에서 {MOVED_KM} km 넘게 떨어진 발견이다. 화면은 해양청 시추공 위치를 쓴다.", "",
              "|이름|발견 시추공|거리|", "|---|---|---|"]
    lines += [f"|{n}|{r['discovery_well']}|{r['well_km']:g} km|" for n, r in recs if "pos" in r]
    lines += ["", "## 발견의 자원 등급", "", f"Global Energy Monitor는 2023년, 해양청은 {max(x['as_of'] for _, r in recs for x in r.get('resources', []))} 값이라 자원량은 비교하지 않았다. 해양청 공개 표에는 최신 값만 있다.", "",
              "|이름|Global Energy Monitor 등급|해양청 등급|해양청 상태|", "|---|---|---|---|"]
    for k, r in doc["fields"].items():
        if r["kind"] == "discovery" and "host" not in r:
            old = sorted({m["basis"].split(" / ")[1][:2] for m in full[k]["metrics"] if re.fullmatch(r"\dF.*", m["basis"].split(" / ")[1])})
            new = [x["rc"] for x in r["resources"]]
            if old != sorted(new):
                lines.append(f"|{names[k]}|{', '.join(old) or '없음'}|{', '.join(new) or '없음'}|{r['status']}|")
    lines += ["", "## 등록부와 달라진 노르웨이 시추공", "", "`ccus_ep.json`의 시추공을 등록부와 비교했다. 그 파일은 자동으로 고치지 않는다.", ""]
    lines += ["|시추공|항목|ccus_ep.json|등록부|", "|---|---|---|---|", *("|" + "|".join(w) + "|" for w in wells)] if wells else ["없음"]
    lines += ["", "## 투자 결정(FID)과 개발·운영 계획(PDO) 승인", "", "서로 다른 사건이라 차이로 세지 않는다.", "",
              "|이름|투자 결정 연도(Global Energy Monitor)|첫 계획 승인일(해양청)|", "|---|---|---|"]
    lines += [f"|{names[k]}|{full[k]['detail']['fid_year']}|{r.get('pdo_first') or (r.get('plan') or [None])[0] or '없음'}|" for k, r in doc["fields"].items() if full[k]["detail"]["fid_year"]]
    lines += ["", "## 다른 곳에 포함된 발견", "", "해양청은 생산량을 포함된 곳 전체로만 낸다.", "", "|이름|포함된 곳|Global Energy Monitor 생산량|", "|---|---|---|"]
    lines += [f"|{n}|{r['host']['name']}|{str(r['gem_output_is_host']) + '년 값이 포함된 곳 전체와 같음(중복)' if 'gem_output_is_host' in r else ''}|" for n, r in recs if "host" in r]
    lines += ["", "## 이름 말고 다른 근거로 연결한 곳", "", "|이름|해양청 이름|근거|", "|---|---|---|"]
    lines += [f"|{n}|{r['name']}|{r['how']}|" for n, r in recs if not r["how"].endswith("이름 일치")]
    lines += ["", "## 연결하지 못한 곳", "", *[f"- {names[u['id']]}: {u['why']}" for u in doc["unlinked"]], "",
              "## 해양청에만 있는 유·가스전", "", "화면에는 해양청 자료만으로 넣었다.", "", ", ".join(f"{n}({s})" for n, s in doc["register_only"]), ""]
    return "\n".join(lines)


def encode(doc):
    """One facility per line, so a refresh shows which ones changed."""
    dump = lambda v: json.dumps(v, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    head = ",\n".join(f"{dump(k)}:{dump(v)}" for k, v in doc.items() if k not in ("fields", "extra"))
    lines = lambda part: ",\n".join(f"{dump(k)}:{dump(v)}" for k, v in doc[part].items())
    return "{" + head + "".join(f',\n"{part}":{{\n{lines(part)}\n}}' for part in ("extra", "fields")) + "}\n"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("cache", type=Path)
    p.add_argument("--refresh", action="store_true")
    p.add_argument("--summary", type=Path, help="write what changed, as the pull request body")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    gem = json.loads(GEM.read_text(encoding="utf8"))
    gem = gem if isinstance(gem, list) else gem["facilities"]
    tables, receipts = load(args.cache, args.refresh)
    doc = build(tables, receipts, gem, json.loads(GEM_UK.read_text(encoding="utf8")))
    wells = well_changes(tables, json.loads(WELLS.read_text(encoding="utf8")))
    old = json.loads(OUT.read_text(encoding="utf8")) if OUT.exists() else None
    if old:
        if old["output_through"] > doc["output_through"] or old["fields"].keys() - doc["fields"].keys():
            raise ValueError("refusing to publish older or fewer records")
    table = report(doc, gem, wells)
    dated = lambda text: re.sub(r"^해양청 \S+ 동기화", "", text, flags=re.M)
    moved = not old or not same(old, doc) or not REPORT.exists() or dated(REPORT.read_text(encoding="utf8")) != dated(table)
    if args.summary:
        found = changes(old, doc, {f["id"]: clean(f["name"]) for f in gem}) if old else []
        args.summary.write_text("\n".join([
            f"노르웨이 해양청 FactPages {doc['synced']} 동기화본으로 다시 만들었다. 생산량은 {doc['output_through']}까지다.", "",
            "## 바뀐 것", "", *(f"- {c}" for c in found or ["표에 실린 사건은 없다. 숫자나 대조표만 바뀌었다." if moved else "없음"]), "",
            "## 등록부와 다른 시추공", "", *(f"- {n}: {what} {a} → {b}" for n, what, a, b in wells or []), *([] if wells else ["없음"]), "",
            "시추공은 `ccus_ep.json`에 자동으로 반영하지 않는다. 값은 해양청 원본 그대로이며 원인을 해석하지 않았다."]) + "\n", encoding="utf8")
    if moved and not args.dry_run:
        OUT.write_text(encode(doc), encoding="utf8")
        REPORT.write_text(table, encoding="utf8")
    print(len(doc["fields"]), "linked,", len(doc["unlinked"]), "not linked,", "changed" if moved else "unchanged")


if __name__ == "__main__":
    main()
