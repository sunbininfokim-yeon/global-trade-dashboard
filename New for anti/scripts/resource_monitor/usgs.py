"""USGS CC0 publications. Never distribute a country total among sites."""
import csv
import re
from collections import Counter
from io import StringIO

from fetch_gem import SOURCES, verify
from metals import EXTRA_PRODUCTS, PRODUCTS
from regional import SUMMARY_REGIONS, AFRICA, OCEANIA, MENA, SEA, CIS, UKRAINE, MONGOLIA, NORTH_AMERICA, NORTHEAST_ASIA, SOUTH_ASIA, EUROPE
from oceania_links import YEARBOOK_LINKS as PACIFIC_LINKS
from latin_america import YEARBOOK_LINKS
from africa import YEARBOOK_LINKS as AFRICAN_LINKS
from russia import YEARBOOK_LINKS as RUSSIAN_LINKS
from cis import YEARBOOK_LINKS as CIS_LINKS
from ukr_mng import YEARBOOK_LINKS as UKR_MNG_LINKS
from north_america import YEARBOOK_LINKS as NORTH_AMERICAN_LINKS
from northeast_asia import YEARBOOK_LINKS as NORTHEAST_ASIA_LINKS, mcs_quota, quota_stages
from south_asia import YEARBOOK_LINKS as SOUTH_ASIAN_LINKS
from southeast_asia import YEARBOOK_LINKS as SOUTHEAST_ASIAN_LINKS
from europe import YEARBOOK_LINKS as EUROPEAN_LINKS

COUNTRY = "Country (Short Form) or Locality"
PRODUCT = "Level 2 (Commodity)"
MYB = {k.title(): k for k in PRODUCTS}
MYB.update({"Rare earths": "rare_earths", "Platinum-group metals": "platinum"})
MCS = {k.upper(): v for k, v in MYB.items()}
MCS.update({"BAUXITE AND ALUMINA": "bauxite", "GRAPHITE (NATURAL)": "graphite"})
NATIONAL_PRODUCTS = (*PRODUCTS, "iron_ore", "steel")
SCOPE = set().union(*SUMMARY_REGIONS.values()) | {"SAU"}
# The yearbook volume has no United States chapter. The commodity summaries give five years in their own table.
# Scrap recovery, pig iron and alumina stay out, as for other countries. A row that the world table repeats is read once.
US_SALIENT = {
    "ALUMINUM": ["Production: Primary"], "BAUXITE AND ALUMINA": ["Production, mine"], "CHROMIUM": ["Production: Mine"],
    "COBALT": ["Production: Mine"], "COPPER": ["Production: Mine, recoverable", "Production, Refinery: Primary (from ore)"],
    "GOLD": ["Production: Mine", "Refinery: Primary"], "GRAPHITE (NATURAL)": ["Production, mine"],
    "IRON AND STEEL": ["Raw steel production"], "IRON ORE": ["Production: Iron ore"],
    "LEAD": ["Production: Mine, lead in concentrates", "Production: Primary refinery"], "LITHIUM": ["Production"],
    "MANGANESE": ["Production, mine"], "NICKEL": ["Production: Mine", "Production: Refinery, byproduct"],
    "PLATINUM-GROUP METALS": ["Mine production: Palladium", "Mine production: Platinum"],
    "RARE EARTHS": ["Production: Mineral concentrates", "Production: Compounds and metals"],
    "SILVER": ["Production: Mine", "Production: Refinery: Primary"],
    "ZINC": ["Production: Mine, zinc in concentrates", "Production: Refined zinc,"],
}
# Withheld and nil are what the source prints. Neither becomes a number.
NOT_PUBLISHED = {"W": "withheld", "—": "nil"}
# South Asia and Europe also keep NA, for production and for reserves.
MARKS = {**NOT_PUBLISHED, "NA": "not_available"}
MARKED = SOUTH_ASIA + EUROPE
NATIONAL_MYB = {**MYB, "Iron ore": "iron_ore", "Raw steel": "steel"}
NATIONAL_MCS = {**MCS, "IRON ORE": "iron_ore", "IRON AND STEEL": "steel"}
EXCLUDED = re.compile(r"S&P|spglobal|snl\.com|woodmac|wood mackenzie|rystad|enverus|openstreetmap|"
                      r"tradedatamonitor|trade data monitor|globaltradetracker|global trade tracker|"
                      r"fastmarkets|bloomberg|lseg\.com|refinitiv|crugroup|\.cru\.com|ihsmarkit", re.I)
# Distinct USGS IDs may be subunits of the same ICMM group. Never collapse these rows.
LINKS = {
    **YEARBOOK_LINKS,
    **AFRICAN_LINKS,
    **RUSSIAN_LINKS,
    **PACIFIC_LINKS,
    **CIS_LINKS,
    **UKR_MNG_LINKS,
    **NORTH_AMERICAN_LINKS,
    **NORTHEAST_ASIA_LINKS,
    **SOUTH_ASIAN_LINKS,
    **SOUTHEAST_ASIAN_LINKS,
    **EUROPEAN_LINKS,
    "SAU0013": ("Al Ba'itha Mine", "07911", "Al Ba’itha"),
    "SAU0012": ("Az Zabirah Mine", "22692", "Zabirah Mine"),
    "SAU0036": ("Jabal Sayid Mine", "08349", "Jabal Sayid"),
    "SAU0051": ("Al Amar Mine", "14116", "Al Amar"),
    "SAU0052": ("Ad Duwayhi Mine", "15280", "Ad Duwayhi"),
    "SAU0055": ("Bulghah Mine", "14624", "Bulghah"),
    "SAU0056": ("Mahd Adh-Dahab Mine", "06079", "Mahd Adh Dhahab"),
    "SAU0129": ("Sukhaybarat Mine", "14177", "Sukhaybarat"),
    "QAT0001": ("Smelter in Mesaieed Industrial City", "18190", "Qatalum Smelter"),
    "IRN0014": ("Jajarm Mine", "22716", "Jajarm bauxite"),
    "IRN0003": ("Arak Aluminium Smelter", "18870", "Arak Smelter"),
    "IRN0131": ("Sungun copper complex", "13837", "Sungun"),
    "IRN0133": ("Meiduk copper complex", "13654", "Miduk"),
    "IRN0141": ("Refinery in Sarcheshmeh copper complex", "13812", "Sar Chesmeh refinery"),
    "MAR0072": ("Hajar polymetallic mine", "13422", "Douar Hajar (Guemassa)"),
    "MAR0105": ("Imiter Mine", "13540", "Imiter"),
    "MAR0107": ("Zgounder Mine", "13932", "Zgounder"),
    "EGY0067": ("Sukari Gold Mine", "08850", "Sukari"),
    "MAR0055": ("Bou-Azzer Mine", "07457", "Bou Azzer"),
    "IDN0046": ("Sorowako Mine", "08824", "Sorowako"),
    "IDN0047": ("Smelter in Sorowako", "08824", "Sorowako"),
    "IDN0048": ("Batu Hijau Mine", "07983", "Batu Hijau"),
    "IDN0049": ("Grasberg minerals district", "08280", "Grasberg"),
    "IDN0058": ("Smelter in Pomalaa", "18181", "Pomalaa Smelter"),
    "IDN0079": ("Martabe Mine", "08500", "Martabe"),
    "IDN0083": ("Gosowong (Toguraci) Mine", "13480", "Gosowong"),
    "IDN0086": ("Tujuh Bukit Mine", "08888", "Tujuh Bukit"),
    "IDN0104": ("Mine in Pomalaa", "22370", "Pomalaa"),
    "IDN0108": ("Kawasi Mine", "21992", "Kawasi"),
    "IDN0110": ("Timah Nickel Mine", "19881", "Timah Nickel"),
    "LAO0020": ("Sepon Mine", "08778", "Sepon"),
    "MYS0031": ("Mine in Penjom", "08648", "Penjom"),
    "PHL0032": ("Rio Tuba nickel mine", "21712", "Coral Bay Smelter"),
    "PHL0033": ("Taganito Mine", "22553", "Taganito (Claver)"),
    "PHL0034": ("Coral Bay nickel high-pressure acid-leach (HPAL) plant", "21712", "Coral Bay Smelter"),
    "PHL0037": ("Didipio copper-gold mine", "08148", "Didipio"),
    "PHL0044": ("Masbate gold mine", "13647", "Masbate"),
    "PHL0145": ("Taganito nickel high-pressure acid-leach (HPAL) plant", "22553", "Taganito (Claver)"),
    "PHL0146": ("Taganito nickel high-pressure acid-leach (HPAL) plant", "22553", "Taganito (Claver)"),
}
# Require an exact, unique statement in the reviewed release. No text proximity matching.
# (USGS ID, commodity, facility name, operator/site scope, unit, basis, years in text, pattern)
EVIDENCE = [
    ("SAU0036", "copper", "Jabal Sayid Mine", "operator", "t",
     "Ma'aden Barrick Copper Co. / copper concentrates (Cu content)",
     [2024], r"Ma'aden Barrick Copper Co\., the leading copper producer in the country, produced ([\d,]+) t of copper concentrates \(Cu content\) in 2024"),
    ("PHL0037", "gold", "Didipio copper-gold mine", "operator", "kg", "OceanaGold (Philippines) / mined gold",
     [2024], r"top three mined gold producers[^\n]*?OceanaGold \(Philippines\) Inc\. with ([\d,]+) kg"),
    ("PHL0044", "gold", "Masbate gold mine", "operator", "kg", "Filminera Resources / mined gold",
     [2024], r"top three mined gold producers were the Filminera Resources Corp\. with ([\d,]+) kg"),
    ("PHL0044", "silver", "Masbate gold mine", "operator", "kg", "Filminera Resources / mined silver",
     [2024], r"Mined silver production increased[^\n]*?Filminera Resources Corp\., ([\d,]+) kg"),
    ("PHL0042", "gold", "Maco gold mine", "operator", "kg", "Apex Mining / mined gold",
     [2024], r"top three mined gold producers[^\n]*?Apex Mining Co\., Inc\. with ([\d,]+) kg"),
    ("PHL0042", "silver", "Maco gold mine", "operator", "kg", "Apex Mining / mined silver",
     [2024], r"Mined silver production increased[^\n]*?Apex Mining Co\., Inc\., ([\d,]+) kg"),
    ("PHL0053", "silver", "Balabag gold-silver mine", "operator", "kg", "TVI Resource Development / mined silver",
     [2024], r"Mined silver production increased[^\n]*?TVI Resource Development Philippine Inc\., which produced ([\d,]+) kg"),
    ("RUS0067", "copper", "Udokanskoye Mine", "project", "t", "Udokan GOK / Copper concentrate",
     [2024], r"The GOK at the deposit was inaugurated in September 2023 and in 2024 produced ([0-9,]+) t of copper concentrate"),
    ("COD0010", "copper", "Mutanda Mine", "project", "t", "Mutanda mine and refinery / Copper",
     [2024, 2023], r"Copper production at Mutanda decreased to ([0-9,]+) t in 2024 from ([0-9,]+) t in 2023"),
    ("COD0010", "cobalt", "Mutanda Mine", "project", "t", "Mutanda mine and refinery / Cobalt",
     [2024, 2023], r"Copper production at Mutanda decreased[^.]+?in 2023 and cobalt production decreased to ([0-9,]+) t from ([0-9,]+) t"),
    ("ZMB0019", "copper", "Sentinel Mine", "mine", "t", "Sentinel Mine / Copper",
     [2024], r"Copper production at the Sentinel Mine was ([0-9,]+) metric tons [(]t[)] in 2024"),
    ("ZMB0033", "copper", "Kansanshi Mine", "mine", "t", "Kansanshi Mine / Copper cathode",
     [2024], r"The Kansanshi Mine produced [0-9,]+ t of copper concentrates and ([0-9,]+) t of copper cathode"),
    ("COD0031", "copper", "Kakula-Kamoa Copper Complex", "project", "t", "Kamoa-Kakula complex / Copper in concentrate",
     [2024], r"produced ([0-9,]+) t of copper in concentrate at the Kamoa-Kakula Copper Complex in 2024"),
    ("ARG0049", "lithium", "Salar del Cauchari-Olaroz Mine (Salar del Cauchari-Olaroz Project)",
     "project", "t", "Salar del Cauchari-Olaroz project / Lithium carbonate", [2024],
     r"In 2024, Argentina’s lithium carbonate production[^\n]+?Salar del Cauchari-Olaroz project in Jujuy Province\. The project,[^\n]+?by producing ([\d,]+) t of lithium carbonate"),
    ("MAR0055", "cobalt", "Bou-Azzer Mine", "mine", "t", "Cobalt-nickel-gold ore (gross weight)",
     [2024], r"CTT produced ([\d,]+) t of cobalt-nickel-gold ore \(gross weight\) at the Bou-Azzer Mine"),
    ("MAR0056", "cobalt", "Guemassa polymetallic plant", "refinery", "t", "Cobalt metal",
     [2024, 2023], r"Guemassa Metallurgical Complex to produce ([\d,]+) t of cobalt metal in 2024 compared with ([\d,]+) t in 2023"),
    ("MYS0067", "rare_earths", "Lynas Advanced Materials Plant (LAMP)", "operator", "t",
     "Lynas Malaysia / rare-earth oxide (REO) production", [2024, 2023],
     r"Lynas Malaysia was the largest producer of separated rare earths outside of China\. In 2024, the company’s REO production decreased to ([\d,]+) t from ([\d,]+) t in 2023"),
    ("KOR0079", "zinc", "Seokpo smelter", "operator", "t", "Young Poong / zinc smelter production", [2024, 2023],
     r"production in 2024 decreased to about [\d,]+ t from [\d,]+ t in 2023[^\n]+?Young Poong, which produced ([\d,]+) t in 2024, down from ([\d,]+) t in 2023"),
    ("EGY0067", "gold", "Sukari Gold Mine", "mine", "kg", "Mined gold", [2024],
     r"Sukari gold mine, which produced ([\d,]+) kg in 2024"),
    ("IDN0049", "copper", "Grasberg minerals district", "operator", "t", "PT–FI / copper output",
     [2024, 2023], r"PT–FI’s copper output continued to increase to ([\d,]+) t in 2024 from ([\d,]+) t in 2023"),
    ("IDN0049", "gold", "Grasberg minerals district", "operator", "t", "PT–FI / gold production",
     [2024, 2023], r"PT–FI’s copper output[^\n]+?Gold production decreased to ([\d,]+) t in 2024 from ([\d,]+) t in 2023"),
    ("PHL0037", "copper", "Didipio copper-gold mine", "operator", "t", "OGPI / mined copper (Cu content)",
     [2024], r"operated the Didipio copper-gold mine[^\n]+?However mined copper \(Cu content\) decreased by 13% to ([\d,]+) t"),
]


def read(cache, key):
    src = SOURCES[key]
    raw = (cache / src["public_file"]).read_bytes()
    verify(key, raw)
    if src["license"] != "CC0-1.0":
        raise ValueError(key + " licensing review required")
    return raw.decode("cp1252" if key == "mcs" else "utf-8-sig")


def table(cache, key):
    return csv.DictReader(StringIO(read(cache, key)))


def parse_value(raw):
    # "s" is less than half a unit. It is neither a number nor zero.
    if raw.strip() in {"-999", "NA", "W", "—", "XX", "s", ""}:
        return None
    if not re.fullmatch(r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?", raw):
        raise ValueError("Review numeric notation: " + raw)
    value = raw.replace(",", "")
    return float(value) if "." in value else int(value)


def record(item, key, row, raw, unit, year, basis, estimated, counts, kind="production", note="", extra=None):
    if EXCLUDED.search(note):
        counts["excluded_source"] += 1
        return
    value = parse_value(raw)
    if value is None:
        counts["not_numeric"] += 1
        mark = raw.strip()
        if "not_published" in item and mark in NOT_PUBLISHED and kind == "production":
            item["not_published"].append(dict(year=int(year), raw=mark, meaning=NOT_PUBLISHED[mark],
                                              unit=unit, basis=basis, source=key, row=row))
        elif "marks" in item and mark in MARKS:
            item["marks"].append(dict(year=int(year), raw=mark, meaning=MARKS[mark], kind=kind,
                                      unit=unit, basis=basis, source=key, row=row))
        return
    dest = "source_estimates" if estimated else kind
    item[dest].append(dict(value=value, unit=unit, year=int(year), basis=basis, source=key,
                           row=row, kind=kind, estimated=estimated, **(extra or {})))
    counts[dest] += 1


def site_product(r):
    if r[PRODUCT] == "Uranium" and r["USGS Facility ID"][:3] in EXTRA_PRODUCTS:
        return "uranium_ore"
    return MYB.get(r[PRODUCT])


def map_entry(uid, entry):
    # The second Kakula-Kamoa entry describes smelting, not the mine.
    return uid != "COD0031" or entry == "FAC_COD0031_01"


def country_tables(cache, cross, data, counts):
    quotas = quota_stages([r for r in table(cache, "myb_production")
                           if (r[COUNTRY], r[PRODUCT]) == ("China", "Rare earths")],
                          read(cache, "myb_reports").splitlines())
    for r in table(cache, "myb_production"):
        product = NATIONAL_MYB.get(r[PRODUCT])
        if r[PRODUCT] == "Uranium" and r[COUNTRY] in ("Namibia", "Niger", "Russia", "Australia", "Kazakhstan", "Uzbekistan",
                                                        "Ukraine", "Canada", "China", "India", "Czechia", "Germany"):
            if (r["Level 3 (Type)"], r["Commodity Unit"]) != ("Mine", "U content"):
                raise ValueError(r["ObjectID"])
            product = "uranium_ore"
        if not product:
            continue
        iso = cross[r[COUNTRY]]
        if iso not in data:
            continue
        if (r["Timeframe"], r["Data Type"]) != ("Annual", "Production") or r["Value Notes"] not in ("", "Estimated"):
            raise ValueError(r["ObjectID"])
        basis = " / ".join(r[c] for c in [PRODUCT, "Level 3 (Type)", "Level 4 (Phase)", "Level 5 (Form)",
                                           "Descriptor", "Commodity Unit", "Other Notes"] if r[c])
        note = " ".join(r[c] for c in ("Value Notes", "Other Notes", "Source 1", "Source 2"))
        record(data[iso][product], "myb_production", r["ObjectID"], r["Value"], r["Unit"], r["Time Period"],
               basis, bool(re.search("estimat", note, re.I)), counts, note=note, extra=quotas.get(r["ObjectID"]))
    for line, r in enumerate(table(cache, "mcs"), 2):
        product = NATIONAL_MCS.get(r["MCS chapter"])
        if r["Section"].startswith("Salient Statistics") and r["Statistics"] == "Production" and (
                r["Statistics_detail"] in US_SALIENT.get(r["MCS chapter"], ())):
            if cross[r["Country"]] != "USA" or not 2021 <= int(r["Year"]) <= 2025:
                raise ValueError(("Review US summary table", line))
            note = re.sub(r"^Estimated\.(?: -- )?", "", r["Notes"])
            record(data["USA"][product], "mcs", str(line), r["Value"], r["Unit"], r["Year"],
                   " / ".join(x for x in (r["Commodity"], r["Statistics_detail"].rstrip(","), note) if x),
                   "estimated" in r["Notes"].lower(), counts, note=r["Notes"] + " " + r["Other notes"])
            continue
        if product == "steel" and r["Statistics_detail"] not in ("Raw steel", "Raw steel: rounded"):
            continue
        if not product or not r["Section"].startswith("World ") or r["Statistics"] not in ("Production", "Reserves"):
            continue
        if r["Country"] in ("World total", "Other countries"):
            continue
        iso = cross[r["Country"]]
        if iso not in data or (product == "bauxite" and not r["Statistics_detail"].startswith("Bauxite")):
            continue
        if iso == "USA" and r["Statistics"] == "Production" and r["Statistics_detail"] != "Mine production: Iron content" and (
                r["MCS chapter"] in US_SALIENT):
            continue
        basis = " / ".join(x for x in (r["Commodity"], r["Statistics_detail"],
                                        r["Other notes"].split(" -- ")[0], r["Notes"]) if x)
        record(data[iso][product], "mcs", str(line), r["Value"], r["Unit"], r["Year"], basis,
               "estimated" in r["Notes"].lower(), counts, r["Statistics"].lower(),
               r["Notes"] + " " + r["Other notes"], mcs_quota(r))


def equity(r):
    owners = []
    for i in range(1, 9):
        name = r[f"Equity Owner {i}"].strip()
        if not name or name.lower() in {"na", "n/a", "unknown", "not available", "—"}:
            continue
        raw = r[f"Share of Equity Owner {i}"]
        share = None if raw == "-999" else float(raw)
        if share is not None and not 0 <= share <= 100:
            raise ValueError(r["Global Entry"])
        owners.append(dict(name=name, share_pct=share))
    return owners


def match_sites(cache, cross, data, shards, counts):
    sites = {}
    linked = set()
    mapped = {f["id"][5:]: f["id"] for group in shards.values() for f in group if f["id"].startswith("usgs:")}
    if mapped.keys() & LINKS.keys():
        raise ValueError("duplicate facility across USGS and ICMM")
    for r in table(cache, "myb_sites"):
        product = site_product(r)
        if not product:
            continue
        iso = cross[r[COUNTRY]]
        if iso not in data:
            continue
        if EXCLUDED.search(" ".join(r.values())):
            counts["excluded_facility_source"] += 1
            continue
        uid = r["USGS Facility ID"]
        name = r["Facility Name"]
        if not uid.startswith(iso) or not name:
            raise ValueError((iso, uid, name))
        target = mapped.get(uid) if map_entry(uid, r["Global Entry"]) else None
        if uid in LINKS:
            label, code, icmm_name = LINKS[uid]
            target = "icmm:ICMM" + code
            f, = [f for f in shards[iso] if f["id"] == target]
            if name != label or f["name"] != icmm_name:
                raise ValueError(uid)
            linked.add(uid)
            refs = f["detail"].setdefault("usgs_refs", [])
            if uid not in refs:
                refs.append(uid)
            company = r["Major Operating Company"].strip()
            if company and not (iso == "RUS" and company == "Private entity (generic)") and company.lower() not in {"unknown", "na", "n/a", "—", "not available"}:
                f["detail"].setdefault("operator_history", []).append(dict(
                    year=2024, operator=company, source_key="myb_sites", facility_id=uid, row=r["Global Entry"]))
        # These are individual table entries, not new map points or additions to index counts.
        row = dict(id=uid, row=r["Global Entry"], name=name, source="myb_sites", linked_id=target,
                   operator=r["Major Operating Company"] or None, location_text=r["Location Description"] or None,
                   type=r["Feature Type"], status_raw=r["Facility Status"], product=r["Level 5 (Form)"] or None)
        if iso in AFRICA + OCEANIA + MENA + SEA + CIS + UKRAINE + MONGOLIA + NORTH_AMERICA + NORTHEAST_ASIA + SOUTH_ASIA + EUROPE or iso in {"RUS", "SAU"}:
            owners = equity(r)
            if uid == "RUS0067":
                # USGS facility table and narrative identify different parent groups.
                row["equity_review"] = "conflicting_sources"
                owners = []
            if owners:
                stake = dict(year=2024, source_key="myb_sites", facility_id=uid,
                             row=r["Global Entry"], owners=owners)
                row["equity"] = stake
                if target:
                    matched, = [f for f in shards[iso] if f["id"] == target]
                    matched["detail"].setdefault("equity_history", []).append(stake)
        data[iso][product]["facility_refs"].append(row)
        sites.setdefault((uid, product), []).append(row)
    for group in shards.values():
        for facility in group:
            names = {r["operator"] for r in facility.get("detail", {}).get("operator_history", [])}
            if len(names) == 1 and facility["operator"] is None:
                facility["operator"] = next(iter(names)) + " (USGS 2024)"
    if linked != LINKS.keys():
        raise ValueError("Missing USGS links: " + str(LINKS.keys() - linked))
    counts["linked_ids"] = len(linked)
    counts["new_points"] = len(mapped)
    counts["facility_ids"] = len({uid for uid, _ in sites})
    counts["facility_rows"] = sum(map(len, sites.values()))
    lines = read(cache, "myb_reports").splitlines()
    for uid, product, label, scope, unit, basis, years, pattern in EVIDENCE:
        # Select the named mine or cathode row, never the smelter or a particular ore.
        anchor = {"COD0031": "FAC_COD0031_01", "ZMB0033": "FAC_ZMB0033_07"}.get(uid)
        site, = [v for v in sites[uid, product] if not anchor or v["row"] == anchor]
        matches = [(n, m) for n, line in enumerate(lines, 1) if (m := re.search(pattern, line))]
        if site["name"] != label or len(matches) != 1:
            raise ValueError((uid, "recheck report"))
        n, match = matches[0]
        if len(match.groups()) != len(years) or EXCLUDED.search(lines[n-1]):
            raise ValueError(uid)
        site["production"] = [dict(year=year, value=parse_value(raw), unit=unit, scope=scope,
                                   basis=basis, source="myb_reports", line=n)
                              for year, raw in zip(years, match.groups())]
        counts["site_observations"] += len(years)
        if site["linked_id"]:
            f, = [f for f in shards[uid[:3]] if f["id"] == site["linked_id"]]
            # ICMM does not list silver at Maco. That value stays in the national table only.
            for v in site["production"] if product in f["commodities"] else ():
                f["metrics"].append(dict(kind="production", commodity=product, facility_id=uid,
                    source_key="myb_reports", row="line:" + str(n),
                    **{k: v[k] for k in ("year", "value", "unit", "basis", "scope")}))


def summaries(cache, cross, shards, audit):
    data = {iso: {c: dict(production=[], reserves=[], source_estimates=[], facility_refs=[])
                  for c in NATIONAL_PRODUCTS + EXTRA_PRODUCTS.get(iso, ())} for iso in sorted(SCOPE)}
    for iso in NORTH_AMERICA:
        for item in data[iso].values():
            item["not_published"] = []
    for iso in MARKED:
        for item in data[iso].values():
            item["marks"] = []
    counts = Counter()
    country_tables(cache, cross, data, counts)
    match_sites(cache, cross, data, shards, counts)
    for iso in MARKED:
        for item in data[iso].values():
            item["not_published"] = item.pop("marks")
    for products in data.values():
        for item in products.values():
            for field in ("production", "reserves", "source_estimates", "not_published"):
                item.get(field, []).sort(key=lambda r: (r["year"], r["source"], r["basis"]))
            item["status"] = "ok" if any(item[k] for k in ("production", "reserves", "source_estimates", "facility_refs")) else "none_in_source"
            item["production_status"] = "ok" if item["production"] else "none_in_source"
    audit["usgs"] = dict(counts)
    return data
