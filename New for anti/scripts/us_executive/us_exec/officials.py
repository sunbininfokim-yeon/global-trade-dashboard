"""Who holds the office. config/officials.json names the person; OPM's PLUM file and the politics board's
cabinet roster (whitehouse.gov) are read on every run to notice when that is no longer true."""
from __future__ import annotations

import csv
import html
import io
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

from . import web

PLUM = "https://escs.opm.gov/escs-net/api/pbpub/download-data"
PLUM_PAGE = "https://www.opm.gov/about-us/open-government/plum-reporting/plum-data/"
CONFIG = Path(__file__).resolve().parents[1] / "config" / "officials.json"
# office ids of the politics board -> ours
CABINET = {"treasury": "treasury", "justice": "justice", "interior": "interior", "veterans": "veterans", "transport": "transportation",
           "ustr": "ustr", "defense": "defense", "health": "health", "commerce": "commerce", "education": "education",
           "homeland": "homeland", "agriculture": "agriculture", "state": "state", "state_department": "state", "labor": "labor",
           "housing": "housing", "energy": "energy"}


def plain(name: str) -> str:
    """'Robert F. Kennedy Jr.' and 'ROBERT KENNEDY' compare equal."""
    words = re.sub(r"[^a-z ]", "", html.unescape(name).lower().replace("-", " ")).split()
    return " ".join(w for w in words if len(w) > 1 and w not in ("jr", "sr", "ii", "iii", "dr"))


def slug(name: str) -> str:
    return plain(name).replace(" ", "-")


def read_plum(text: str) -> Dict[str, List[dict]]:
    """name -> the posts it fills or left, as reported by the agencies."""
    found: Dict[str, List[dict]] = {}
    for row in csv.DictReader(io.StringIO(text)):
        name = plain(f"{row['First Name']} {row['Last Name']}")
        if name:
            found.setdefault(name, []).append({"title": html.unescape(row["Position Title"]).strip(), "agency": row["Agency"].strip(),
                                               "filled": row["Position Status"] == "Filled", "begin": _iso(row["Begin Date"]), "end": _iso(row["Vacate Date"])})
    return found


def _iso(value: str) -> Optional[str]:
    try:
        return datetime.strptime(value[:10], "%m/%d/%Y").date().isoformat()
    except ValueError:
        return None


def roster(config: dict, plum: Dict[str, List[dict]], cabinet: dict) -> List[dict]:
    current = {}
    for office in ((cabinet.get("us_cabinet") or {}).get("offices") or []):
        dept = CABINET.get(office["office_id"].split(":")[-1])
        if dept:
            current[dept] = office
    heads = {d: next(o["office"] for o in config["officials"] if o["dept"] == d and o["rank"] == "secretary") for d in current}
    people = []
    for item in config["officials"]:
        person = {k: v for k, v in item.items() if k != "plum_name"}
        office = current.get(item["dept"]) if item["office"] == heads.get(item["dept"]) else None
        posts = plum.get(plain(item.get("plum_name") or item["name"]), [])
        if office and plain(office["name"]).split()[-1:] != plain(item["name"]).split()[-1:]:
            # A new secretary: the name follows the White House page at once, the personal account waits for a check.
            person.update(name=office["name"], changed=True)
            person.pop("x", None)
            basis = {"label": "백악관 내각 명단", "url": office["source_url"]}
        elif office:
            basis = {"label": "공식 약력", "url": office["source_url"]}
        elif item.get("source"):
            basis = {"label": "기관 공식 명단", "url": item["source"]}
        elif any(p["filled"] for p in posts):
            basis = {"label": "OPM PLUM 명부", "url": PLUM_PAGE}
        else:
            basis = None
            person["left"] = max((p["end"] for p in posts if p["end"]), default=None)
        people.append({**person, "id": slug(person["name"]), "basis": basis})
    return people


def collect(cabinet: dict) -> List[dict]:
    config = json.loads(CONFIG.read_text("utf-8"))
    return roster(config, read_plum(web.get(PLUM, timeout=90).decode("utf-8-sig", "replace")), cabinet)
