"""Alberta's ST37 "List of Wells", read into counts of wells by field, licensee and status for canada.py.

(c) Alberta Energy Regulator. Its terms allow copying for non-commercial use, free and without asking, when the AER is
named as the source. This site is run non-commercially (the owner's statement, 2026-12-30). Should that change,
take this province out or ask the AER first.

The list gives codes. The field and company names come from the AER's own code lists.
"""
import io
import re
import urllib.request
import zipfile
from collections import Counter
from urllib.parse import urljoin

import search

TERMS = "https://www.aer.ca/copyright-disclaimer"
LIST_PAGES = ("https://www.aer.ca/node/792", "https://portal.aer.ca/providing-information/data-and-reports/statistical-reports/st37.html")
CODE_PAGES = ("https://www.aer.ca/node/196", "https://www.aer.ca/node/814", "https://portal.aer.ca/providing-information/data-and-reports/activity-and-data/reference-codes.html")


def fetch(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": search.UA}), timeout=300) as r:
        return r.read()


def links(pages):
    """(address, words of the link) of every data file on the pages."""
    out, errors = {}, []
    for page in pages:
        try:
            body = fetch(page).decode("utf-8", "replace")
        except Exception as e:  # noqa: BLE001 -- the page has two addresses
            errors.append(f"{page}: {e}")
            continue
        for href, words in re.findall(r"""(?is)<a\b[^>]*href=["']([^"']+)["'][^>]*>(.*?)</a>""", body):
            if re.search(r"\.(?:zip|txt|csv|xlsx?|pdf)(?:$|\?)", href, re.I):
                out[urljoin(page, href)] = " ".join(re.sub(r"<[^>]+>", " ", words).split())
    if not out:
        raise RuntimeError("no files on the pages: " + "; ".join(errors))
    return out


def sheets(raw):
    """(file, sheet, rows) for each table in the package."""
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        for name in z.namelist():
            if name.lower().endswith((".xlsx", ".xlsb", ".xls")):
                from python_calamine import CalamineWorkbook
                book = CalamineWorkbook.from_filelike(io.BytesIO(z.read(name)))
                for sheet in book.sheet_names:
                    yield name, sheet, book.get_sheet_by_name(sheet).iter_rows()
            elif name.lower().endswith((".txt", ".csv")):
                text = z.read(name).decode("latin-1").splitlines()
                yield name, "", (line.split("\t" if "\t" in line else ",") for line in text)


def field_names(text):
    """code -> name from the AER's delimited field list."""
    out = {}
    for line in text.splitlines():
        cells = [c.strip().strip('"') for c in re.split(r"[\t|;]|,(?=\S)|\s{2,}", line.strip()) if c.strip()]
        code = next((c for c in cells if re.fullmatch(r"\d{1,4}", c)), None)
        name = next((c for c in cells if re.search(r"[A-Za-z]{2}", c)), None)
        if code and name:
            out.setdefault(int(code), name)
    return out


def tidy(cell):
    return str(int(cell)) if isinstance(cell, float) and cell.is_integer() else str(cell or "").strip()


def pick(header, *patterns):
    for p in patterns:
        for n, h in enumerate(header):
            if re.search(p, h, re.I):
                return n
    return None


def wells(raw, codes):
    """Counter of (field, licensee, status), each well once in a field."""
    out, seen, counted = Counter(), [], set()
    for file, sheet, rows in sheets(raw):
        header = None
        for n, row in enumerate(rows):
            cells = [tidy(c) for c in row]
            if header is None:
                if sum(bool(re.search(r"licen[sc]e|field|status|uwi", c, re.I)) for c in cells) >= 3:
                    header = cells
                    place = pick(cells, r"field.?name", r"^field(?!.*code)", r"field")
                    who = pick(cells, r"licen[sc]ee.?name", r"licen[sc]ee(?!.*(?:code|id))", r"operator.?name", r"licen[sc]ee", r"operator")
                    state = pick(cells, r"well.?stat.*(?:desc|name)|^mode|mode.*(?:desc|name)", r"licen[sc]e.?status", r"status(?!.*date)")
                    number = pick(cells, r"well.?licen[sc]e.?number", r"licen[sc]e.?(?:number|no)")
                    seen.append(f"{file}/{sheet}: {cells} -> {place, who, state, number}")
                    if place is None or who is None:
                        break
                elif n > 30:
                    seen.append(f"{file}/{sheet}: no header, starts {cells[:12]}")
                    break
                continue
            if len(cells) <= max(place, who):
                continue
            field = codes.get(int(cells[place]), "") if cells[place].isdigit() else cells[place]
            # One well can have several production strings; it counts once in a field.
            key = (field, cells[number]) if number is not None and cells[number] else None
            if field and cells[who] and key not in counted:
                if key:
                    counted.add(key)
                out[(field, cells[who], cells[state] if state is not None and state < len(cells) else "")] += 1
    for line in seen:
        print("  ", line[:1500])
    if not out:
        raise RuntimeError("no well was read")
    return out


def read():
    terms = search.fold(re.sub(r"<[^>]+>", " ", fetch(TERMS).decode("utf-8", "replace")))
    if "may be reproduced" not in terms and "without charge or further permission" not in terms:
        raise RuntimeError("the AER's terms no longer say that its material may be reproduced: " + terms[:300])
    files = links(LIST_PAGES)
    url = next((u for u in files if re.search(r"excel|txt|text", u, re.I)), None)
    if not url:
        raise RuntimeError(f"no table package: {list(files)}")
    codes = field_names(fetch(next(u for u in links(CODE_PAGES) if u.endswith("/FieldList.txt"))).decode("latin-1"))
    print("  Alberta", url, "field codes", len(codes), list(codes.items())[:3])
    return wells(fetch(url), codes), dict(title="ST37: List of Wells in Alberta", publisher="앨버타 에너지규제기관(AER)", url=LIST_PAGES[0], licence="© Alberta Energy Regulator · 비상업적 이용, 출처 표시")
