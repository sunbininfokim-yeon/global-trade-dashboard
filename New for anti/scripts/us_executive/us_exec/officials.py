"""Who holds the office. config/officials.json names the person; OPM's PLUM file and the politics board's
cabinet roster (whitehouse.gov) are read on every run to notice when that is no longer true. PLUM lags by months, so Wikipedia's lists of appointments, which carry the day each person left, are read too."""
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
LISTS = "https://en.wikipedia.org/w/index.php"
LIST_PAGE = "https://en.wikipedia.org/wiki/"
LIST_OF = {"agriculture": "Agriculture", "commerce": "Commerce", "defense": "Defense", "education": "Education", "energy": "Energy",
           "health": "Health and Human Services", "homeland": "Homeland Security", "housing": "Housing and Urban Development",
           "interior": "the Interior", "justice": "Justice", "labor": "Labor", "state": "State", "transportation": "Transportation", "treasury": "the Treasury"}
DAY = r"(?:January|February|March|April|May|June|July|August|September|October|November|December) \d{1,2}, 20\d\d"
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


def list_title(dept: str) -> str:
    return f"List of Department of {LIST_OF[dept]} appointments by Donald Trump".replace(" ", "_")


def terms(raw: str, name: str) -> List[Optional[str]]:
    """The posts a list gives this person in 2025 or later: None while they hold one, else the day they left it."""
    first, last = plain(name).split()[0], plain(name).split()[-1]
    found: List[Optional[str]] = []
    for row in re.split(r"\n\|-", re.sub(r"<ref[^>/]*/>|<ref.*?</ref>", "", raw, flags=re.S)):
        row = row.split("\n|}")[0]  # the last row of a table runs into the text after it
        if not re.search(r"\b202[5-9]\b", row) or "withdrawn" in row:
            continue
        cells = re.split(r"\n\|", re.sub(r"\[\[(?:File|Image):[^\]]*\]\]", "", row))
        if not any(re.search(rf"\b{first}\b.*\b{last}\b", plain(re.sub(r"[\[\]|]", " ", c))) for c in cells):
            continue
        ended = re.fullmatch(rf"\s*({DAY})\s*", cells[-1])
        found.append(datetime.strptime(ended.group(1), "%B %d, %Y").date().isoformat() if ended and "Confirmed" not in cells[-1] and len(re.findall(DAY, " ".join(cells))) > 1 else None)
    return found


def roster(config: dict, plum: Dict[str, List[dict]], cabinet: dict, lists: Optional[Dict[str, str]] = None) -> List[dict]:
    current = {}
    for office in ((cabinet.get("us_cabinet") or {}).get("offices") or []):
        dept = CABINET.get(office["office_id"].split(":")[-1])
        if dept:
            current[dept] = office
    heads = {d: next(o["office"] for o in config["officials"] if o["dept"] == d and o["rank"] == "secretary") for d in current}
    people = []
    for item in config["officials"]:
        person = {k: v for k, v in item.items() if k not in ("plum_name", "source", "source_label", "since")}
        office = current.get(item["dept"]) if item["office"] == heads.get(item["dept"]) else None
        posts = plum.get(plain(item.get("plum_name") or item["name"]), [])
        held = terms(lists[item["dept"]], item["name"]) if (lists or {}).get(item["dept"]) else []
        held = [t for t in held if not t or t >= item.get("since", "")]  # an earlier term of someone who came back
        if office and plain(office["name"]).split()[-1:] != plain(item["name"]).split()[-1:]:
            # A new secretary: the name follows the White House page at once, the personal account waits for a check.
            person.update(name=office["name"], changed=True)
            person.pop("x", None)
            basis = {"label": "백악관 내각 명단", "url": office["source_url"]}
        elif office:
            basis = {"label": "공식 약력", "url": office["source_url"]}
        elif held and all(held):
            basis, person["left"] = None, max(held)
        elif item.get("source"):
            basis = {"label": item.get("source_label") or "기관 공식 명단", "url": item["source"]}
        elif held:
            basis = {"label": "부처별 임명 목록", "url": LIST_PAGE + list_title(item["dept"])}
        elif any(p["filled"] for p in posts):
            basis = {"label": "OPM PLUM 명부", "url": PLUM_PAGE}
        else:
            basis = None
            person["left"] = max((p["end"] for p in posts if p["end"]), default=None)
        people.append({**person, "id": slug(person["name"]), "basis": basis})
    return people


def collect(cabinet: dict) -> List[dict]:
    config = json.loads(CONFIG.read_text("utf-8"))
    lists = {}
    for dept in LIST_OF:
        try:
            lists[dept] = web.get(web.query(LISTS, {"action": "raw", "title": list_title(dept)}), timeout=30, retries=1).decode("utf-8")
        except Exception as exc:  # noqa: BLE001 -- the other sources still stand
            print(f"  list {dept}: {type(exc).__name__} {str(exc)[:80]}", flush=True)
    try:
        plum = read_plum(web.get(PLUM, timeout=90).decode("utf-8-sig", "replace"))
    except Exception as exc:  # noqa: BLE001
        if not lists:
            raise
        print(f"  PLUM: {type(exc).__name__} {str(exc)[:80]}", flush=True)
        plum = {}
    return roster(config, plum, cabinet, lists)
