"""Government sanctions lists, reduced to organisations: names, aliases, date, programme.

Only the governments' own files are read:
  US  OFAC SDN + Consolidated (public domain)
  EU  consolidated financial sanctions list (Commission, reuse allowed)
  GB  UK Sanctions List (Open Government Licence)
  UN  Security Council consolidated list
  CA  Consolidated Canadian Autonomous Sanctions List
  AU  DFAT consolidated list (CC BY)
  CH  SECO

A list that cannot be read is reported as unread; it is never taken as "not listed".
"""

from __future__ import annotations

import csv
import io
import re
import urllib.request
import zipfile
import xml.etree.ElementTree as ET
from typing import Any, Dict, List, Optional

UA = "Mozilla/5.0 (compatible; global-trade-dashboard sanctions check)"
SOURCES = {
    "US": ["https://www.treasury.gov/ofac/downloads/sdn.xml"],
    "US_CONS": ["https://www.treasury.gov/ofac/downloads/consolidated/consolidated.xml"],
    "EU": ["https://webgate.ec.europa.eu/fsd/fsf/public/files/xmlFullSanctionsList_1_1/content?token=dG9rZW4tMjAxNw"],
    "GB": ["https://sanctionslist.fcdo.gov.uk/docs/UK-Sanctions-List.csv"],
    "UN": ["https://scsanctions.un.org/resources/xml/en/consolidated.xml"],
    "CA": ["https://www.international.gc.ca/world-monde/assets/office_docs/international_relations-relations_internationales/sanctions/sema-lmes.xml"],
    "AU": ["https://www.dfat.gov.au/sites/default/files/Australian_Sanctions_Consolidated_List.xlsx"],
    "CH": ["https://www.sesam.search.admin.ch/sesam-search-web/pages/downloadXmlGesamtliste.xhtml?lang=en&action=downloadXmlGesamtlisteAction"],
}


def fetch(url: str, timeout: float = 90) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()




def _tag(e: ET.Element) -> str:
    return e.tag.rsplit("}", 1)[-1]


def _each(data: bytes, tag: str):
    for _, e in ET.iterparse(io.BytesIO(data)):
        if _tag(e) == tag:
            yield e
            e.clear()


def _texts(e: ET.Element, name: str) -> List[str]:
    return [(x.text or "").strip() for x in e.iter() if _tag(x) == name and (x.text or "").strip()]


def entry(ref: str, names: List[str], *, programme: str = "", date: Optional[str] = None, countries: List[str] = (), measure: str = "") -> Dict[str, Any]:
    names = list(dict.fromkeys(" ".join(n.split()) for n in names if n and n.strip()))
    return dict(ref=ref, names=names, programme=programme, date=date, countries=sorted(set(c for c in countries if c)), measure=measure)


def read_us(data: bytes) -> tuple:
    out, as_of = [], None
    for e in _each(data, "publshInformation"):
        as_of = _texts(e, "Publish_Date")[0]
    for e in _each(data, "sdnEntry"):
        if (_texts(e, "sdnType") or [""])[0] != "Entity":
            continue
        aka = [(_texts(a, "lastName") or [""])[0] for a in e.iter() if _tag(a) == "aka" and (_texts(a, "category") or [""])[0] == "strong"]
        out.append(entry(_texts(e, "uid")[0], [_texts(e, "lastName")[0], *aka], programme=", ".join(_texts(e, "program")), countries=[(_texts(a, "country") or [""])[0] for a in e.iter() if _tag(a) == "address"]))
    m = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", as_of or "")
    return out, f"{m.group(3)}-{m.group(1)}-{m.group(2)}" if m else as_of


def read_eu(data: bytes) -> tuple:
    as_of = re.search(rb'generationDate="(\d{4}-\d\d-\d\d)', data[:2000])
    out = []
    for e in _each(data, "sanctionEntity"):
        kind = next((x.get("code") for x in e if _tag(x) == "subjectType"), "")
        if kind != "enterprise":
            continue
        names = [x.get("wholeName") for x in e if _tag(x) == "nameAlias"]
        rule = next((x for x in e if _tag(x) == "regulation"), None)
        out.append(entry(e.get("euReferenceNumber") or e.get("logicalId"), names, programme=rule.get("programme") if rule is not None else "", date=e.get("designationDate") or (rule.get("publicationDate") if rule is not None else None),
                         countries=[x.get("countryDescription") for x in e if _tag(x) == "address"]))
    return out, as_of.group(1).decode() if as_of else None


def read_gb(data: bytes) -> tuple:
    text = data.decode("utf-8-sig", "replace")
    first, rest = text.split("\n", 1)
    by: Dict[str, Dict[str, Any]] = {}
    for r in csv.DictReader(io.StringIO(rest)):
        if r["Designation Type"] != "Entity":
            continue
        x = by.setdefault(r["Unique ID"], dict(names=[], countries=[], r=r))
        if "low" not in (r["Alias strength"] or "").lower():
            x["names"].append(" ".join(r[k] for k in ("Name 1", "Name 2", "Name 3", "Name 4", "Name 5", "Name 6") if r[k]))
        x["countries"].append(r["Address Country"])
    iso = lambda d: "-".join(reversed(d.split("/"))) if re.fullmatch(r"\d\d/\d\d/\d{4}", d or "") else None  # noqa: E731
    out = [entry(k, x["names"], programme=x["r"]["Regime Name"], date=iso(x["r"]["Date Designated"]), countries=x["countries"], measure="asset_freeze" if "Asset freeze" in x["r"]["Sanctions Imposed"] else "other") for k, x in by.items()]
    m = re.search(r"(\d\d)-(\w{3})-(\d{4})", first)
    months = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
    return out, f"{m.group(3)}-{months.index(m.group(2)) + 1:02d}-{m.group(1)}" if m else None


def read_un(data: bytes) -> tuple:
    as_of = re.search(rb'dateGenerated="(\d{4}-\d\d-\d\d)', data[:2000])
    out = []
    for e in _each(data, "ENTITY"):
        out.append(entry(_texts(e, "REFERENCE_NUMBER")[0], [_texts(e, "FIRST_NAME")[0], *_texts(e, "ALIAS_NAME")], programme=(_texts(e, "UN_LIST_TYPE") or [""])[0], date=(_texts(e, "LISTED_ON") or [None])[0], countries=_texts(e, "COUNTRY")))
    return out, as_of.group(1).decode() if as_of else None


def read_ca(data: bytes) -> tuple:
    out = []
    for e in _each(data, "record"):
        name = _texts(e, "EntityOrShip-EntiteOuNavire")
        if not name or _texts(e, "ShipIMONumber-NumeroIMODuNavire"):
            continue
        aka = [a for t in _texts(e, "Aliases-Pseudonymes") for a in re.split(r"[;,]", t)]
        place = (_texts(e, "Country-Pays") or [""])[0].split(" / ")[0]
        out.append(entry("-".join([place, *_texts(e, "Schedule-Annexe"), *_texts(e, "Item-NumeroDarticle")]), [*re.split(r"\s*\((?:also known as|formerly)", name[0])[:1], *aka], programme=place, date=(_texts(e, "DateOfListing-DateDinscription") or [None])[0], countries=[place]))
    return out, None


def read_au(data: bytes) -> tuple:
    z = zipfile.ZipFile(io.BytesIO(data))
    ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    shared = ["".join(t.text or "" for t in si.iter(ns + "t")) for si in ET.fromstring(z.read("xl/sharedStrings.xml"))]
    rows = []
    for r in ET.fromstring(z.read("xl/worksheets/sheet1.xml")).iter(ns + "row"):
        cells = {}
        for c in r:
            v = c.find(ns + "v")
            if v is not None and v.text is not None:
                cells[re.match(r"[A-Z]+", c.get("r")).group(0)] = shared[int(v.text)] if c.get("t") == "s" else v.text
        rows.append(cells)
    head = {v.strip().lower(): k for k, v in rows[0].items()}
    col = lambda r, *names: next((r.get(head[n], "") for n in names if n in head), "")  # noqa: E731
    by: Dict[str, Dict[str, Any]] = {}
    for r in rows[1:]:
        if col(r, "type").lower() != "entity":
            continue
        ref = re.sub(r"[a-z]+$", "", col(r, "reference").strip())
        x = by.setdefault(ref, dict(names=[], r=r))
        x["names"].append(col(r, "name of individual or entity", "name"))
    out = [entry(k, x["names"], programme=col(x["r"], "committees"), countries=[col(x["r"], "address")]) for k, x in by.items()]
    return out, None


def read_ch(data: bytes) -> tuple:
    as_of = re.search(rb'list-type="[^"]*" date="(\d{4}-\d\d-\d\d)', data[:2000])
    programmes: Dict[str, str] = {}
    out = []
    root = ET.fromstring(data)
    for p in root.iter():
        if _tag(p) == "sanctions-program":
            name = next((x.text for x in p if _tag(x) == "program-name" and x.get("lang") == "eng"), "")
            for x in p:
                if _tag(x) == "sanctions-set" and x.get("ssid"):
                    programmes[x.get("ssid")] = name or ""
    for t in root:
        if _tag(t) != "target" or not any(_tag(x) == "entity" for x in t):
            continue
        changes = [(x.get("modification-type"), x.get("publication-date") or x.get("effective-date")) for x in t if _tag(x) == "modification"]
        if changes and changes[0][0] == "de-listed":
            continue
        names = [v for n in t.iter() if _tag(n) == "name" and n.get("quality") != "low" for v in _texts(n, "value")]
        out.append(entry(t.get("ssid"), names, programme=programmes.get((_texts(t, "sanctions-set-id") or [""])[0], ""), date=min((d for k, d in changes if k == "listed" and d), default=None), countries=_texts(t, "country")))
    return out, as_of.group(1).decode() if as_of else None


READ = {"US": read_us, "US_CONS": read_us, "EU": read_eu, "GB": read_gb, "UN": read_un, "CA": read_ca, "AU": read_au, "CH": read_ch}
