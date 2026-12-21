"""Russian company identities and separate evidence for non-geocoded operations."""
from company_records import company
import russia_locations
from fetch_gem import GLEIF, RUS_GLEIF
from usgs import EXCLUDED, PRODUCT, equity, read, table

OUTPUT = "russia_supply.json"
# Reuse the same Rusal LEI as the African bauxite operations.
RUSAL = "213800WNO9IQTTI4PG55"
DIRECTORY = {**RUS_GLEIF, RUSAL: GLEIF[RUSAL]}
ALIASES = {name: lei for lei, pin in DIRECTORY.items() for name in pin["names"]}
if len(ALIASES) != sum(len(pin["names"]) for pin in DIRECTORY.values()):
    raise ValueError("Ambiguous Russian legal name")


def connections(shard, summary, parse_owners):
    # Preserve roles and names. The facility or table record holds any literal share.
    assets, rows = {}, {}
    for site in sorted(shard, key=lambda s: s["id"]):
        links = {}
        parent = site.get("detail", {}).get("parents_raw")
        for role, names in (("operator", [{"name": site["operator"]}]),
                            ("owners", site["owners"]), ("reported_parents", parse_owners(parent))):
            matched = {p["name"]: ALIASES[p["name"]] for p in names or [] if p["name"] in ALIASES}
            if matched:
                links[role] = matched
        if links:
            assets[site["id"]] = links
    for product in summary.values():
        for ref in product["facility_refs"]:
            operator = ALIASES.get(ref["operator"])
            owners = {o["name"]: ALIASES[o["name"]] for o in ref.get("equity", {}).get("owners", [])
                      if o["name"] in ALIASES}
            if operator or owners:
                rows[ref["row"]] = dict(operator_lei=operator, owner_leis=owners, linked_id=ref["linked_id"])
    return dict(facility_links=assets, yearbook_links=rows)


def evidence(cache):
    lines = read(cache, "myb_reports").splitlines()
    for n, text in [(4470, "OOO Udokanskaya Med’, which was a subsidiary of USM Holding Co."),
                    (4490, "shipped to the OAO Solikamskiy Magnesium Plant (SMZ)"),
                    (4491, "extract rare earth elements, niobium, and titanium")]:
        if text not in lines[n-1] or EXCLUDED.search(lines[n-1]):
            raise ValueError(("Review USGS Russia report", n))
    records = {r["Global Entry"]: r for r in table(cache, "myb_sites")
               if r["USGS Facility ID"] in ("RUS0200", "RUS0067")}
    if any(EXCLUDED.search(str(r)) for r in records.values()):
        raise ValueError("Review Russian facility sources")
    # The link to rare earths is in the text, not the magnesium row or its capacity.
    smz = records["FAC_RUS0200_01"]
    if (smz[PRODUCT] != "Magnesium" or smz["Facility Name"] != "Plant in Solikamsk"
            or smz["Major Operating Company"] != "OAO Solikamskiy Magnesium Plant (SMZ)"):
        raise ValueError("Review SMZ")
    processing = dict(facility_id="RUS0200", row=smz["Global Entry"], source_key="myb_sites",
                      operator=smz["Major Operating Company"], location_text=smz["Location Description"],
                      year=2024, owners=equity(smz), commodity="rare_earths", feedstock="Loparite concentrate",
                      activity="extraction during chemical and metallurgical processing",
                      evidence=dict(source_key="myb_reports", lines=[4490, 4491]))
    ids = ["FAC_RUS0067_01", "FAC_RUS0067_02"]
    if any(equity(records[k]) != equity(records[ids[0]]) for k in ids):
        raise ValueError("Review Udokan owners")
    review = dict(facility_id="RUS0067", reason="conflicting_sources", year=2024,
                  facility_table=dict(source_key="myb_sites", rows=ids, owners=equity(records[ids[0]])),
                  report=dict(source_key="myb_reports", line=4470, parent="USM Holding Co."))
    return dict(processing_references=[processing], equity_review=[review])


# Editorial review links only. No automatic ownership, boundary or position edits.
CASPIAN = "https://old.adilet.zan.kz/rus/docs/Z020000356_"
REVIEW_REFERENCES = {
    "gem-goget:L100000312326": ("Korchagin", "offshore", "operator_sector_statement",
        "https://www.lukoil.com/PressCenter/Pressreleases/Pressrelease/lukoil-begins-exporting-oil-from-yu-korchagin",
        "Yuri Korchagin"),
    "gem-goget:L100000313933": ("Tsentralnoye", "offshore", "joint_development_protocol",
        CASPIAN, "Protocol articles 2 and 4"),
    "gem-goget:L100000313934": ("Imashevskoye", "onshore", "cross_border_exploration_agreement",
        "https://old.adilet.zan.kz/eng/docs/P1000001346", "Imashevskoye agreement"),
    "gem-goget:L100000318575": ("Khvalynskoye", "offshore", "joint_development_protocol",
        CASPIAN, "Protocol articles 2 and 5"),
    "gem-goget:L100000318923": ("Kruzenshternskoye (onshore)", "onshore", "shoreline_conflict",
        None, None),
    "gem-gcmt:M5660": ("Konyukhtinskaya-South", "unknown", "missing_coordinates", None, None),
}


def location_review(shard):
    pending = {}
    for site in shard:
        if site["geo_check"] not in ("mismatch", None):
            continue
        fid = site["id"]
        name, setting, reason, url, locator = REVIEW_REFERENCES[fid]
        if (not site["name"].startswith(name + " ") or site["location"]["setting"] != setting
                or (site["geo_check"] is None) != (reason == "missing_coordinates")):
            raise ValueError(("Review changed location evidence", fid))
        pending[fid] = dict(reason=reason, reference=url, locator=locator, checked="2026-12-21")
    if pending.keys() != REVIEW_REFERENCES.keys():
        raise ValueError("Refresh Russian location references")
    return dict(sorted(pending.items()))


def generate(cache, shard, summary, parse_owners, world, display, cross):
    return dict(version=1, country_iso3="RUS", companies={k: company(cache, k, DIRECTORY) for k in DIRECTORY},
                **russia_locations.build(cache, shard, world, display, cross),
                location_review=location_review(shard), **connections(shard, summary, parse_owners), **evidence(cache))


def validate(data, shard, summary, parse_owners):
    if data["country_iso3"] != "RUS" or data["version"] != 1 or data["companies"].keys() != DIRECTORY.keys():
        raise ValueError("Russia companies")
    russia_locations.validate(data, shard)
    if data["location_review"] != location_review(shard):
        raise ValueError("Russia location evidence")
    for lei, c in data["companies"].items():
        if (c["legal_name"] != DIRECTORY[lei]["legal_name"] or c["legal_address_country"] != "RU"
                or (c.get("relationship_review") and c["ultimate_accounting_parent"])):
            raise ValueError(lei)
    for key, expected in connections(shard, summary, parse_owners).items():
        if data[key] != expected:
            raise ValueError(key)
    review, = data["equity_review"]
    refs = [r for p in summary.values() for r in p["facility_refs"] if r["id"] == review["facility_id"]]
    if (sorted(r["row"] for r in refs) != review["facility_table"]["rows"]
            or any("equity" in r or r.get("equity_review") != review["reason"] for r in refs)):
        raise ValueError("Udokan ownership review")
