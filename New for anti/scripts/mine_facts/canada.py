"""Who runs the wells of each Canadian oil and gas field, from two provinces' own well maps.

  Saskatchewan      Petroleum map service        Standard Unrestricted Use Data Licence v2.0
  British Columbia  Energy Regulator well maps   BCER Open Data Licence

The licence is read from the publisher on every run; when it is not the one above, that province is skipped.
Alberta (alberta.py) uses the regulator's monthly ST37 list, free to copy for non-commercial use with the source named.

A field has many operators, so the page lists the companies with the most wells and says how many each has. That is
not ownership of the field. A field is matched by its full name only.

    python canada.py          # needs gis.saskatchewan.ca, geoweb-ags.bc-er.ca
"""
import json
import re
import sys
import urllib.parse
import urllib.request
from collections import Counter
from datetime import date

import alberta
import search
import store

TOP = 5
SK = "https://gis.saskatchewan.ca/arcgis/rest/services/Economy/Petroleum/MapServer"
BC = ("WELL/WELL_BOTTOM_HOLE_STATE_PT", "PASR/PASR_WELL_SURFACE_STATE_PT")
GONE = re.compile(r"\baban|rec ?cert|rec ?exempt|abnz|canc|plug|reclaim|dry|expired|not drilled|planned", re.I)
NOT_A_FIELD = re.compile(r"miscellaneous|other areas|confidential", re.I)
# The two sources shorten the same names differently.
LONG = dict(lk="lake", n="north", s="south", e="east", w="west", u="upper", l="lower", ck="creek", cr="creek", r="river", ft="fort", mt="mount", frob="frobisher", succ="success",
            rosery="roseray", ros="roseray", shaun="shaunavon", shaunav="shaunavon", waseka="waseca", lloyd="lloydminster", lloydminister="lloydminster", bkn="bakken", bak="bakken", vik="viking", mann="mannville", cumm="cummings", gravel="gravelbourg", ct="central", c="central", h="hill", med="medicine", til="tilston", tiliston="tilston", vy="valley", man="mannville", basman="basal mannville", basl="basal", rose="roseray")
LONG |= {"2nd": "second", "2ws": "second white specks", "1st": "first"}


def get(url, **params):
    if params:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": search.UA}), timeout=120) as r:
        return json.loads(r.read())


def column(fields, *patterns):
    for p in patterns:
        for f in fields:
            if re.search(p, f, re.I):
                return f
    return None


def counts(layer, place, operator, status, ask=None):
    """Counter of (place, operator, status) over the wells of one layer, counted by the service.

    These services ignore a page number on counted rows, so each page starts at the last place name of the one before."""
    ask = ask or (lambda **k: get(layer + "/query", **k))
    groups = ",".join(c for c in (place, operator, status) if c)
    stats = json.dumps([dict(statisticType="count", onStatisticField=place, outStatisticFieldName="WELLS")])
    out, start = Counter(), None
    for _ in range(400):
        where = f"{place} IS NOT NULL AND {operator} IS NOT NULL" + (f" AND {place} >= '{start.replace(chr(39), chr(39) * 2)}'" if start is not None else "")
        d = ask(f="json", where=where, groupByFieldsForStatistics=groups, outStatistics=stats, orderByFields=groups, returnGeometry="false")
        if "error" in d:
            raise RuntimeError(f"{layer}: {d['error']}")
        rows = [{k.upper(): v for k, v in x["attributes"].items()} for x in d.get("features") or []]
        more = d.get("exceededTransferLimit") or len(rows) in (1000, 2000)
        last = str(rows[-1][place.upper()]) if rows else None
        if more and last == start:
            raise RuntimeError(f"{layer}: one place fills a whole page: {last}")
        for a in rows:
            if more and str(a[place.upper()]) == last:
                continue  # may be cut short; the next page starts with it
            out[(str(a[place.upper()]).strip(), str(a[operator.upper()]).strip(), str(a.get((status or "").upper()) or "").strip())] += a["WELLS"]
        if not more:
            return out
        start = last
    raise RuntimeError(f"{layer}: too many pages")


def saskatchewan():
    info = get(SK + "/info/iteminfo", f="pjson")
    licence = " ".join(str(info.get(k) or "") for k in ("licenseInfo", "accessInformation", "description"))
    if not re.search(r"Standard[ _]Unrestricted[ _]Use", licence, re.I):
        raise RuntimeError(f"licence is now: {json.dumps(info)[:700]}")
    out = Counter()
    for layer in get(SK, f="json")["layers"]:
        if not re.fullmatch(r"(?i)(?:non )?vertical wells", layer["name"].strip()):
            continue
        url = f"{SK}/{layer['id']}"
        fields = [f["name"] for f in get(url, f="json")["fields"]]
        place, operator, status = column(fields, r"^(?:producing_?)?pool_?name", r"pool"), column(fields, r"operator", r"licen[sc]ee", r"licencebusinessassociate"), column(fields, r"^well_?status$", r"status")
        print("  Saskatchewan", layer["name"], place, operator, status)
        if not place or not operator:
            raise RuntimeError(f"{layer['name']} columns: {fields}")
        out += counts(url, place, operator, status)
    return out, dict(title="Petroleum (Vertical Wells, Non Vertical Wells)", publisher="서스캐처원주 에너지자원부", url=SK, licence="Government of Saskatchewan Standard Unrestricted Use Data Licence v2.0")


def british_columbia():
    seen = []
    for service in BC:
        url = f"https://geoweb-ags.bc-er.ca/arcgis/rest/services/{service}/MapServer"
        info = get(url + "/info/iteminfo", f="pjson")
        if not re.search(r"BCER[- _]?Open[- _]?Data[- _]?Licen[cs]e", " ".join(str(v) for v in info.values()), re.I):
            seen.append(f"{service}: licence {json.dumps(info)[:300]}")
            continue
        fields = [f["name"] for f in get(url + "/0", f="json")["fields"]]
        place = column(fields, r"^field_?name|well_?area_?name|^area_?name", r"field_?desc|area_?desc", r"^field$")
        operator, status = column(fields, r"operator_?name|operator_?full", r"^operator$", r"operator_?abbrev", r"permit_?holder|proponent"), column(fields, r"^(?:well_)?(?:status|activity)(?:_?name|_?desc)?$", r"status")
        print("  British Columbia", service, place, operator, status)
        if place and operator:
            return counts(url + "/0", place, operator, status), dict(title="Well locations", publisher="브리티시컬럼비아 에너지규제청(BCER)", url=url, licence="BCER Open Data Licence")
        seen.append(f"{service}: columns {fields}")
    raise RuntimeError("; ".join(seen))


def plain(name):
    """'Dodsland Viking Oil Pool (Saskatchewan, Canada)' -> 'dodsland viking'"""
    s = re.sub(r"\([^)]*\)", " ", search.fold(name))
    s = re.sub(r"[^a-z0-9]+", " ", s)
    s = re.sub(r"\s\d{6}\s*$", " ", s)  # Saskatchewan ends a pool's name with its number
    words = [LONG.get(w, w) for w in re.sub(r"\bcrane l\b", "crane lake", re.sub(r"\bg p\b", "gp", s)).split()]
    words = re.sub(r"\btilston souris\b(?! valley)", "tilston souris valley", " ".join(words)).split()
    return " ".join(w for w in words if w not in ("oil", "gas", "and", "field", "pool", "area", "sand", "sands", "beds", "bed", "formation", "member"))


# The BC regulator prints short forms. Only those that can mean one company are written out.
FULL = {"CNRL": "Canadian Natural Resources", "COP": "ConocoPhillips", "ARCRES": "ARC Resources", "CVE ENERGY": "Cenovus Energy", "OVV": "Ovintiv", "TOURMALINE": "Tourmaline Oil", "PEYTOEXPLORATION": "Peyto Exploration",
        "PETRONAS": "Petronas", "SHELL": "Shell", "STRATHCONA": "Strathcona Resources", "MURPHY": "Murphy Oil", "PACIFIC CANBRIAM": "Pacific Canbriam Energy", "WHITECAP": "Whitecap Resources", "ADVANTAGE": "Advantage Energy"}


def company(name):
    """'SATURN OIL & GAS INC. [12199]' -> 'Saturn Oil & Gas Inc.'; None where no company runs the well."""
    name = re.sub(r"\s*\[\w+\]\s*$", "", name).strip()
    if re.search(r"\borphan\b|\bwater well\b", name, re.I):
        return None
    if name in FULL:
        return FULL[name]
    return " ".join(w if len(re.sub(r"\W", "", w)) <= 3 and w.rstrip(".,") not in ("INC", "LTD", "OIL", "GAS") else w.title() for w in name.replace("_", " ").split()) if re.search(r"\b(?:LTD|INC|CORP|LIMITED|CORPORATION|LP|ULC)\b", name) else name.replace("_", " ")


def by_field(wells):
    """plain field name -> (Counter of operators of wells not given up, wells left out)"""
    out = {}
    for (place, operator, status), n in wells.items():
        live, gone = out.setdefault(plain(place), (Counter(), Counter()))
        who = company(operator)
        (gone if GONE.search(status) or not who else live)[who or operator] += n
    return out


def main():
    today, failed = date.today(), []
    everything = list(store.facilities())
    facts = store.found()
    for province, read in (("Saskatchewan", saskatchewan), ("British Columbia", british_columbia), ("Alberta", alberta.read)):
        try:
            wells, source = read()
        except Exception as e:  # noqa: BLE001 -- one province failing leaves its last values and the other province alone
            print("  skipped", province, type(e).__name__, str(e)[:900])
            failed.append(province)
            continue
        fields = by_field(wells)
        sites = [f for f in everything if f["country_iso3"] == "CAN" and f["facility_type"] == "oil_gas_field" and (f.get("detail") or {}).get("subnational") == province]
        names = Counter(plain(f["name"]) for f in sites)
        for f in sites:  # last week's count goes, so that a field with no working well left is not shown with old names
            for k in ("operators", "operators_total", "wells", "operators_as_of", "operators_source"):
                facts.get(f["id"], {}).pop(k, None)
        n = empty = 0
        for f in sites:
            key = plain(f["name"])
            if f.get("owners") or f.get("operator") or names[key] > 1 or key not in fields or NOT_A_FIELD.search(f["name"]):
                continue
            live, gone = fields[key]
            if not live:
                empty += 1
                continue
            facts[f["id"]] = {**facts.get(f["id"], {}), "operators": live.most_common(TOP), "operators_total": len(live), "wells": sum(live.values()),
                              "operators_as_of": today.isoformat()[:7], "operators_source": source}
            n += 1
        missing = [f["name"] for f in sites if not (f.get("owners") or f.get("operator")) and plain(f["name"]) not in fields]
        print(province, "wells", sum(wells.values()), "names", len(fields), "fields without operator", sum(not (f.get("owners") or f.get("operator")) for f in sites), "filled", n, "all wells given up", empty)
        print("  statuses", Counter(s for _, _, s in wells).most_common(12))
        print("  no such name", len(missing), missing)
    print(store.save(facts, {f["id"]: f["country_iso3"] for f in everything})["totals"])
    if failed:
        sys.exit("not read: " + ", ".join(failed))


if __name__ == "__main__":
    main()
