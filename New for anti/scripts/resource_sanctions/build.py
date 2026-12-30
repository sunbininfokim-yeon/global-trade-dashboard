"""Which mines, fields, plants and power stations belong to a listed company.

    python build.py [--raw DIR]      # DIR: files already downloaded, named US, EU, ...

The lists name companies, not sites. So the result says one thing only: the
operator, owner or parent our facility data gives is on a government's list. It
does not say the site itself is listed, nor that a 50% rule applies.

A name matches when it is the same after legal forms are dropped AND the list
gives the country the site is in. The same written name then also counts for
sites abroad ("LUKOIL PJSC" in Romania). Everyday words never match. No fuzzy
matching: a near miss goes to the log, not to the map. Owners' names come from
the facility sources and can be out of date; the page says which source.
"""

from __future__ import annotations

import argparse
import json
import re
import unicodedata
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import lists

DATA = Path(__file__).resolve().parents[2] / "public/data"
OUT = DATA / "resource_sanctions_v1.json"
LISTS = {
    "US": ("미국", "OFAC 특별지정 명단(SDN)", "https://sanctionslist.ofac.treas.gov/Home/SdnList"),
    "US_CONS": ("미국 일부 제한", "OFAC 비(非)SDN 통합 명단: 자금 조달·투자 등 일부 거래만 제한", "https://sanctionslist.ofac.treas.gov/Home/ConsolidatedList"),
    "EU": ("EU", "EU 통합 금융제재 명단", "https://data.europa.eu/data/datasets/consolidated-list-of-persons-groups-and-entities-subject-to-eu-financial-sanctions"),
    "GB": ("영국", "UK Sanctions List", "https://www.gov.uk/government/publications/the-uk-sanctions-list"),
    "CA": ("캐나다", "캐나다 자율 제재 통합 명단", "https://www.international.gc.ca/world-monde/international_relations-relations_internationales/sanctions/consolidated-consolide.aspx"),
    "AU": ("호주", "DFAT 통합 명단", "https://www.dfat.gov.au/international-relations/security/sanctions/consolidated-list"),
    "CH": ("스위스", "SECO 제재 명단", "https://www.seco.admin.ch/seco/en/home/Aussenwirtschaftspolitik_Wirtschaftliche_Zusammenarbeit/Wirtschaftsbeziehungen/exportkontrollen-und-sanktionen/sanktionen-embargos.html"),
    "UN": ("유엔", "안전보장이사회 통합 명단", "https://main.un.org/securitycouncil/en/content/un-sc-consolidated-list"),
}
LEGAL = re.compile(r"\b(?:public joint[- ]stock company|open joint[- ]stock company|closed joint[- ]stock company|joint[- ]stock company|limited liability company|public limited company|obshchestvo s ogranichennoi otvetstvennostyu|aktsionernoe obshchestvo|otkrytoe|publichnoe|private limited|sdn bhd|pte|pvt|pty|ltd|limited|llc|l l c|llp|lp|plc|pjsc|ojsc|jsc|cjsc|pao|oao|zao|ooo|ao|inc|incorporated|corp|corporation|co|company|gmbh|ag|sa|s a|spa|srl|nv|bv|ab|asa|oy|kft|dmcc|fze|fzc|fz|tbk|persero|pt|cv|the|group|holding|holdings)\b")


# How the lists' programmes name a country without its name. "ukr" is the EU's code for the Russia measures.
PROGRAMME = {"RUS": ["ukr", "russia", "ukraine", "russian"], "IRN": ["irn", "iran", "ifsr"], "BLR": ["blr", "belarus"], "MMR": ["mmr", "burma", "myanmar"], "SYR": ["syr", "syria"], "PRK": ["prk", "dprk"], "VEN": ["ven", "venezuela"], "CUB": ["cuba"], "ZWE": ["zimbabwe", "zwe"]}
# Everyday words that many unrelated firms carry: never enough.
GENERIC = {"atlas", "carbon", "resurs", "omega", "progress", "alliance energy", "energy", "ministry of energy", "ministry of defense", "ministry of national defence", "national development", "investment", "invest", "kristall", "vector", "vektor", "atlant", "titan", "monolit", "sirius", "status", "standard", "garant"}

# One company in the world goes by this name, checked by hand: counts wherever the site is.
KNOWN = {"evraz", "cnooc", "china national offshore oil", "china general nuclear power", "united wa state army", "zarubezhneft", "slavneft", "belorusneft"}

# Looked at by hand: shares only an abbreviation with a company of ours. "LLC UGMK" is the
# Southern Mining and Metallurgical Complex, not Ural Mining and Metallurgical (UMMC, also UGMK).
NAMESAKES = re.compile(r"Southern Mining and Metallurgical Complex", re.I)


def norm(name: str) -> str:
    text = "".join(c for c in unicodedata.normalize("NFKD", name) if not unicodedata.combining(c)).lower()
    text = re.sub(r"\([^)]*\)", " ", text).replace("&", " and ")
    text = " ".join(re.sub(r"[^0-9a-zЀ-ӿ一-鿿 ]+", " ", text.replace("'", "").replace(".", "")).split())
    return " ".join(LEGAL.sub(" ", text).split())


def parties(raw: str) -> List[Tuple[str, Optional[float]]]:
    """[("Rosneft", 51.0)] from "Rosneft [51%]; Other [49%]"."""
    out = []
    for part in re.split(r"[;/]", raw or ""):
        m = re.search(r"\[?\(?(\d+(?:\.\d+)?)\s*%\)?\]?", part)
        name = re.sub(r"\[[^\]]*\]|\((?:\d[^)]*%|USGS[^)]*)\)|\d+(?:\.\d+)?\s*%", " ", part).strip(" ,-")
        if name:
            out.append((" ".join(name.split()), float(m.group(1)) if m else None))
    return out


def facilities():
    """(id, iso, [(company, role, share)])"""
    path = DATA / "facility_owners_v1.json"
    found = json.loads(path.read_text(encoding="utf-8"))["facilities"] if path.exists() else {}
    wells = {}
    for path in sorted((DATA / "mine_facts").glob("???.json")):
        for i, r in json.loads(path.read_text(encoding="utf-8"))["facilities"].items():
            if r.get("owners") and i not in found:
                found[i] = r
            if r.get("operators"):
                wells[i] = [name for name, _ in r["operators"]]
    for path in sorted((DATA / "resource_monitor/countries").glob("*.json")):
        # The US and China keep owners in facility_details; their list rows are only stubs.
        whole = {k: v for part in (DATA / "resource_monitor/facility_details" / path.stem).glob("*.json") for k, v in json.loads(part.read_text(encoding="utf-8")).items()}
        for f in json.loads(path.read_text(encoding="utf-8")):
            f = {**f, **whole.get(f["id"], {})}
            got = [(n, "operator", None) for n, _ in parties(f.get("operator") or "")] + [(n, "operator", None) for n in wells.get(f["id"], [])]
            for o in f.get("owners") or []:
                got += [(n, "owner", o.get("share_pct") if o.get("share_pct") is not None else s) for n, s in parties(o["name"])]
            if not f.get("owners") and f["id"] in found:
                got += [(name, "owner", share) for name, share in found[f["id"]]["owners"]]
            got += [(n, "parent", s) for n, s in parties((f.get("detail") or {}).get("parents_raw") or "")]
            yield f["id"], f["country_iso3"], f["name"], got
    for path in sorted((DATA / "power_plants/countries").glob("*.json")):
        for p in json.loads(path.read_text(encoding="utf-8")):
            rows = [p, *p["units"]]
            got = []
            for key in ("operator", "owner", "parent"):
                for text in dict.fromkeys(r.get(key) for r in rows if r.get(key)):
                    got += [(n, key, s) for n, s in parties(text)]
            yield p["id"], path.stem, p["name"], got


def country_names() -> Dict[str, List[str]]:
    c = json.loads((Path(__file__).resolve().parents[1] / "commodity_reports/config/countries.json").read_text(encoding="utf-8"))["countries"]
    out = {iso: [x["name"].lower(), *(a.lower() for a in x.get("aliases") or [])] for iso, x in c.items()}
    out.setdefault("PRK", []).extend(["north korea", "korea, north", "democratic people's republic of korea"])
    out.setdefault("SYR", []).extend(["syria", "syrian arab republic"])
    out.setdefault("BLR", []).append("belarus")
    out.setdefault("MMR", []).extend(["burma", "myanmar"])
    out.setdefault("RUS", []).append("russia")
    out.setdefault("IRN", []).append("iran")
    out.setdefault("VEN", []).append("venezuela")
    out.setdefault("CUB", []).append("cuba")
    return out


def build(read: Dict[str, Tuple[List[Dict[str, Any]], Optional[str]]]) -> Tuple[Dict[str, Any], List[str]]:
    names = country_names()
    index: Dict[str, List[Tuple[str, Dict[str, Any]]]] = defaultdict(list)
    sdn = {e["ref"] for e in read.get("US", ([], None))[0]}
    for key, (entries, _) in read.items():
        for e in entries:
            if key == "US_CONS" and e["ref"] in sdn or NAMESAKES.search(" ".join(e["names"])):
                continue
            for n in {norm(x) for x in e["names"]}:
                if len(n) >= 3:
                    index[n].append((key, e))
    def agrees(n: str, e: Dict[str, Any], iso: str) -> bool:
        said = lambda text: any(re.search(rf"(?<![a-z]){re.escape(a)}(?![a-z])", text) for a in [*names.get(iso, []), *PROGRAMME.get(iso, [])])  # noqa: E731
        if any(said(c.lower()) for c in e["countries"]):
            return True
        # Many entries give no address; the programme then says which country, but a one-word name needs more.
        return not any(e["countries"]) and said((e["programme"] or "").lower()) and (len(n.split()) >= 2 or len(n) >= 8)

    all_sites = [(fid, iso, fname, [(raw, role, share, norm(raw)) for raw, role, share in got]) for fid, iso, fname, got in facilities()]
    companies: Dict[str, Dict[str, Any]] = {}
    checked: Dict[str, str] = {}  # the name as our sources write it -> normalised, once a home country agreed
    for _, iso, _, got in all_sites:
        for raw, _, _, n in got:
            if n in GENERIC or raw in checked:
                continue
            ok = [(k, e) for k, e in index.get(n, []) if n in KNOWN or agrees(n, e, iso)]
            if not ok:
                continue
            checked[raw] = n
            on = companies.setdefault(n, dict(name=raw, on={}))["on"]
            # One hop over the lists' own aliases: "SUEK" here is "Siberian Coal Energy Company" there.
            more = [(k, e) for _, x in ok for a in {norm(y) for y in x["names"]} if len(a) >= 4 and a not in GENERIC for k, e in index.get(a, []) if agrees(a, e, iso)]
            for k, e in ok + more:
                on.setdefault(k, [e["names"][0], e["date"], e["programme"]])
    sites: Dict[str, List[List[Any]]] = {}
    log = []
    for fid, iso, fname, got in all_sites:
        rows: Dict[str, List[Any]] = {}
        for raw, role, share, n in got:
            # Abroad, only the very same written name counts ("LUKOIL PJSC" in Romania).
            if n not in companies or not (raw in checked):
                if n in index:
                    e = index[n][0]
                    log.append(f"not taken: {raw} ({iso}) ~ {e[0]} {e[1]['names'][0]} {e[1]['countries'][:2]}")
                continue
            prev = rows.setdefault(n, [n, [], None])
            if role not in prev[1]:
                prev[1].append(role)
            if share is not None:
                prev[2] = max(prev[2] or 0, share)
        if rows:
            sites[fid] = list(rows.values())
    ids = {n: i for i, n in enumerate(sorted(companies))}
    return dict(
        schema_version="resource_sanctions_v1", generated_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        lists={k: dict(ko=v[0], title=v[1], url=v[2], read=k in read, as_of=read[k][1] if k in read else None, entities=len(read[k][0]) if k in read else None) for k, v in LISTS.items()},
        companies=[companies[n] for n in sorted(companies)],
        sites={f: [[ids[n], roles, share] for n, roles, share in rows] for f, rows in sorted(sites.items())}), log


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", type=Path)
    ap.add_argument("--log", type=int, default=60)
    args = ap.parse_args()
    read = {}
    old = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else None
    for key in LISTS:
        try:
            data = (args.raw / key).read_bytes() if args.raw else lists.fetch(lists.SOURCES[key][0])
            entries, as_of = lists.READ[key](data)
            before = (old or {}).get("lists", {}).get(key, {}).get("entities") or 0
            if len(entries) < max(50, before * 0.6):
                raise ValueError(f"only {len(entries)} entities (was {before})")
            read[key] = (entries, as_of)
            print("read", key, len(entries), as_of)
        except Exception as exc:  # noqa: BLE001
            print("NOT READ", key, type(exc).__name__, exc)
    if len(read) < len(LISTS) and old:
        # Half a picture would silently clear companies: keep yesterday's file.
        raise SystemExit("a list could not be read; the published file stays as it is")
    doc, log = build(read)
    OUT.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print("companies", len(doc["companies"]), "sites", len(doc["sites"]))
    print("\n".join(sorted(set(log))[: args.log]))


if __name__ == "__main__":
    main()
