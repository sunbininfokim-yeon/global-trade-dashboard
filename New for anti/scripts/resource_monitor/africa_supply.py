"""Dated project evidence and exact company identifiers. No implied control or geocoding."""
import html
import json
import re

from fetch_gem import GLEIF, SOURCES, project_rows, verify
from regional import AFRICA
from usgs import EXCLUDED, read

OUTPUT = "africa_supply.json"
ALIASES = {name: lei for lei, pin in GLEIF.items() for name in pin["names"]}
if len(ALIASES) != sum(len(pin["names"]) for pin in GLEIF.values()):
    raise ValueError("Ambiguous company alias")


def raw(cache, key):
    content = (cache / SOURCES[key]["public_file"]).read_bytes()
    verify(key, content)
    return content


def company(cache, lei):
    key = "gleif_" + lei
    record = json.loads(raw(cache, key + "_entity"))["data"]
    parent = json.loads(raw(cache, key + "_ultimate"))["data"]["attributes"]
    attributes = record["attributes"]
    entity, reg = attributes["entity"], attributes["registration"]
    links = record["relationships"]["ultimate-parent"]["links"]
    if (record["id"] != lei or entity["legalName"]["name"] != GLEIF[lei]["legal_name"]
            or reg["status"] == "DUPLICATE" or SOURCES[key + "_ultimate"]["url"] not in links.values()):
        raise ValueError(lei)
    out = dict(legal_name=entity["legalName"]["name"], jurisdiction=entity["jurisdiction"],
               legal_address_country=entity["legalAddress"]["country"],
               headquarters_country=entity["headquartersAddress"]["country"],
               entity_status=entity["status"], registration_status=reg["status"],
               updated=reg["lastUpdateDate"], ultimate_accounting_parent=None,
               reporting_exception=None, sources=[key + "_entity", key + "_ultimate"])
    if "relationship" in parent:
        r = parent["relationship"]
        if (r["startNode"] != {"id": lei, "type": "LEI"} or r["endNode"]["type"] != "LEI"
                or r["endNode"]["id"] not in GLEIF or r["status"] != "ACTIVE"
                or r["type"] != "IS_ULTIMATELY_CONSOLIDATED_BY" or parent["validTo"]
                or parent["registration"]["status"] != "PUBLISHED"):
            raise ValueError(lei)
        out["ultimate_accounting_parent"] = dict(lei=r["endNode"]["id"], periods=r["periods"],
                                                 updated=parent["registration"]["lastUpdateDate"])
    elif (parent["lei"] == lei and parent["category"] == "ULTIMATE_ACCOUNTING_CONSOLIDATION_PARENT"
          and not parent["validTo"]):
        out["reporting_exception"] = parent["reason"]
    else:
        raise ValueError(lei)
    return out


def projects(cache, cross):
    country = None
    for row in project_rows(raw(cache, "africa_projects")):
        cells = [html.unescape(re.sub(r"<.*?>", "", v)).strip()
                 for v in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
        if not cells:
            continue
        graphite = "fs20243029-t01_th_" in row
        if graphite:
            # Uganda appears in the second column of an otherwise blank heading row.
            if len([v for v in cells if v]) == 1:
                country, = [v for v in cells if v]
                continue
            name, operator, _, _, stage = cells[:5]
        else:
            country, name, operator, _, _, stage, _ = cells
        if cross[country] not in AFRICA or not name or not operator or not stage:
            raise ValueError(cells)
        yield dict(country_iso3=cross[country], commodity="graphite" if graphite else "rare_earths",
                   name=name, operator=operator, stage_raw=stage, publication="2024-10",
                   source_key="africa_projects", table=1 if graphite else 3)


# The yearbook's later descriptions are separate from the 2024 fact sheet.
EVENTS = (
    (3729, "NAM", "Etango‑8", "uranium_ore", "construction_started", "Bannerman Energy Ltd.", 2024),
    (3729, "NAM", "Tumas", "uranium_ore", "construction_started", "Reptile Mineral Resources and Exploration Pty Ltd.", 2024),
    (3729, "NAM", "Koppies Project", "uranium_ore", "infill_drilling", "Elevate Uranium Ltd.", 2024),
    (3729, "NAM", "Norasa Uranium Project", "uranium_ore", "infill_drilling", "Valencia Uranium Pty Ltd.", 2024),
    (3693, "MOZ", "Ancuabe", "graphite", "inactive", "GK Ancuabe Graphite Mine S.A.", 2024),
    (3693, "MOZ", "Balama", "graphite", "interruption", "Syrah Resources Ltd.", 2024),
    (5401, "TZA", "Lindi Jumbo", "graphite", "production_started", "Lindi Jumbo Ltd.", 2024),
    (6187, "ZWE", "Arcadia Mine", "lithium", "production_started", "Zhejiang Huayou Cobalt Co. Ltd.", 2023),
    (6187, "ZWE", "Sabi Star Mine", "lithium", "commissioned", "Shenzhen Chengxin Lithium Group Co. Ltd.", 2023),
    (6187, "ZWE", "Bikita Mine", "lithium", "expansion", "Sinomine Rare Metals Resources Co. Ltd.", 2023),
    (6187, "ZWE", "Sandawana Mine", "lithium", "mining_started", "Kuvimba Mining House (Pvt.) Ltd.", 2023),
)


def events(cache):
    lines = read(cache, "myb_reports").splitlines()
    for n, iso, name, product, event, participant, year in EVENTS:
        line = lines[n-1]
        if name not in line or participant not in line or str(year) not in line or EXCLUDED.search(line):
            raise ValueError(name)
        yield dict(source_key="myb_reports", line=n, country_iso3=iso, name=name, commodity=product,
                   year=year, event=event, participant=participant,
                   participant_country="CHN" if participant + " of China" in line else None)


def reported_output(cache):
    # Preserve combined reporting scopes and product forms that cannot be assigned
    # to any one table row (e.g. three copper ore rows for Kansanshi).
    lines = read(cache, "myb_reports").splitlines()
    specs = [
        (1326, "COD", "Tenke Fungurume and Kisanfu", "combined", ["COD0011", "COD0140"],
         r"combined output at the TFM and KFM was ([\d,]+) t of copper and ([\d,]+) t of cobalt in hydroxide "
         r"compared with ([\d,]+) t of copper and ([\d,]+) t of cobalt in 2023",
         ["Copper", "Cobalt in hydroxide", "Copper", "Cobalt"]),
        (1329, "COD", "Kamoto Copper Co.", "operator", [],
         r"In 2024, Kamoto produced ([\d,]+) t of refined copper and ([\d,]+) t of cobalt in hydroxide "
         r"compared with ([\d,]+) t of refined copper and ([\d,]+) t of cobalt in 2023",
         ["Refined copper", "Cobalt in hydroxide", "Refined copper", "Cobalt"]),
        (6150, "ZMB", "Kansanshi Mine", "mine", ["ZMB0033"],
         r"The Kansanshi Mine produced ([\d,]+) t of copper concentrates", ["Copper concentrates"]),
    ]
    for n, iso, label, scope, ids, pattern, forms in specs:
        line = lines[n-1]
        match = re.search(pattern, line)
        if not match or "2024" not in line or EXCLUDED.search(line) or len(match.groups()) != len(forms):
            raise ValueError(label)
        metrics = [dict(kind="production", commodity=product, year=year, basis=form, unit="t",
                        value=int(number.replace(",", "")), source_key="myb_reports", line=n)
                   for (year, product), form, number in zip(
                       [(2024, "copper"), (2024, "cobalt"), (2023, "copper"), (2023, "cobalt")],
                       forms, match.groups())]
        yield dict(country_iso3=iso, name=label, scope=scope, usgs_ids=ids, metrics=metrics)


def connections(summary, shards, parse_owners):
    # Keys point to the original facility row. Do not combine parallel entries or sum stakes.
    rows, parents, pending = {}, {}, []
    for iso in AFRICA:
        for product in summary[iso].values():
            for ref in product["facility_refs"]:
                owners = ref.get("equity", {}).get("owners", [])
                operator = ALIASES.get(ref["operator"])
                mapped = {o["name"]: ALIASES[o["name"]] for o in owners if o["name"] in ALIASES}
                if operator or mapped:
                    rows[ref["row"]] = dict(operator_lei=operator, owner_leis=mapped, linked_id=ref["linked_id"])
        for site in sorted(shards.get(iso, []), key=lambda f: f["id"]):
            if site["facility_type"] not in ("oil_gas_field", "ore_mine"):
                continue
            if iso == "NGA" and site["facility_type"] == "oil_gas_field" and site["geo_check"] is None:
                pending.append(site["id"])
            reported = parse_owners(site.get("detail", {}).get("parents_raw"))
            if reported:
                parents[site["id"]] = [dict(item, lei=ALIASES.get(item["name"])) for item in reported]
    return dict(yearbook_links=rows, gem_reported_parents=parents, nga_fields_without_coordinates=pending)


def generate(cache, cross, summary, shards, parse_owners):
    return dict(version=1, companies={lei: company(cache, lei) for lei in GLEIF},
                projects=list(projects(cache, cross)), events=list(events(cache)),
                reported_output=list(reported_output(cache)),
                **connections(summary, shards, parse_owners))


def validate(data, summary, shards, parse_owners):
    if data["version"] != 1 or data["companies"].keys() != GLEIF.keys():
        raise ValueError("Company directory")
    for lei, c in data["companies"].items():
        parent = c["ultimate_accounting_parent"]
        if (c["legal_name"] != GLEIF[lei]["legal_name"] or bool(parent) == bool(c["reporting_exception"])
                or (parent and (parent["lei"] == lei or parent["lei"] not in GLEIF))
                or c["sources"] != [f"gleif_{lei}_{part}" for part in ("entity", "ultimate")]
                or any(SOURCES[k]["license"] != "CC0-1.0" for k in c["sources"])):
            raise ValueError(lei)
    for key, expected in connections(summary, shards, parse_owners).items():
        if data[key] != expected:
            raise ValueError(key)
    for group in data["reported_output"]:
        refs = summary[group["country_iso3"]]["copper"]["facility_refs"]
        if (group["scope"] not in ("combined", "mine", "operator")
                or not set(group["usgs_ids"]) <= {ref["id"] for ref in refs}
                or (group["scope"] == "combined" and len(group["usgs_ids"]) < 2)):
            raise ValueError(group["name"])
        for m in group["metrics"]:
            if (m["source_key"] != "myb_reports" or m["unit"] != "t" or not m["basis"]
                    or m["year"] not in (2023, 2024) or type(m["value"]) is not int or m["value"] < 0):
                raise ValueError(group["name"])
    for item in data["projects"] + data["events"]:
        if item["country_iso3"] not in AFRICA or "location" in item or item["source_key"] not in {
                "africa_projects", "myb_reports"}:
            raise ValueError(item)
