"""UK offshore fields against the North Sea Transition Authority's own lists.

    python3 -B scripts/resource_monitor/uk_nsta.py <cache folder outside the repository> [--refresh]

NSTA publishes field consents since 1976 and the fields in production as workbooks. They give the block, consent date,
first production date and hydrocarbon type, but no coordinates, volumes or onshore fields. Those are on NSTA's open
data site, which this environment cannot reach.

A field joins by name, or by a reviewed spelling in REVIEWED. Never by distance. Being absent from the production list
is not proof of closure, so it is reported as absent and nothing more.
"""
import argparse
import collections
import hashlib
import json
import re
import subprocess
import urllib.parse
from pathlib import Path

import openpyxl

APP = Path(__file__).resolve().parents[2]
GEM = APP / "public/data/resource_monitor/countries/GBR.json"
OUT = APP / "public/data/uk_fields_nsta.json"
DIFF = Path(__file__).with_name("review") / "uk_nsta_diff.md"
PAGE = "https://www.nstauthority.co.uk/data-and-insights/data/themes/fields/"
BOOKS = {
    "consents": (r"offshore-field-consents-as-at-(\w+-\d{4})\.xlsx",
                 ("Field Name", "Block Number", "Consent Date", "Operator at time of consent", "HC Type")),
    "producing": (r"offshore-fields-in-production-as-at-(\w+-\d{4})\.xlsx",
                  ("Field Name", "First Production Date", "HC Type", "Cross Border Field")),
}
MONTHS = "january february march april may june july august september october november december".split()
# NSTA spells some fields two ways, and GEM a third. Left: the name after key(). Right: the one kept.
SAME = {
    "NUGGET N1": "NUGGETS N1", "NUGGET N4": "NUGGETS N4", "BELL": "BELL PERENCO PART OF BELL",
    "MORECAMBE NORTH": "NORTH MORECAMBE", "MORECAMBE SOUTH": "SOUTH MORECAMBE",
    "SEAN NORTH": "NORTH SEAN", "SEAN SOUTH": "SOUTH SEAN", "CORMORANT SOUTH": "SOUTH CORMORANT",
    "LOMOND COLUMBUS": "COLUMBUS", "ALLIGN": "ALLIGIN", "ORLANDO REVISION": "ORLANDO",
    "PENGUIN EAST PENGUIN C D E": "PENGUIN EAST", "PENGUIN WEST PENGUIN A": "PENGUIN WEST",
    "LEMAN AMOCO": "LEMAN", "LEMAN SHELL": "LEMAN", "INDEFATIGABLE AMOCO": "INDEFATIGABLE", "INDEFATIGABLE SHELL": "INDEFATIGABLE",
}
# GEM name after key() -> (NSTA name, why). "part" marks a phase or licence share that NSTA counts inside one field.
REVIEWED = {
    "ALWYN NORTH": ("NORTH ALWYN", "어순"), "EAST BRAE": ("BRAE EAST", "어순"), "BRAE SOUTH": ("BRAE SOUTH PART OF BRAE", "표기"),
    "BELL PERENCO": ("BELL PERENCO PART OF BELL", "표기"), "LOYAL": ("LOYAL PART OF SCHIEHALLION", "표기"),
    "MARNOCK": ("MARNOCK PART OF MARNOCK SKUA", "표기"), "INDEFATIGABLE SOUTH WEST": ("INDE SOUTH WEST", "약칭"),
    "MURLACH REDEVELOPMENT": ("MURLACH PART OF MARNOCK SKUA", "표기"),
    "CLAIR PHASE 1": ("CLAIR", "part"), "CLAIR RIDGE": ("CLAIR", "part"),
    "LEMAN PERENCO": ("LEMAN", "part"), "LEMAN": ("LEMAN", "part"), "INDEFATIGABLE PERENCO": ("INDEFATIGABLE", "part"),
    "RAVENSPURN N": ("RAVENSPURN SOUTH AND NORTH", "part"), "RAVENSPURN S": ("RAVENSPURN SOUTH AND NORTH", "part"),
    "HARDING REDEVELOPMENT": ("HARDING", "part"), "TULLICH REDEVELOPMENT": ("TULLICH", "part"),
    "GRYPHON REDEVELOPMENT": ("GRYPHON", "part"),
}


def key(name):
    s = re.sub(r"\(United Kingdom\)|[\[(]\s*UK\s*[\])]", "", name, flags=re.I).upper()
    s = re.sub(r"\b(OIL AND GAS|OIL|GAS)\s+(FIELD|PHASE)\b", "", s).replace("&", " AND ").replace("'", "")
    s = re.sub(r"[^A-Z0-9/]+", " ", s).strip()
    s = re.sub(r"\bPT OF\b", "PART OF", s)
    return SAME.get(s, s)


def get(url, path):
    subprocess.run(["curl", "-fsSL", "--max-time", "90", "--retry", "2", "--proto", "=https", "--proto-redir", "=https",
                    url, "-o", str(path)], check=True)


def refresh(cache):
    get(PAGE, cache / "fields.html")
    html = (cache / "fields.html").read_text(encoding="utf8")
    for name, (pattern, _) in BOOKS.items():
        hits = set(re.findall(r"/media/[a-z0-9]+/" + pattern.replace("(", "(?:"), html))
        if len(hits) != 1:
            raise ValueError(("NSTA link", name, hits))
        url = urllib.parse.urljoin(PAGE, hits.pop())
        get(url, cache / (name + ".xlsx"))
        (cache / (name + ".url")).write_text(url, encoding="utf8")


def read(cache, name):
    pattern, header = BOOKS[name]
    path = cache / (name + ".xlsx")
    url = (cache / (name + ".url")).read_text(encoding="utf8")
    month, year = re.search(pattern, url)[1].split("-")
    book = openpyxl.load_workbook(path, data_only=True)
    try:
        rows = list(book.active.iter_rows(values_only=True))
    finally:
        book.close()
    if tuple(str(v or "").strip() for v in rows[1][:len(header)]) != header:
        raise ValueError(("NSTA columns", name, rows[1]))
    rows = [r for r in rows[2:] if r[0]]
    receipt = dict(url=url, as_of=f"{year}-{MONTHS.index(month) + 1:02d}", rows=len(rows), sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    return rows, receipt


def day(v):
    return v.date().isoformat()


def official(cache):
    """NSTA's fields by name: blocks and consents, first production, and whether the production list has them."""
    fields = collections.defaultdict(lambda: dict(names=[], blocks=[], consents=[], producing=False))
    consents, r1 = read(cache, "consents")
    producing, r2 = read(cache, "producing")

    def named(k, name):
        name = " ".join(name.split())
        if name not in fields[k]["names"]:
            fields[k]["names"].append(name)
        return fields[k]
    for name, block, date, operator, kind, *_ in consents:
        f = named(key(name), name)
        for q, b, part in re.findall(r"(\d{1,3})/(\d{1,2})\s*([A-Za-z]?)", str(block or "")):
            text = f"{int(q)}/{int(b)}{part.lower()}"
            if text not in f["blocks"]:
                f["blocks"].append(text)
        f["consents"].append([day(date), str(operator or "").strip()])
        f["type"] = kind.strip()
    for name, date, kind, cross, *_ in producing:
        f = named(key(name), name)
        if f["producing"]:
            raise ValueError(("two production rows", name))
        f.update(producing=True, first=day(date), type=kind.strip())
        if cross:
            f["cross_border"] = True
    return dict(fields), dict(consents=r1, producing=r2)


def build(cache):
    fields, receipts = official(cache)
    sites = [f for f in json.loads(GEM.read_text(encoding="utf8")) if f["facility_type"] == "oil_gas_field"]
    out, used, unmatched = {}, set(), []
    names = {key(f["name"]) for f in sites}
    if REVIEWED.keys() - names or {v[0] for v in REVIEWED.values()} - fields.keys():
        raise ValueError(("review REVIEWED", REVIEWED.keys() - names, {v[0] for v in REVIEWED.values()} - fields.keys()))
    for f in sites:
        k = key(f["name"])
        k, how = REVIEWED.get(k, (k, "name"))
        if k not in fields:
            unmatched.append(f)
            continue
        used.add(k)
        n = fields[k]
        rec = dict(n, how=how)
        d = f["detail"]
        diff = []
        # A phase starts after its field, so only whole fields are compared.
        if how != "part":
            if n.get("first") and d.get("start_year") and int(n["first"][:4]) != d["start_year"]:
                diff.append(["start", d["start_year"], int(n["first"][:4])])
            if f["status"] == "operating" and not n["producing"]:
                diff.append(["status", "operating", "absent"])
            if f["status"] in ("shut_in", "closed", "discovered", "development") and n["producing"]:
                diff.append(["status", f["status"], "producing"])
        rec["diff"] = diff
        out[f["id"]] = rec
    extra = [dict(fields[k]) for k in sorted(fields.keys() - used)]
    return dict(version=1, page=PAGE, licence="NSTA Open User Licence", receipts=receipts, fields=out, extra=extra), sites, unmatched


STATUS = {"operating": "가동", "shut_in": "중단", "closed": "폐쇄", "discovered": "발견", "development": "개발 중", "unknown": "미상",
          "absent": "생산 목록에 없음", "producing": "생산 목록에 있음"}


def report(doc, sites, unmatched):
    by = {f["id"]: f for f in sites}
    short = lambda f: f["name"].replace(" (United Kingdom)", "").replace(" Oil and Gas Field", "").replace(" Gas Field", "")
    F = doc["fields"]
    whole = {k: r for k, r in F.items() if r["how"] != "part"}
    starts = [(k, r) for k, r in whole.items() if r.get("first") and by[k]["detail"].get("start_year")]
    bad = [(k, d) for k, r in whole.items() for d in r["diff"] if d[0] == "start"]
    status = [(k, d) for k, r in whole.items() for d in r["diff"] if d[0] == "status"]
    judged = [k for k, r in whole.items() if by[k]["status"] != "unknown"]
    off = lambda f: f["location"].get("setting") == "offshore"
    L = ["# 영국 유·가스전: NSTA 목록 대조", "",
         f"`uk_nsta.py`가 만든다. NSTA 개발 승인 목록({doc['receipts']['consents']['as_of']})과 생산 목록"
         f"({doc['receipts']['producing']['as_of']})을 Global Energy Monitor 자료와 비교했다. 이름으로만 연결했다.", "",
         f"- 연결 {len(F)}곳(그중 {len(F) - len(whole)}곳은 NSTA가 한 유전으로 세는 단계나 지분), 연결 안 됨 {len(unmatched)}곳"
         f"(해상 {sum(map(off, unmatched))}, 육상·미상 {sum(not off(f) for f in unmatched)}). 두 목록은 해상만 다룬다.",
         f"- 생산 시작 연도: {len(starts)}곳 비교, {len(starts) - len(bad)}곳 일치, {len(bad)}곳 다름",
         f"- 생산 여부: {len(judged)}곳 비교, {len(judged) - len(status)}곳 일치, {len(status)}곳 다름",
         f"- NSTA에만 있는 이름 {len(doc['extra'])}개, 그중 생산 목록에 있는 것 {sum(e['producing'] for e in doc['extra'])}개",
         "- NSTA 생산 목록에는 다른 자료가 생산이 끝났다고 보는 곳도 들어 있다. 어느 쪽이 맞는지는 월별 생산량이 있어야 알 수 있다.",
         "- 생산량, 매장량, 좌표는 두 목록에 없어 비교하지 않았다.", "", "## 생산 시작 연도가 다른 곳", "",
         "|유·가스전|Global Energy Monitor|NSTA|", "|---|---:|---:|"]
    L += [f"|{short(by[k])}|{d[1]}|{d[2]}|" for k, d in sorted(bad, key=lambda x: (-abs(x[1][1] - x[1][2]), short(by[x[0]])))]
    L += ["", "## 생산 여부가 다른 곳", "", "|유·가스전|Global Energy Monitor|NSTA|", "|---|---|---|"]
    L += [f"|{short(by[k])}|{STATUS[d[1]]}|{STATUS[d[2]]}|" for k, d in sorted(status, key=lambda x: (x[1][1], short(by[x[0]])))]
    L += ["", "## 연결하지 못한 곳", "", ", ".join(sorted(short(f) + f"({STATUS[f['status']]})" for f in unmatched)), "",
          "## NSTA에만 있는 이름", "", "생산 목록에 있음: " + ", ".join(e["names"][0] for e in doc["extra"] if e["producing"]), "",
          "승인 목록에만 있음: " + ", ".join(e["names"][0] for e in doc["extra"] if not e["producing"]), ""]
    return "\n".join(L)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("cache", type=Path)
    p.add_argument("--refresh", action="store_true")
    a = p.parse_args()
    a.cache.mkdir(parents=True, exist_ok=True)
    if a.refresh:
        refresh(a.cache)
    doc, sites, unmatched = build(a.cache)
    OUT.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf8")
    DIFF.write_text(report(doc, sites, unmatched), encoding="utf8")
    print(len(doc["fields"]), "joined,", len(unmatched), "not joined,", len(doc["extra"]), "only at NSTA")
