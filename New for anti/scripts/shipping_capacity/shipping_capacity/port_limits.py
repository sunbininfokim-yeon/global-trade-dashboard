"""Depth and ship size limits for the ports in ``resource_ports_v1.json``.

Two layers, never merged:

* ``depth_m`` / ``max_vessel`` come from the NGA World Port Index (Pub 150) CSV,
  joined to PortWatch ports by UN/LOCODE, distance and name together. A port that
  does not join clearly goes to ``review`` and gets no WPI values.
* ``official`` comes from ``config/port_limits_official.json``: figures read from
  port authority and operator documents, each with its original wording.

Where the two disagree both stay and the difference is listed in ``review``.

Reading the WPI numbers: the CSV has no blanks, so 0 is "not reported" and is
dropped. Most depths are the lower edge of the 5-foot bands the older editions
printed as letters (1.8, 3.4 ... 23.2 m); those keys are listed in ``coded``. A
coded 9.4 means somewhere in that band, and a coded 23.2 means 23.2 or deeper.

Run: ``python -m shipping_capacity.port_limits [--wpi-file F --wpi-url U]``.
If the index cannot be fetched nothing is written and the old file stays.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
import re
import sys
import unicodedata
import zipfile
from collections import defaultdict
from datetime import datetime, timezone
from difflib import SequenceMatcher
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any, Iterable
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(__file__).resolve().parents[3] / "public" / "data"
PORTS = DATA / "resource_ports_v1.json"
CLASSES = DATA / "bulk_trade_mix_v1.json"
OFFICIAL = ROOT / "config" / "port_limits_official.json"
OUTPUT = DATA / "port_limits_v1.json"

# Both on the NGA site. The second is the copy its maintenance page offers.
WPI_URLS = (
    "https://msi.nga.mil/api/publications/download?type=view&key=16920959/SFH00000/UpdatedPub150.csv",
    "https://msi.nga.mil/apology_objects/WPI.zip",
)
WPI_NUMBER = "World Port Index Number"

DEPTHS = {
    "channel": "Channel Depth (m)",
    "anchorage": "Anchorage Depth (m)",
    "cargo_pier": "Cargo Pier Depth (m)",
    "oil_terminal": "Oil Terminal Depth (m)",
    "lng_terminal": "Liquified Natural Gas Terminal Depth (m)",
}
VESSEL = {k: f"Maximum Vessel {v} (m)" for k, v in (("length_m", "Length"), ("beam_m", "Beam"), ("draft_m", "Draft"))}
OFFSHORE = {k: f"Offshore {v}" for k, v in VESSEL.items()}
BANDS = {1.8, 3.4, 4.9, 6.4, 7.9, 9.4, 11.0, 12.5, 14.0, 15.5, 17.1, 18.6, 20.1, 21.6, 23.2}
BAND_WIDTH = 1.6
# Beyond any ship built, or any pier; a keying error, so dropped and listed.
# Offshore oil terminals really do sit in hundreds of metres of water.
IMPLAUSIBLE = {"cargo_pier": 30, "lng_terminal": 30, "length_m": 460, "beam_m": 80, "draft_m": 30}

# Ships are 3 to 13 times as long as wide, at least 7 times as long as deep and
# wider than deep. "33.3 m long, 48.4 m wide" is a lost digit, not a limit.
LENGTH_TO_BEAM = (3, 13)
LENGTH_TO_DRAFT = 7

ITEMS = {"max_draft", "depth", "max_dwt", "max_loa", "max_beam"}
NEAR_KM = 60
LOCODE_KM, LOCODE_ONLY_KM = 30, 10
NAME_KM, NAME_CONFLICT_KM = 15, 10
QUALIFIER_KM = 5  # "Guangzhou (Nansha)" against a plain "Guangzhou"
CLEARLY_NEARER_KM = 3

ISO3 = {
    "Albania": "ALB", "Algeria": "DZA", "Angola": "AGO", "Argentina": "ARG", "Australia": "AUS", "Bahrain": "BHR",
    "Bangladesh": "BGD", "Barbados": "BRB", "Belgium": "BEL", "Benin": "BEN", "Brazil": "BRA", "Brunei": "BRN",
    "Bulgaria": "BGR", "Burma": "MMR", "Cambodia": "KHM", "Cameroon": "CMR", "Canada": "CAN", "Chile": "CHL",
    "China": "CHN", "Colombia": "COL", "Congo (Brazzaville)": "COG", "Congo (Kinshasa)": "COD", "Costa Rica": "CRI",
    "Cote D'Ivoire": "CIV", "Croatia": "HRV", "Cuba": "CUB", "Curacao": "CUW", "Cyprus": "CYP", "Denmark": "DNK",
    "Dominican Republic": "DOM", "Ecuador": "ECU", "Egypt": "EGY", "El Salvador": "SLV", "Equatorial Guinea": "GNQ",
    "Eritrea": "ERI", "Estonia": "EST", "Fiji": "FJI", "Finland": "FIN", "France": "FRA", "French Guiana": "GUF",
    "Gabon": "GAB", "Georgia": "GEO", "Germany": "DEU", "Ghana": "GHA", "Greece": "GRC", "Greenland": "GRL",
    "Grenada": "GRD", "Guatemala": "GTM", "Guinea": "GIN", "Guyana": "GUY", "Honduras": "HND", "Hong Kong": "HKG", "Isle of Man": "GBR",
    "India": "IND", "Indonesia": "IDN", "Iran": "IRN", "Iraq": "IRQ", "Ireland": "IRL", "Israel": "ISR", "Italy": "ITA",
    "Jamaica": "JAM", "Japan": "JPN", "Jordan": "JOR", "Kenya": "KEN", "Kuwait": "KWT", "Latvia": "LVA",
    "Liberia": "LBR", "Libya": "LBY", "Lithuania": "LTU", "Madagascar": "MDG", "Malaysia": "MYS", "Mauritania": "MRT",
    "Mexico": "MEX", "Montenegro": "MNE", "Morocco": "MAR", "Mozambique": "MOZ", "Namibia": "NAM", "Netherlands": "NLD",
    "New Caledonia": "NCL", "New Zealand": "NZL", "Nicaragua": "NIC", "Nigeria": "NGA", "Norway": "NOR", "Oman": "OMN",
    "Pakistan": "PAK", "Panama": "PAN", "Papua New Guinea": "PNG", "Peru": "PER", "Philippines": "PHL", "Poland": "POL",
    "Portugal": "PRT", "Puerto Rico": "USA", "Qatar": "QAT", "Romania": "ROU", "Russia": "RUS", "Saudi Arabia": "SAU",
    "Senegal": "SEN", "Sierra Leone": "SLE", "Singapore": "SGP", "Slovenia": "SVN", "Solomon Islands": "SLB",
    "South Africa": "ZAF", "South Korea": "KOR", "Spain": "ESP", "Sri Lanka": "LKA", "Sudan": "SDN", "Suriname": "SUR",
    "Sweden": "SWE", "Syria": "SYR", "Taiwan": "TWN", "Tanzania": "TZA", "Thailand": "THA", "Timor-Leste": "TLS",
    "Trinidad and Tobago": "TTO", "Tunisia": "TUN", "Turkey": "TUR", "Ukraine": "UKR", "United Arab Emirates": "ARE",
    "United Kingdom": "GBR", "United States": "USA", "Uruguay": "URY", "Venezuela": "VEN", "Vietnam": "VNM", "Yemen": "YEM",
}


# In the index, but not in any country PortWatch gives us. A name in neither list
# is a renamed country, and its ports would vanish without a word.
NOT_COVERED = {
    "American Samoa", "Antarctica", "Antigua and Barbuda", "Aruba", "Belize", "Bermuda", "Bosnia and Herzegovina",
    "British Indian Ocean Territory", "British Virgin Islands", "Cabo Verde", "Caribbean Netherlands", "Cayman Islands",
    "Christmas Island", "Comoros", "Cook Islands", "Djibouti", "Dominica", "Falkland Islands (Islas Malvinas)", "Faroe Islands",
    "Federated States of Micronesia", "French Polynesia", "Gibraltar", "Guadeloupe", "Guam", "Guernsey", "Guinea-Bissau", "Haiti",
    "Iceland", "Jersey", "Johnson Atoll", "Kiribati", "Lebanon", "Macau", "Maldives", "Malta", "Marshall Islands", "Martinique",
    "Mauritius", "Midway Islands", "Monaco", "Nauru", "Niue", "Norfolk Island", "North Korea", "Northern Mariana Islands", "Palau",
    "Paraguay", "Reunion", "Saint Helena, Ascension, and Tristan da Cunha", "Saint Kitts and Nevis", "Saint Lucia",
    "Saint Pierre and Miquelon", "Saint Vincent and the Grenadines (Windward Islands)", "Samoa", "Sao Tome and Principe",
    "Seychelles", "Sint Maarten", "Somalia", "South Georgia and South Sandwich Islands", "Svalbard", "The Bahamas", "The Gambia",
    "Togo", "Tonga", "Turks and Caicos Islands", "Tuvalu", "U.S. Virgin Islands", "Vanuatu", "Wake Island", "Wallis and Futuna",
    "Western Sahara",
}


def num(value: Any) -> float | None:
    """A reported figure. 0, blank and text are all "not reported"."""
    try:
        v = float(str(value).strip())
    except ValueError:
        return None
    return round(v, 2) if math.isfinite(v) and v > 0 else None


def locode(value: Any) -> str | None:
    s = re.sub(r"[^A-Z0-9]", "", str(value or "").upper())
    return s if len(s) == 5 else None


def km(a: Iterable[float], b: Iterable[float]) -> float:
    lon1, lat1, lon2, lat2 = map(math.radians, (*a, *b))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


GENERIC = {"port", "porto", "puerto", "pelabuhan", "of", "the", "de", "do", "da", "del", "el", "al", "terminal", "harbour",
           "harbor", "city", "oil", "marine", "lng", "ko", "hang", "gang", "kang", "new", "north", "south", "east", "west"}
# Only words that mean "port": "Fukui Ko" is Fukui, but "North Fukui" is not.
PORT_WORDS = {"port", "porto", "puerto", "pelabuhan", "harbour", "harbor", "ko", "hang", "gang", "kang", "of", "the", "de", "do", "da", "del"}


def aliases(*names: Any) -> list[tuple[str, ...]]:
    out = []
    for raw in names:
        s = unicodedata.normalize("NFKD", str(raw or "")).encode("ascii", "ignore").decode().lower()
        for part in [s, *re.split(r"[;,/()|]| - ", s)]:
            words = tuple(re.findall(r"[a-z0-9]+", part))
            if words and words not in out:
                out.append(words)
    return out


def same_name(a: list[tuple[str, ...]], b: list[tuple[str, ...]]) -> int:
    """2 the same name, 1 one name inside the other or a spelling variant, 0 neither."""
    best = 0
    for x in a:
        for y in b:
            kx, ky = [w for w in x if w not in GENERIC], [w for w in y if w not in GENERIC]
            if not kx or not ky:
                continue
            if [w for w in x if w not in PORT_WORDS] == [w for w in y if w not in PORT_WORDS]:
                return 2
            short, long = sorted((set(kx), set(ky)), key=len)
            jx, jy = "".join(kx), "".join(ky)
            if (short <= long and max(map(len, short)) >= 4) or (min(len(jx), len(jy)) >= 5 and SequenceMatcher(None, jx, jy).ratio() >= 0.85):
                best = 1
    return best


def fetch_wpi() -> tuple[bytes, str, str | None]:
    errors = []
    for url in WPI_URLS:
        try:
            with urlopen(Request(url, headers={"User-Agent": "global-trade-dashboard/1.0"}), timeout=60) as res:
                body, modified = res.read(), res.headers.get("Last-Modified")
            wpi_csv(body)
            return body, url, parsedate_to_datetime(modified).date().isoformat() if modified else None
        except Exception as exc:  # try the next address on the same site
            errors.append(f"{url}: {type(exc).__name__}: {exc}"[:200])
    raise RuntimeError("; ".join(errors))


def wpi_csv(body: bytes) -> tuple[list[dict[str, str]], str | None]:
    """Rows, and the date the CSV carries when it arrives zipped."""
    released = None
    if body[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(body)) as z:
            info = next(i for i in z.infolist() if i.filename.lower().endswith(".csv"))
            body, released = z.read(info), "%04d-%02d-%02d" % info.date_time[:3]
    rows = list(csv.DictReader(io.StringIO(body.decode("utf-8-sig"))))
    needed = {WPI_NUMBER, "Main Port Name", "UN/LOCODE", "Latitude", "Longitude", *DEPTHS.values(), *VESSEL.values()}
    if len(rows) < 1000 or not needed <= set(rows[0]):
        raise ValueError("not the World Port Index CSV")
    return rows, released


def prepare(rows: list[dict[str, str]]) -> dict[str, list[dict[str, Any]]]:
    by: dict[str, list[dict[str, Any]]] = defaultdict(list)
    unknown = {r["Country Code"].strip() for r in rows} - set(ISO3) - NOT_COVERED
    if unknown:
        raise ValueError(f"country names not known here, their ports would be lost: {sorted(unknown)}")
    for i, r in enumerate(rows):
        iso3 = ISO3.get(r["Country Code"].strip())
        if iso3:
            by[iso3].append({"id": i, "row": r, "xy": (float(r["Longitude"]), float(r["Latitude"])),
                             "locode": locode(r["UN/LOCODE"]), "names": aliases(r["Main Port Name"], r.get("Alternate Port Name"))})
    return by


def evidence(port: dict[str, Any], w: dict[str, Any]) -> dict[str, Any]:
    d = km(port["coordinates"], w["xy"])
    code, name = locode(port.get("locode")), same_name(aliases(port["name"]), w["names"])
    same_code = code == w["locode"] if code and w["locode"] else None
    # A named part of a port ("Nansha") must not take figures from the main harbour.
    part = re.search(r"\((?!US-)([^)]+)\)", port["name"])  # "(US-TX)" is only a state
    other_part = part and d > QUALIFIER_KM and not same_name(aliases(part[1]), w["names"])
    rank = 0
    if other_part:
        pass
    elif same_code and name and d <= LOCODE_KM:
        rank = 3
    elif same_code and d <= LOCODE_ONLY_KM:
        rank = 2
    elif name and d <= (NAME_CONFLICT_KM if same_code is False else NAME_KM):
        rank = 1
    return {"wpi": w, "km": d, "locode": same_code, "name": name, "rank": rank}


def pick(cands: list[dict[str, Any]]) -> tuple[dict[str, Any] | None, str]:
    good = [c for c in cands if c["rank"]]
    if not good:
        return None, "too_far" if any(c["locode"] or c["name"] for c in cands) else "no_shared_code_or_name"
    top = max(c["rank"] for c in good)
    best = [c for c in good if c["rank"] == top]
    if len(best) > 1:
        exact = [c for c in best if c["name"] == 2]
        best = exact or best
    if len(best) > 1:
        a, b = sorted(best, key=lambda c: c["km"])[:2]
        if b["km"] - a["km"] < CLEARLY_NEARER_KM:
            return None, "several_wpi_ports"
        best = [a]
    # The code points at one WPI port and the name at another, or a port that
    # also fits by name lies clearly nearer.
    if (top == 2 and len(good) > 1) or any(best[0]["km"] - c["km"] >= CLEARLY_NEARER_KM for c in good):
        return None, "several_wpi_ports"
    return best[0], ""


def label(c: dict[str, Any]) -> str:
    return f"{c['wpi']['row']['Main Port Name'].strip()} ({int(float(c['wpi']['row'][WPI_NUMBER]))}, {c['km']:.1f} km)"


def match(ports: list[tuple[str, dict[str, Any]]], wpi: dict[str, list[dict[str, Any]]]) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
    found, review = {}, []
    for iso3, p in ports:
        if not p.get("coordinates"):
            review.append({"portid": p["portid"], "code": "no_position", "reason": "PortWatch gives no position"})
            continue
        near = sorted((c for c in (evidence(p, w) for w in wpi.get(iso3, [])) if c["km"] <= NEAR_KM), key=lambda c: c["km"])
        if not near:
            review.append({"portid": p["portid"], "code": "no_wpi_port", "reason": f"No World Port Index port of {iso3} within {NEAR_KM} km"})
            continue
        hit, why = pick(near)
        if hit:
            found[p["portid"]] = hit
        elif why == "several_wpi_ports":
            review.append({"portid": p["portid"], "code": why, "reason": "Fits several: " + "; ".join(label(c) for c in near if c["rank"])})
        elif why == "too_far":
            alike = next(c for c in near if c["locode"] or c["name"])
            review.append({"portid": p["portid"], "code": why, "reason": "Same code or name, but too far or another part of the port: " + label(alike)})
        else:
            review.append({"portid": p["portid"], "code": why, "reason": "Nearest shares no code or name: " + label(near[0])})
    # One WPI port may serve only one PortWatch port.
    users = defaultdict(list)
    for pid, c in found.items():
        users[c["wpi"]["id"]].append(pid)
    for pids in users.values():
        if len(pids) < 2:
            continue
        key = lambda pid: (found[pid]["rank"], found[pid]["name"])  # noqa: E731
        best = max(map(key, pids))
        keep = [pid for pid in pids if key(pid) == best]
        for pid in pids:
            if len(keep) == 1 and pid == keep[0]:
                continue
            others = ", ".join(q for q in pids if q != pid)
            review.append({"portid": pid, "code": "wpi_port_shared", "reason": f"{label(found[pid])} also fits {others}"})
            del found[pid]
    return found, review


def apply_links(ports: list[tuple[str, dict[str, Any]]], wpi: dict[str, list[dict[str, Any]]], links: dict[str, Any],
                found: dict[str, dict[str, Any]], review: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    """Joins a person checked: another spelling or an old code for the same port, or
    one PortWatch port that the index splits. A split port gets a list of parts and
    no figures of its own. ``name`` must still be what the index calls the number."""
    known = {(int(float(w["row"][WPI_NUMBER])), w["row"]["Main Port Name"].strip()): w for ws in wpi.values() for w in ws}
    by_id, parts = {p["portid"]: p for _, p in ports}, {}
    for pid, link in links.items():
        if pid not in by_id:
            continue
        hits = []
        for number, name in link["wpi"]:
            if (number, name) not in known:
                raise ValueError(f"{pid}: the index has no {number} {name!r}")
            hits.append({**evidence(by_id[pid], known[number, name]), "manual": True})
        if pid in found:
            raise ValueError(f"{pid} already joins on its own; drop the link")
        if len(hits) == 1:
            found[pid] = hits[0]
        else:
            parts[pid] = hits
        review[:] = [r for r in review if r["portid"] != pid]
    taken = [c["wpi"]["id"] for c in found.values()]
    if len(taken) != len(set(taken)):
        raise ValueError("a link reuses an index port that already belongs to another port")
    return parts


def wpi_values(portid: str, c: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    row, review = c["wpi"]["row"], []

    def read(fields: dict[str, str]) -> dict[str, float]:
        out = {}
        for key, col in fields.items():
            v = num(row.get(col))
            if v is None:
                continue
            if v > IMPLAUSIBLE.get(key, math.inf):
                review.append({"portid": portid, "code": "implausible_wpi_value", "reason": f"{col} = {v:g} left out"})
                continue
            out[key] = v
        return out

    def ship(fields: dict[str, str]) -> dict[str, float]:
        out = read(fields)
        length, beam, draft = (out.get(k) for k in ("length_m", "beam_m", "draft_m"))
        bad = set()
        if length and beam and not LENGTH_TO_BEAM[0] <= length / beam <= LENGTH_TO_BEAM[1]:
            bad |= {"length_m", "beam_m"}
        if length and draft and length / draft < LENGTH_TO_DRAFT:
            bad.add("length_m")
        if beam and draft and beam < draft:
            bad.add("beam_m")
        if bad:
            review.append({"portid": portid, "code": "implausible_wpi_value",
                           "reason": "No ship has these proportions, left out: " + ", ".join(f"{fields[k]} = {out[k]:g}" for k in fields if k in bad)})
        return {k: v for k, v in out.items() if k not in bad}

    depth = read(DEPTHS)
    joined = {"km": round(c["km"], 1), "locode": c["locode"], "name": bool(c["name"])}
    if c.get("manual"):
        joined["manual"] = True
    entry = {
        "wpi_number": int(float(row[WPI_NUMBER])),
        "wpi_name": row["Main Port Name"].strip(),
        "match": joined,
        "depth_m": depth,
        "coded": [k for k, v in depth.items() if v in BANDS],
        "max_vessel": ship(VESSEL),
        "max_vessel_offshore": ship(OFFSHORE),
        "harbor_size": row.get("Harbor Size", "").strip(),
        "facilities": [h.split(" - ", 1)[1].lower().replace("-", "_").replace(" ", "_") for h in row
                       if h.startswith("Facilities - ") and row[h].strip() == "Yes"],
    }
    return {k: v for k, v in entry.items() if v not in ({}, [], "")}, review


def check_official(cfg: dict[str, Any]) -> None:
    for pid, rows in cfg["ports"].items():
        for r in rows:
            where = f"{pid} {r.get('terminal')} {r.get('item')}"
            if r["item"] not in ITEMS or r["unit"] != ("t" if r["item"] == "max_dwt" else "m"):
                raise ValueError(f"{where}: item or unit")
            if num(r["value"]) is None or not r.get("raw") or not r.get("as_of") or r["source_key"] not in cfg["sources"]:
                raise ValueError(f"{where}: value, raw, as_of and source are required")


def contradictions(portid: str, entry: dict[str, Any]) -> list[dict[str, Any]]:
    """Index figures that cannot both describe the port today. Port Hedland's
    11.8 m draft beside a 17.1 m pier would shut out the ships that use it."""
    depth, draft = entry.get("depth_m", {}), entry.get("max_vessel", {}).get("draft_m")
    offshore = entry.get("max_vessel_offshore", {}).get("draft_m")
    out, apart = [], []
    piers = max((depth[k] for k in ("cargo_pier", "lng_terminal") if k in depth), default=0)
    oil = depth.get("oil_terminal", 0)
    berth = max(piers, oil)
    if draft and offshore and offshore > draft:
        # Not a mistake: tankers have a second limit to go by.
        apart.append(f"max draft {draft:g} m in the harbour and {offshore:g} m at an offshore terminal")
        berth = piers
    if draft and berth and berth - draft >= 4:
        out.append(f"max draft {draft:g} m but a berth {berth:g} m deep")
    if draft and berth and berth != max(BANDS) and draft - berth - (BAND_WIDTH if berth in BANDS else 0) >= 4:
        out.append(f"max draft {draft:g} m but no berth deeper than {berth:g} m")
    channel = depth.get("channel")
    if draft and channel and draft - channel - (BAND_WIDTH if channel in BANDS else 0) >= 4:
        out.append(f"max draft {draft:g} m through a channel {channel:g} m deep")
    return [{"portid": portid, "code": "wpi_contradiction", "reason": "World Port Index: " + r} for r in out] + [
        {"portid": portid, "code": "wpi_offshore_limit", "reason": "World Port Index: " + r} for r in apart]


def differences(portid: str, entry: dict[str, Any]) -> list[dict[str, Any]]:
    """Where the index and the port's own document disagree. Both are kept."""
    out, rows = [], entry.get("official", [])
    top = {i: max((r["value"] for r in rows if r["item"] == i), default=None) for i in ITEMS}
    size = entry.get("max_vessel", {})
    checks = [("max draft", size.get("draft_m"), top["max_draft"], 0.5), ("max length", size.get("length_m"), top["max_loa"], 1), ("max beam", size.get("beam_m"), top["max_beam"], 1)]
    berths = [entry.get("depth_m", {}).get(k) for k in ("cargo_pier", "oil_terminal", "lng_terminal")]
    berth_rows = [r["value"] for r in rows if r["item"] == "depth" and not r.get("waterway")]
    if any(berths) and berth_rows:
        w = max(b for b in berths if b)
        if not (w == max(BANDS) and max(berth_rows) >= w):  # "23.2 or deeper"
            checks.append(("berth depth", w, max(berth_rows), BAND_WIDTH if w in BANDS else 0.5))
    for what, w, o, tolerance in checks:
        if w and o and abs(w - o) > tolerance:
            out.append({"portid": portid, "code": "wpi_vs_official", "reason": f"{what}: World Port Index {w:g} m, port document {o:g} m"})
    return out


def build(ports_file: dict[str, Any], rows: list[dict[str, str]], cfg: dict[str, Any], class_ids: set[str], wpi_source: dict[str, Any],
          now: datetime | None = None) -> dict[str, Any]:
    check_official(cfg)
    unknown = {c["id"] for c in cfg["vessel_classes"]} - class_ids
    if unknown:
        raise ValueError(f"vessel classes not in bulk_trade_mix_v1: {sorted(unknown)}")
    ports = [(c["iso3"], p) for c in ports_file["countries"] for p in c["ports"]]
    ids = {p["portid"] for _, p in ports}
    missing = (set(cfg["ports"]) | {r["portid"] for r in cfg["review"]}) - ids
    if missing:
        raise ValueError(f"official entries for ports not in resource_ports_v1: {sorted(missing)}")

    wpi = prepare(rows)
    found, review = match(ports, wpi)
    parts = apply_links(ports, wpi, cfg.get("wpi_links", {}), found, review)
    out: dict[str, dict[str, Any]] = {}
    for _, p in ports:
        pid, entry = p["portid"], {}
        if pid in found:
            entry, extra = wpi_values(pid, found[pid])
            review += extra + contradictions(pid, entry)
        if pid in parts:
            split = [wpi_values(pid, c) for c in parts[pid]]
            entry["wpi_parts"] = [e for e, _ in split]
            review += [r for _, extra in split for r in extra]
        if pid in cfg["ports"]:
            entry["official"] = [{**r, "url": cfg["sources"][r["source_key"]]["url"]} for r in cfg["ports"][pid]]
            review += differences(pid, entry)
        if entry:
            out[pid] = entry
    review += cfg["review"]
    review.sort(key=lambda r: (int(r["portid"][4:]), r["code"]))
    return {
        "schema_version": "port_limits_v1",
        "generated_at": (now or datetime.now(timezone.utc)).isoformat(),
        "sources": {"wpi": wpi_source, **cfg["sources"]},
        "summary": summarize(ports, out, found),
        "vessel_classes": cfg["vessel_classes"],
        "ports": out,
        "review": review,
    }


def has_value(entry: dict[str, Any]) -> bool:
    return any(entry.get(k) for k in ("depth_m", "max_vessel", "max_vessel_offshore", "official", "wpi_parts"))


def summarize(ports: list[tuple[str, dict[str, Any]]], out: dict[str, Any], found: dict[str, Any]) -> dict[str, Any]:
    by: dict[str, dict[str, int]] = {}
    for iso3, p in ports:
        c = by.setdefault(iso3, {"ports": 0, "matched": 0, "with_values": 0})
        c["ports"] += 1
        c["matched"] += p["portid"] in found
        c["with_values"] += has_value(out.get(p["portid"], {}))
    entries = list(out.values())
    return {
        "split_ports": sum("wpi_parts" in e for e in entries),
        "ports": len(ports), "wpi_matched": len(found), "match_rate": round(len(found) / len(ports), 3) if ports else 0,
        "with_values": sum(map(has_value, entries)),
        "with_berth_depth": sum(any(k in e.get("depth_m", {}) for k in ("cargo_pier", "oil_terminal", "lng_terminal")) for e in entries),
        "with_max_draft": sum("draft_m" in e.get("max_vessel", {}) for e in entries),
        "with_official": sum("official" in e for e in entries),
        "countries_without_values": sorted(i for i, c in by.items() if not c["with_values"]),
        "by_country": dict(sorted(by.items())),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--wpi-file", type=Path, help="CSV or zip already downloaded from msi.nga.mil")
    ap.add_argument("--wpi-url", help="where --wpi-file was downloaded from")
    ap.add_argument("--wpi-release", help="edition date of --wpi-file, needed for a bare CSV")
    ap.add_argument("--output", type=Path, default=OUTPUT)
    args = ap.parse_args(argv)
    if args.wpi_file and not args.wpi_url:
        ap.error("--wpi-file needs --wpi-url, so the edition can be traced")
    cfg = json.loads(OFFICIAL.read_text(encoding="utf-8"))
    try:
        body, url, modified = (args.wpi_file.read_bytes(), args.wpi_url, args.wpi_release) if args.wpi_file else fetch_wpi()
        rows, released = wpi_csv(body)
        if not (released or modified):
            raise ValueError("no edition date; pass --wpi-release")
    except Exception as exc:
        print(f"::error::World Port Index not read, previous file kept: {exc}", file=sys.stderr)
        return 1
    source = {**cfg["wpi"], "release": released or modified, "url": url, "rows": len(rows)}
    classes = {c["id"] for c in json.loads(CLASSES.read_text(encoding="utf-8"))["classes"]}
    data = build(json.loads(PORTS.read_text(encoding="utf-8")), rows, cfg, classes, source)
    args.output.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    s = data["summary"]
    print(f"{s['wpi_matched']}/{s['ports']} ports matched ({s['match_rate']:.1%}); {s['with_values']} with values, {s['with_official']} with port documents; {len(data['review'])} to review")
    print("no values:", ", ".join(s["countries_without_values"]) or "-")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
