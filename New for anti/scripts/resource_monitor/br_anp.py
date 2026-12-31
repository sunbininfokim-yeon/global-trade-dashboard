"""Brazilian oil and gas fields from ANP, compared with Global Energy Monitor.

    python3 -B scripts/resource_monitor/br_anp.py <cache folder outside the repository> [--refresh]

ANP publishes the field list, field outlines, and monthly output of every well since 1941. Wells are summed by field.
Volumes stay in ANP's units: oil and condensate m³, gas and injected CO2 thousand m³ (ANP writes "Mm³" for thousand).
"Produção" in the field list is a contract phase, not a sign that oil flows. So a field in that phase counts as
producing only if it produced within twelve months, and the record says so.
ANP does not class fields as conventional or not. GEM calls the pre-salt unconventional.
A field joins by name or by a reviewed spelling, never by distance.
"""
import argparse
import collections
import concurrent.futures
import csv
import hashlib
import json
import math
import re
import subprocess
import unicodedata
from pathlib import Path

from shapely.geometry import MultiPolygon, Point, Polygon
from shapely.ops import nearest_points
from shapely.validation import make_valid

APP = Path(__file__).resolve().parents[2]
GEM = APP / "public/data/resource_monitor/countries/BRA.json"
OUT = APP / "public/data/br_fields_anp.json"
DIFF = Path(__file__).with_name("review") / "br_anp_diff.md"
PAGE = "https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/fase-de-desenvolvimento-e-producao"
LISTS = ("extracao-campo.csv", "extracao-campo-devolvido.csv", "extracao-vertices.csv")
RECENT = 36
BARREL = 6.28981  # barrels in a cubic metre
GEM_STAGE = {"operating": "operating", "development": "development", "discovered": "discovered"}
STATUS = {"Produção": "생산 단계", "Desenvolvimento": "개발 단계", "Em Devolução": "반납 중", "Em devolução, licitado": "반납 중 · 재입찰됨", "Devolvido": "반납됨"}
# GEM name after key() -> (ANP field, ANP production names, how). None where ANP has no such record.
# Orca: ANP's commerciality summary of Orca and Sul de Orca, formerly Gato do Mato. Raia: ANP ruled Raia Manta and
# Raia Pintada one field. "ECO" is the second contract, for the volume above the transfer of rights, on the same field.
REVIEWED = {
    "GATO DO MATO": ("ORCA", ("ORCA",), "name"),
    "SUL DE GATO DO MATO": ("SUL DE ORCA", ("SUL DE ORCA",), "name"),
    "RAIA MANTA": ("RAIA", ("RAIA",), "part"),
    "RAIA PINTADA": ("RAIA", ("RAIA",), "part"),
    "BRAVA NON CONTRACTED AREA": (None, ("ANC BRAVA",), "part"),
    "MERO NON CONTRACTED AREA": (None, ("ANC MERO",), "part"),
    "TUPI NON CONTRACTED AREA": (None, ("ANC TUPI",), "part"),
}
for _n in ("ATAPU", "BUZIOS", "ITAPU", "SEPIA"):
    REVIEWED[_n] = (_n, (_n, _n + " ECO"), "name")
    REVIEWED[_n + " ECO"] = (None, (_n + " ECO",), "part")
NOTES = {
    "GATO DO MATO": "상업성 선언 뒤 이름이 Orca로 바뀌었습니다.", "SUL DE GATO DO MATO": "상업성 선언 뒤 이름이 Sul de Orca로 바뀌었습니다.",
    "RAIA MANTA": "ANP는 Raia Manta와 Raia Pintada를 한 유전 Raia로 정했습니다.", "RAIA PINTADA": "ANP는 Raia Manta와 Raia Pintada를 한 유전 Raia로 정했습니다.",
    **{n + " NON CONTRACTED AREA": "계약 구역 밖으로 이어진 저류층에서 정부 몫으로 잡는 생산량입니다. 옆 유전 생산량에는 들어 있지 않습니다." for n in ("BRAVA", "MERO", "TUPI")},
    **{n: "이 유전의 생산량은 두 계약(양도 계약과 초과 물량 ECO 계약)을 더한 값입니다." for n in ("ATAPU", "BUZIOS", "ITAPU", "SEPIA")},
    **{n + " ECO": "같은 유전의 두 계약 가운데 초과 물량(ECO) 계약만의 생산량입니다. 유전 전체 값에 이미 들어 있으니 더하면 안 됩니다." for n in ("ATAPU", "BUZIOS", "ITAPU", "SEPIA")},
}
# Production name and state -> the field it is now. Lula was renamed Tupi by court order; its wells carry on under the
# new names. The others share a name across states, and ANP split the names in 2022.
ALIAS = {
    ("LULA", "*"): "TUPI", ("SUL DE LULA", "*"): "SUL DE TUPI", ("ANC LULA", "*"): "ANC TUPI",
    ("BREJINHO", "RIO GRANDE DO NORTE"): "BREJINHO RN", ("BREJINHO", "BAHIA"): "BREJINHO BA",
    ("FAZENDA BELEM", "CEARA"): "FAZENDA BELEM CE", ("FAZENDA BELEM", "BAHIA"): "FAZENDA BELEM BA",
}
# For these ANP's export repeats every well under both states. The well's own suffix says which row is real.
TWICE = {"BREJINHO", "FAZENDA BELEM", "FAZENDA BOA ESPERANCA"}
SUFFIX = {"BA": "BAHIA", "CE": "CEARA", "RN": "RIO GRANDE DO NORTE", "ES": "ESPIRITO SANTO"}
OLD_MERO = "7-ME-3D-ALS"  # a 1976 well off Alagoas, not the Santos basin field


MONTHS = {m: i for i, m in enumerate("jan fev mar abr mai jun jul ago set out nov dez".split(), 1)}


def key(name):
    s = re.sub(r" \([^()]*Brazil\)$", "", name)
    s = re.sub(r"\b(Oil and Gas|Oil|Gas and Condensate|Gas)\s+(Field|Phase)\b", "", s)
    s = unicodedata.normalize("NFKD", s.upper()).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Z0-9]+", " ", s).strip()


def curl(url, path):
    part = path.with_name(path.name + ".part")
    part.unlink(missing_ok=True)
    subprocess.run(["curl", "-fsSL", "--compressed", "--max-time", "300", "--retry", "3", "--proto", "=https",
                    "--proto-redir", "=https", url, "-o", str(part)], check=True)
    part.replace(path)


def local(url):
    """ANP reuses file names from year to year, so the folder goes in front."""
    return "_".join(url.split("/")[-2:])


def refresh(cache, everything):
    curl(PAGE, cache / "page.html")
    links = sorted(set(re.findall(r'href="(https://www\.gov\.br/[^"]+\.csv)"', (cache / "page.html").read_text(encoding="utf8"))))
    wells = [u for u in links if "producao-de-petroleo-e-gas-natural-nacional/" in u]
    names = [local(u) for u in wells]
    if len(wells) < 120 or len(set(names)) != len(names):
        raise ValueError(("ANP production files", len(wells)))
    lists = [u for u in links if u.rsplit("/", 1)[1] in LISTS]
    if len(lists) != len(LISTS):
        raise ValueError(("ANP field lists", lists))
    (cache / "files.json").write_text(json.dumps(names), encoding="utf8")
    late = max(int(y) for n in names for y in re.findall(r"20\d\d", n))
    # Closed years are kept from the last run. ANP still corrects the two newest.
    due = [u for u in wells if everything or not (cache / local(u)).exists() or any(str(y) in u for y in (late, late - 1))]
    with concurrent.futures.ThreadPoolExecutor(5) as pool:
        list(pool.map(lambda u: curl(u, cache / (u.rsplit("/", 1)[1] if u in lists else local(u))), lists + due))


def number(s):
    s = s.strip()
    return None if not s else float(s.replace(".", "").replace(",", "."))


def rows(path):
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("latin1")
    # The 2018-2021 files quote whole lines, which then read as one cell.
    for r in csv.reader(text.splitlines()):
        yield next(csv.reader(r)) if len(r) == 1 else r


def add(a, b):
    return b if a is None else a if b is None else a + b


def one(path):
    """field name -> month -> [oil, condensate, associated gas, other gas, injected CO2], with the wells seen."""
    data = rows(path)
    head = [h.strip().strip("[]") for h in next(data)]
    want = ["Campo", "Estado", "Poço", "Mês/Ano", "Ambiente", "Produção de Óleo (m³)", "Produção de Condensado (m³)", "Produção de Gás Associado (Mm³)",
            "Produção de Gás Não Associado (Mm³)", "Injeção de Gás Carbônico (Mm³)"]
    if missing := [w for w in want if w not in head]:
        raise ValueError(("ANP columns", path.name, missing))
    at = [head.index(w) for w in want]
    out, seen, wells, other = {}, collections.Counter(), {}, 0
    for r in data:
        if len(r) != len(head):
            raise ValueError(("ANP row", path.name, len(r)))
        name, state, well, month = (r[i].strip() for i in at[:4])
        if key(name) in TWICE and SUFFIX[well.rsplit("-", 1)[1]] != key(state):
            other += 1
            continue
        name = key(name) if well != OLD_MERO else "MERO AL"
        name = ALIAS.get((name, "*")) or ALIAS.get((name, key(state)), name)
        part, year = month.split("/")
        m = f"{int(year):04}-{MONTHS.get(part.lower()) or int(part):02}"
        values = [number(r[i]) for i in at[5:]]
        seen[name, well, m, tuple(values), r[head.index("Instalação")]] += 1
        cell = out.setdefault(name, {}).setdefault(m, [None] * 5)
        out[name][m] = [add(a, b) for a, b in zip(cell, values)]
        if any(values[:4]):
            a, b = wells.setdefault(well, {}).get(name, (m, m))
            wells[well][name] = (min(a, m), max(b, m))
    if clash := [k for k, n in seen.items() if n > 1 and any(k[3])]:
        raise ValueError(("ANP repeats a well", path.name, clash[:3]))
    return out, other, wells


def production(cache):
    names = json.loads((cache / "files.json").read_text(encoding="utf8"))
    months, owner, repeats, wells = collections.defaultdict(dict), {}, 0, {}
    with concurrent.futures.ProcessPoolExecutor(4) as pool:
        for name, (part, twice, drilled) in zip(names, pool.map(one, [cache / n for n in names])):
            repeats += twice
            for well, spans in drilled.items():
                for field, (a, b) in spans.items():
                    x, y = wells.setdefault(well, {}).get(field, (a, b))
                    wells[well][field] = (min(a, x), max(b, y))
            land = "terra" in name
            for field, got in part.items():
                for m, v in got.items():
                    # A month of one field must come from one file, or two overlapping files would count it twice.
                    if (field, m, land) in owner:
                        raise ValueError(("month in two files", field, m, owner[field, m, land], name))
                    owner[field, m, land] = name
                    months[field][m] = [add(a, b) for a, b in zip(months[field].get(m, [None] * 5), v)]
    return months, max(m for v in months.values() for m in v), repeats, moved(wells)


def moved(wells):
    """Field -> the field at least a quarter of its last wells produced under afterwards. ANP merges fields without ending output."""
    last = {}
    for spans in wells.values():
        for n, (_, b) in spans.items():
            last[n] = max(last.get(n, ""), b)
    total, went = collections.Counter(), collections.defaultdict(collections.Counter)
    for spans in wells.values():
        for n, (_, b) in spans.items():
            if int(last[n][:4]) * 12 + int(last[n][5:]) - int(b[:4]) * 12 - int(b[5:]) < 12:
                total[n] += 1
                went[n].update(o for o, (a, _) in spans.items() if a > last[n])
    return {n: went[n].most_common(1)[0][0] for n in went if went[n] and went[n].most_common(1)[0][1] * 4 > total[n]}


def degrees(s):
    sign = -1 if s.strip().startswith("-") else 1
    d, m, sec = s.strip().lstrip("-").replace(",", ".").split(":")
    return sign * (float(d) + float(m) / 60 + float(sec) / 3600)


def outlines(cache):
    points = collections.defaultdict(list)
    for r in csv.DictReader((cache / "extracao-vertices.csv").read_text(encoding="utf-8-sig").splitlines()):
        points[r["CODIGO_CAMPO"]].append((degrees(r["LONGITUDE"]), degrees(r["LATITUDE"])))
    out = {}
    for code, p in points.items():
        # Rings follow one another; each closes on its first point.
        rings, ring = [], []
        for q in p:
            ring.append(q)
            if len(ring) > 3 and q == ring[0]:
                rings.append(ring)
                ring = []
        if len(ring) > 2:
            rings.append(ring)
        shapes = [Polygon(r) for r in rings]
        out[code] = make_valid(shapes[0] if len(shapes) == 1 else MultiPolygon(shapes))
    return out


def register(cache):
    """Field list by name. A name returned and later tendered again appears twice; the live contract is kept."""
    live = {"Produção": 3, "Desenvolvimento": 2, "Em devolução, licitado": 1, "Em Devolução": 1}
    out = {}
    for r in csv.DictReader((cache / "extracao-campo.csv").read_text(encoding="utf-8-sig").splitlines()):
        k = key(r["CAMPO"])
        if k not in out or live[r["SITUACAO_CAMPO"]] > live.get(out[k]["status"], 0):
            d = r["DATA_INICIO_PRODUCAO"]
            out[k] = dict(code=r["CODIGO_CAMPO"], name=r["CAMPO"], status=r["SITUACAO_CAMPO"], basin=r["BACIA"], state=r["ESTADO"], operator=r["OPERADOR"],
                          setting="offshore" if r["AMBIENTE"].upper() == "MAR" else "onshore",
                          first=f"{d[6:]}-{d[3:5]}" if re.fullmatch(r"\d\d/\d\d/\d{4}", d) else None)
    for r in csv.DictReader((cache / "extracao-campo-devolvido.csv").read_text(encoding="utf-8-sig").splitlines()):
        out.setdefault(key(r["CAMPO"]), dict(code=r["CODIGO_CAMPO"], name=r["CAMPO"], status=r["SITUACAO"], basin=r["BACIA"], state=None, operator=None,
                                             setting="offshore" if r["AMBIENTE"].upper() == "MAR" else "onshore", first=None))
    return out


def tidy(v):
    return None if v is None else round(v, 1) if v % 1 else int(v)


def output(months, through):
    live = [m for m, v in months.items() if any(v[:4])]
    if not live:
        return {}
    first, last = min(live), max(live)
    years, carbon = {}, {}
    for m in sorted(m for m in months if first <= m <= last):
        y = years.setdefault(int(m[:4]), [0, None, None, None, None])
        y[0] += 1
        y[1:] = [add(a, b) for a, b in zip(y[1:], months[m])]
        if months[m][4]:
            carbon[int(m[:4])] = carbon.get(int(m[:4]), 0) + months[m][4]
    since = int(through[:4]) * 12 + int(through[5:]) - RECENT
    near = [[m, *map(tidy, months[m][:4])] for m in sorted(months) if first <= m <= last and int(m[:4]) * 12 + int(m[5:]) > since]
    r = dict(first_output=first, last_output=last, annual=[[y, v[0], *map(tidy, v[1:])] for y, v in years.items()], **(dict(monthly=near) if near else {}))
    if carbon:
        r["tables"] = [dict(title="CO₂를 지하에 다시 넣은 양", head=["연도", "백만 m³"], rows=[[f"{y}년", round(v / 1000, 1)] for y, v in sorted(carbon.items(), reverse=True)],
                            note="생산 가스에서 분리한 CO₂를 저류층에 넣은 양입니다. 표준 상태의 부피이며 톤이 아닙니다. 원유 회수용과 저장용을 나눈 값은 없습니다.")]
    return r


def differences(f, months):
    """GEM's daily rates against the same calendar year here."""
    same, diff = 0, []
    for m in f["metrics"]:
        what = {("oil / production", "bbl/d"): "oil", ("gas / production", "million m³/d"): "gas"}.get((m["basis"], m["unit"]))
        got = [v for k, v in months.items() if k.startswith(str(m["year"]))]
        if m["kind"] != "production" or not what or len(got) != 12:
            continue
        days = 366 if m["year"] % 4 == 0 else 365
        if what == "oil":
            total = sum((v[0] or 0) + (v[1] or 0) for v in got) * BARREL / days
            alone = sum(v[0] or 0 for v in got) * BARREL / days
            close = min(abs(total - m["value"]), abs(alone - m["value"])) <= max(1, total * 0.02)
        else:
            total = sum((v[2] or 0) + (v[3] or 0) for v in got) / 1000 / days
            close = abs(total - m["value"]) <= max(0.006, total * 0.02)
        if close:
            same += 1
        else:
            # GEM's figure is often the year's volume over 348 days, that is twelve months of 29.
            odd = abs(total * days / 348 - m["value"]) <= max(0.006 if what == "gas" else 0.1, total * 0.002)
            diff.append([what, m["year"], m["value"], round(total, 3)] + (["348"] if odd else []))
    return same, diff


def build(cache):
    fields, shapes = register(cache), outlines(cache)
    units, through, repeats, joined = production(cache)
    sites = [f for f in json.loads(GEM.read_text(encoding="utf8")) if f["facility_type"] == "oil_gas_field"]
    names = {key(f["name"]) for f in sites}
    gone = REVIEWED.keys() - names | {a for a, _, _ in REVIEWED.values() if a} - fields.keys() | {b for _, bs, _ in REVIEWED.values() for b in bs} - units.keys() - fields.keys()
    if gone:
        raise ValueError(("REVIEWED names a record that is gone", gone))
    limit = int(through[:4]) * 12 + int(through[5:]) - 12
    late = lambda m: int(m[:4]) * 12 + int(m[5:]) > limit

    def pool(names):
        got = {}
        for n in names:
            for m, v in units.get(n, {}).items():
                got[m] = [add(a, b) for a, b in zip(got.get(m, [None] * 5), v)]
        return got

    def record(k, unit):
        r = {a: b for a, b in fields.get(k, {}).items() if b is not None and a not in ("basin", "state", "code")}
        if k in fields:
            r["facts"] = [["분지", fields[k]["basin"]]] + ([["주", fields[k]["state"]]] if fields[k]["state"] else [])
        made = output(pool(unit), through)
        r.update(made)
        status = r.get("status")
        to = joined.get(unit[0])
        if made and late(made["last_output"]):
            r["stage"] = "operating"
        elif made and to in fields:
            target = re.sub(r"\b(De|Do|Da|Dos|Das)\b", lambda x: x[0].lower(), fields[to]["name"].title())
            r["notes"] = [f"{made['last_output'].replace('-', '.')} 뒤로 이곳 시추공의 생산량은 ANP 자료에서 {target} 이름으로 기록됩니다. 생산이 끝났다는 뜻은 아닙니다."]
            r["merged"] = target
        elif status == "Desenvolvimento" and not made:
            r["stage"] = "development"
        elif status == "Produção" and not made:
            r["stage"] = "development"
            r["notes"] = ["ANP의 계약은 생산 단계지만 생산 기록이 없습니다."]
        elif made or status:
            r["stage"] = "ended"
        if "stage" in r:
            r["stage_from"] = "output"
        return r
    out, used, unmatched = {}, set(), []
    for f in sites:
        n = key(f["name"])
        k, unit, how = REVIEWED.get(n, (n, (n,), "name"))
        if k not in fields and not any(u in units for u in unit):
            unmatched.append(f)
            continue
        used |= {k, *unit}
        r = dict(record(k, unit), how=how)
        r["same"], r["diff"] = differences(f, pool(unit))
        if any(len(d) == 5 for d in r["diff"]):
            r["diff_note"] = "GEM 값은 ANP 연간 생산량을 366일이 아니라 348일(29일 × 12)로 나눈 값과 같습니다. 그래서 약 5% 큽니다."
        if n in NOTES:
            r["notes"] = [NOTES[n]] + r.get("notes", [])
        shape = shapes.get(fields[k]["code"]) if k in fields else None
        if shape is not None and f["location"]["lon"] is not None and how == "name":
            raw = f["detail"].get("location_raw") or f["location"]  # GEM's own point, also after site_fixes.py moved it
            p = Point(raw["lon"], raw["lat"])
            q = nearest_points(shape, p)[0]
            r["km"] = round(math.hypot((q.x - p.x) * math.cos(math.radians(p.y)), q.y - p.y) * 111.2, 1)
        elif shape is not None and f["location"]["lon"] is None and how == "name":
            q = shape.representative_point()
            r.update(pos=[round(q.x, 5), round(q.y, 5)])
        if how == "part":
            for a in ("status", "first"):
                r.pop(a, None)
            if "last_output" not in r:
                r.pop("stage", None)
        theirs = GEM_STAGE.get(f["status"], "ended")
        if r.get("stage") and f["status"] != "unknown" and r["stage"] != theirs and how == "name":
            r["gem_stage"] = theirs
        if r.get("first") and f["detail"].get("start_year") and int(r["first"][:4]) != f["detail"]["start_year"]:
            r["start_diff"] = [f["detail"]["start_year"], int(r["first"][:4])]
        out[f["id"]] = r
    extra, unplaced = {}, []
    for k in sorted(fields.keys() - used):
        shape = shapes.get(fields[k]["code"])
        if shape is None:
            unplaced.append(fields[k]["name"])
            continue
        q = shape.representative_point()
        r = record(k, (k,))
        r.setdefault("stage", "unknown")
        extra["anp:" + fields[k]["code"]] = dict(r, pos=[round(q.x, 5), round(q.y, 5)], products=["oil", "gas"])
        used.add(k)
    loose = sorted(k for k in units.keys() - used - fields.keys() if output(units[k], through))
    receipt = {n: hashlib.sha256((cache / n).read_bytes()).hexdigest() for n in LISTS}
    lost = sum(sum((v[0] or 0) + (v[1] or 0) for m, v in units[k].items() if m.startswith("2024")) for k in loose)
    whole = sum((v[0] or 0) + (v[1] or 0) for u in units.values() for m, v in u.items() if m.startswith("2024"))
    doc = dict(version=2, page=PAGE, output_through=through, columns=["oil m3", "condensate m3", "associated gas thousand m3", "non-associated gas thousand m3"],
               receipts=receipt, fields=out, extra=extra)
    return doc, sites, unmatched, unplaced, loose, repeats, (lost / whole, whole * BARREL / 366)


def report(doc, sites, unmatched, unplaced, loose, repeats, share):
    by, F = {f["id"]: f for f in sites}, doc["fields"]
    W = {"operating": "생산 중", "ended": "중단 · 반납", "development": "개발 중", "discovered": "발견", "merged": "다른 유전에 합쳐짐"}
    short = lambda f: re.sub(r" (Oil and Gas|Oil|Gas and Condensate|Gas) (Field|Phase)| \([^()]*Brazil\)$", "", f["name"]).strip()
    pick = lambda test: sorted((k for k, r in F.items() if test(r)), key=lambda k: short(by[k]))
    placed = [r["km"] for r in F.values() if "km" in r]
    judged = [k for k, r in F.items() if r.get("stage") and by[k]["status"] != "unknown"]
    began = [r for k, r in F.items() if r.get("first") and by[k]["detail"].get("start_year")]
    same, wrong = sum(r["same"] for r in F.values()), [(k, d) for k, r in F.items() for d in r["diff"]]
    where = [f for f in sites if F.get(f["id"], {}).get("setting") and F[f["id"]]["setting"] != f["location"]["setting"]]
    odd = [f for f in sites if f["detail"].get("production_type") == "unconventional"]
    ratio = [x for x in wrong if len(x[1]) == 5]
    wrong = [x for x in wrong if len(x[1]) == 4]
    merged = pick(lambda r: "merged" in r)
    count = collections.Counter("merged" if "merged" in e else e["stage"] for e in doc["extra"].values())
    L = ["# 브라질 유·가스전: 석유청(ANP) 원본 대조", "",
         f"`br_anp.py`가 만든다. ANP의 유전 목록, 등록 경계, 1941년부터 {doc['output_through']}까지의 시추공별 월 생산량을 유전별로 더해 Global Energy Monitor와 비교했다. 이름으로만 연결했다.", "",
         "|항목|비교|같음|다름|", "|---|---:|---:|---:|",
         f"|위치(등록 경계 안이거나 1 km 안)|{len(placed)}|{sum(k <= 1 for k in placed)}|{sum(k > 1 for k in placed)}|",
         f"|단계|{len(judged)}|{sum('gem_stage' not in F[k] for k in judged)}|{sum('gem_stage' in F[k] for k in judged)}|",
         f"|생산 개시 연도|{len(began)}|{sum('start_diff' not in r for r in began)}|{sum('start_diff' in r for r in began)}|",
         f"|2024년 하루 평균 생산량(2% 안)|{same + len(wrong) + len(ratio)}|{same}|{len(wrong) + len(ratio)}|", "",
         f"- Global Energy Monitor {len(sites)}곳 중 {len(F)}곳을 연결했다. {len(unmatched)}곳은 ANP에 그 이름이 없다.",
         f"- ANP에만 있는 {len(doc['extra'])}곳을 더했다(" + ", ".join(f"{W[s]} {n}" for s, n in count.most_common()) + ").",
         "- ANP의 ‘생산 단계’는 계약 단계다. 실제로 생산하는지는 최근 12개월 생산 기록으로 판단했다.",
         f"- Global Energy Monitor가 비전통형으로 적은 {len(odd)}곳은 대부분 심해 암염층 아래 유전이다. ANP는 전통형과 비전통형을 나누지 않으므로 공식 분류로 확인되지 않는다.",
         f"- 생산량이 다른 {len(wrong) + len(ratio)}개 중 {len(ratio)}개는 Global Energy Monitor 값이 똑같이 5.17% 크다. 2024년 생산량을 366일이 아니라 348일(29일×12)로 나눈 값과 같다. Global Energy Monitor가 실제로 그렇게 계산했는지는 확인하지 못했다.",
         "- 다른 유전에 합쳐져 단계를 비워 둔 곳: " + ", ".join(f"{short(by[k])} → {F[k]['merged']}({F[k]['last_output']} 뒤)" for k in merged) + ".",
         "- 육상·해상이 ANP와 다른 곳: " + (", ".join(short(f) for f in where) or "없음") + ". ANP는 유전 하나에 한 가지만 적으므로 바꾸지 않았다.",
         "- 매장량은 ANP가 유전별로 이 자료에 싣지 않아 비교하지 않았다. Global Energy Monitor의 ‘volume in place’는 회수 가능량이 아니다.",
         f"- 이름이 같은 유전이 두 주에 있으면 ANP 파일은 같은 시추공을 두 주에 모두 적는다. 시추공 번호의 주와 다른 {repeats:,}줄을 뺐다(Brejinho, Fazenda Belém, Fazenda Boa Esperança). 다 더한 2024년 생산량은 원유와 콘덴세이트 하루 {share[1]:,.0f}배럴이다.", "",
         "## 위치가 1 km 넘게 벗어난 곳", "", "Agulhinha는 옆 유전 안이라 등록 경계 안으로 옮겼다(`site_fixes.py`). Canapu는 그대로 두었다.", "", "|유·가스전|거리|", "|---|---:|"]
    L += [f"|{short(by[k])}|{F[k]['km']} km|" for k in sorted(pick(lambda r: r.get("km", 0) > 1), key=lambda k: -F[k]["km"])]
    L += ["", "## 단계가 다른 곳", "", "|유·가스전|GEM|ANP|마지막 생산|", "|---|---|---|---|"]
    L += [f"|{short(by[k])}|{W[F[k]['gem_stage']]}|{W[F[k]['stage']]}({STATUS.get(F[k].get('status'), '계약 상태 없음')})|{F[k].get('last_output', '없음')}|" for k in pick(lambda r: "gem_stage" in r)]
    L += ["", "## 생산 개시 연도가 다른 곳", "", "|유·가스전|GEM|ANP|", "|---|---:|---:|"]
    L += [f"|{short(by[k])}|{F[k]['start_diff'][0]}|{F[k]['start_diff'][1]}|" for k in pick(lambda r: "start_diff" in r)]
    L += ["", "## 하루 평균 생산량이 다른 값(348일로 설명되지 않는 것)", "", "|유·가스전|항목|연도|GEM|ANP|", "|---|---|---:|---:|---:|"]
    L += [f"|{short(by[k])}|{'원유(배럴/일)' if d[0] == 'oil' else '가스(백만 m³/일)'}|{d[1]}|{d[2]:,}|{d[3]:,}|" for k, d in sorted(wrong, key=lambda x: short(by[x[0]]))]
    L += ["", "## 연결하지 못한 곳", "", ", ".join(sorted(short(f) for f in unmatched)), "", "## 지도에 넣지 못한 ANP 기록", "",
          "경계가 없는 유전: " + (", ".join(unplaced) or "없음"), "", "유전 목록에 없는 생산 이름: " + (", ".join(loose) or "없음") + f". 2024년 액체 생산량의 {share[0]:.2%}다.", ""]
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
    print(len(result[0]["fields"]), "joined,", len(result[2]), "not joined,", len(result[0]["extra"]), "only at ANP")
