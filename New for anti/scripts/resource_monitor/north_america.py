"""Reviewed United States, Canada and Greenland links. Groups with two candidates or conflicting operators stay unlinked.

Every pair has the same name in both sources, one candidate, the same state or province and a shared commodity.
"""
import csv
from io import BytesIO, StringIO
import json
from pathlib import Path

from openpyxl import load_workbook

from fetch_gem import SOURCES, verify

# USGS facility ID -> exact annual name, ICMM ID, exact ICMM name. The yearbook volume has no United States chapter.
# Unlinked on purpose: Copper Cliff smelter and refinery (ICMM names the mine), Voisey's Bay and Thompson refineries
# (same), McCreedy West and Fraser (one ICMM Sudbury group, two operators), Westwood (inside the LaRonde group),
# Kidd Creek, Horne, Hemlo, Kiena and the Sudbury operations (two candidates).
YEARBOOK_LINKS = {
    "CAN0003": ("Baie-Comeau Smelter", "07968", "Baie Comeau Aluminium Smelter"),
    "CAN0004": ("Deschambault smelter", "08145", "Deschambault Aluminium Smelter"),
    "CAN0005": ("Becancour smelter", "07990", "Becancour"),
    "CAN0006": ("Alma smelter", "07915", "Alma"),
    "CAN0007": ("Arvida smelter", "07954", "Arvida"),
    "CAN0008": ("Grande-Baie smelter", "08278", "Grande Baie"),
    "CAN0009": ("Kitimat smelter", "08404", "Kitimat"),
    "CAN0010": ("Laterriere smelter", "08450", "Laterriere"),
    "CAN0011": ("Alouette smelter", "07916", "Alouette"),
    "CAN0016": ("Trail Refinery", "05558", "Trail Pb Smelter"),
    "CAN0017": ("Valleyfield Refinery", "13881", "CEZinc"),
    "CAN0053": ("Raglan Mine", "13708", "Raglan"),
    "CAN0054": ("Voisey's Bay Mine", "08628", "Voisey's Bay"),
    "CAN0065": ("LaRonde Mine", "05452", "LaRonde"),
    "CAN0066": ("Copper Mountain Mine", "13400", "Copper Mountain"),
    "CAN0070": ("Lac des Iles Mine", "13615", "Lac des Iles"),
    "CAN0071": ("Mount Polley Mine", "13676", "Mount Polley"),
    "CAN0075": ("Gibraltar Mine", "13474", "Gibraltar"),
    "CAN0076": ("Duck Pond Mine", "08164", "Duck Pond"),
    "CAN0077": ("Highland Valley Mine", "08310", "Highland Valley Copper"),
    "CAN0096": ("Goldex Mine", "08275", "Goldex"),
    "CAN0097": ("Meadowbank Mine", "08506", "Meadowbank Complex"),
    "CAN0098": ("Meliadine Mine", "08508", "Meliadine"),
    "CAN0099": ("Detour Lake Mine", "13415", "Detour Lake"),
    "CAN0100": ("Canadian Malartic Mine", "08060", "Canadian Malartic"),
    "CAN0101": ("Magino Mine", "05458", "Magino"),
    "CAN0104": ("Casa Berardi Mine", "14036", "Casa Berardi"),
    "CAN0109": ("Black Fox Mine", "13338", "Black Fox"),
    "CAN0111": ("Lamaque Mine", "05408", "Lamaque"),
    "CAN0112": ("Red Lake Mine", "08723", "Red Lake"),
    "CAN0117": ("Mount Polley Mine", "13676", "Mount Polley"),
    "CAN0120": ("Holt Mine", "05485", "Holt Mill"),
    "CAN0124": ("Rainy River Mine", "14596", "Rainy River"),
    "CAN0125": ("Eleonore Mine", "08195", "Eleonore"),
    "CAN0127": ("Musselwhite Mine", "08570", "Musselwhite"),
    "CAN0128": ("Porcupine Mine", "05474", "Porcupine"),
    "CAN0130": ("Brucejack Mine", "13349", "Brucejack"),
    "CAN0132": ("Bell Creek Mine", "05493", "Timmins"),
    "CAN0138": ("Eagle River Mine", "05396", "Eagle River"),
    "CAN0157": ("Keno Hill Mine", "13589", "Keno Hill"),
    "CAN0158": ("Caribou Mine", "13365", "Caribou"),
    "CAN0159": ("Trail Operations", "05558", "Trail Pb Smelter"),
    "CAN0169": ("North American Lithium Mine", "05469", "North American Lithium"),
    "CAN0300": ("Myra Falls complex", "13686", "Myra Falls"),
}

# Jasansky reporting ID -> ICMM ID, ISO3, exact source name.
# Held: Carlin, Phoenix and Tohono (two ICMM groups), Goldstrike (ICMM files it under a neighbouring Carlin mill),
# Carlota and Pinto Valley, Arvida and Jonquiere, Birchtree and Thompson (two reporting units in one ICMM record),
# Safford (positions 13 km apart). Coal, iron ore and steel histories wait for the GEM workbooks.
HISTORY_LINKS = {
    "COM00022.00": ("ICMM07915", "CAN", "Alma"),
    "COM00023.00": ("ICMM07916", "CAN", "Alouette"),
    "COM00084.00": ("ICMM02606", "USA", "Bagdad"),
    "COM00088.00": ("ICMM07971", "USA", "Bald Mountain"),
    "COM00099.00": ("ICMM04301", "USA", "Barneys Canyon"),
    "COM00112.00": ("ICMM07990", "CAN", "Becancour"),
    "COM00133.00": ("ICMM04268", "USA", "Bingham Canyon"),
    "COM00174.00": ("ICMM05355", "CAN", "Brunswick"),
    "COM00253.00": ("ICMM02315", "USA", "Chino"),
    "COM00294.00": ("ICMM04202", "USA", "Cortez"),
    "COM00351.00": ("ICMM08164", "CAN", "Duck Pond"),
    "COM00363.00": ("ICMM08175", "USA", "Eagle"),
    "COM00386.00": ("ICMM08195", "CAN", "Eleonore"),
    "COM00398.00": ("ICMM08203", "CAN", "Eskay Creek"),
    "COM00418.00": ("ICMM08220", "USA", "Fort Knox"),
    "COM00438.00": ("ICMM05356", "USA", "Galena"),
    "COM00485.00": ("ICMM05148", "USA", "Golden Sunlight"),
    "COM00486.00": ("ICMM08275", "CAN", "Goldex"),
    "COM00500.00": ("ICMM08284", "USA", "Greens Creek"),
    "COM00516.00": ("ICMM02612", "USA", "Haile"),
    "COM00529.00": ("ICMM05509", "CAN", "Hemlo"),
    "COM00538.00": ("ICMM08310", "CAN", "Highland Valley Copper"),
    "COM00592.00": ("ICMM04523", "USA", "Jerritt Canyon"),
    "COM00631.00": ("ICMM08384", "USA", "Kensington"),
    "COM00634.00": ("ICMM08387", "USA", "Kettle River"),
    "COM00643.00": ("ICMM05510", "CAN", "Kidd"),
    "COM00654.00": ("ICMM08404", "CAN", "Kitimat"),
    "COM00705.00": ("ICMM08446", "CAN", "Lapa"),
    "COM00707.00": ("ICMM05452", "CAN", "LaRonde Complex"),
    "COM00710.00": ("ICMM08450", "CAN", "Laterriere"),
    "COM00739.00": ("ICMM13629", "USA", "Long Canyon"),
    "COM00776.00": ("ICMM04358", "USA", "Marigold"),
    "COM00827.00": ("ICMM08540", "CAN", "Minto"),
    "COM00835.00": ("ICMM08547", "CAN", "Montcalm"),
    "COM00840.00": ("ICMM02375", "USA", "Morenci"),
    "COM00874.00": ("ICMM08570", "CAN", "Musselwhite"),
    "COM00972.00": ("ICMM05530", "USA", "Pend Oreille"),
    "COM00997.00": ("ICMM08662", "USA", "Pogo"),
    "COM01007.00": ("ICMM05474", "CAN", "Porcupine"),
    "COM01069.00": ("ICMM03821", "USA", "Rawhide"),
    "COM01072.00": ("ICMM08721", "USA", "Red Dog"),
    "COM01074.00": ("ICMM08723", "CAN", "Red Lake"),
    "COM01093.00": ("ICMM04212", "USA", "Rochester"),
    "COM01101.00": ("ICMM03679", "USA", "Round Mountain"),
    "COM01103.00": ("ICMM03978", "USA", "Ruby Hill"),
    "COM01143.00": ("ICMM08770", "CAN", "Seabee"),
    "COM01144.00": ("ICMM08771", "USA", "Sebree"),
    "COM01190.00": ("ICMM02177", "USA", "Sierrita"),
    "COM01193.00": ("ICMM08809", "CAN", "Silvertip"),
    "COM01293.00": ("ICMM05558", "CAN", "Trail Operations"),
    "COM01308.00": ("ICMM08895", "USA", "Twin Creeks Operation"),
    "COM01311.00": ("ICMM02298", "USA", "Tyrone"),
    "COM01367.00": ("ICMM04927", "USA", "Wharf"),
}

OWNER_KEY = "ct_refinery_owners_na"
CAPACITY_KEY = "eia_refinery_capacity"
# Climate TRACE ID -> name and the (state, site, company) of the EIA list, or null when EIA does not list the plant.
REFINERIES = json.loads(Path(__file__).with_name("north_america_refineries.json").read_text())
CAPACITY = {"TOTAL OPERABLE CAPACITY": "operable", "OPERATING CAPACITY": "operating", "IDLE CAPACITY": "idle"}
HEADER = ("CORPORATION", "SURVEY", "PERIOD", "COMPANY_NAME", "RDIST_LABEL", "STATE_NAME", "SITE", "PADD", "PRODUCT",
          "SUPPLY", "QUANTITY")


def pinned(cache, key):
    raw = (cache / SOURCES[key]["public_file"]).read_bytes()
    verify(key, raw)
    return raw


def owner_names(cache):
    """Immediate owners only. The export gives no share and no date, and its operator column is not used:
    it names one Canadian company as the operator of its competitors' refineries."""
    result = {}
    for n, r in enumerate(csv.DictReader(StringIO(pinned(cache, OWNER_KEY).decode("utf-8-sig"))), 2):
        if r["iso3_country"] not in ("USA", "CAN") or not r["ownership_path"]:
            continue
        if r["overall_share_percent"] or not r["ownership_path"].endswith(" [unknown %]"):
            raise ValueError(("Review refinery share", n))
        site = result.setdefault("ct:" + r["source_id"], (r["source_name"], {}))
        site[1][r["immediate_source_owner_entity_id"].strip()] = r["immediate_source_owner"].strip()
    return result


def capacities(cache):
    rows = iter(load_workbook(BytesIO(pinned(cache, CAPACITY_KEY)), read_only=True, data_only=True)["refcap26"].values)
    if next(rows) != HEADER:
        raise ValueError("Review EIA refinery columns")
    result = {}
    for n, r in enumerate(rows, 2):
        kind = CAPACITY.get(r[8])
        if not kind or r[9] != "Atmospheric Crude Distillation Capacity (barrels per calendar day)":
            continue
        if r[1:3] != ("820", "26") or type(r[10]) is not int or r[10] < 0:
            raise ValueError(("EIA refinery row", n))
        entry = result.setdefault((r[5], r[6], r[3]), dict(corporation=r[0], company=r[3], state=r[5], site=r[6], capacity={}, rows=[]))
        if kind in entry["capacity"] or entry["corporation"] != r[0]:
            raise ValueError(("Duplicate EIA refinery", n))
        entry["capacity"][kind] = r[10]
        entry["rows"].append(n)
    return result


def refineries(cache, shards):
    owners, listed = owner_names(cache), capacities(cache)
    used = set()
    for iso in ("USA", "CAN"):
        for f in shards.get(iso, []):
            if f["facility_type"] != "oil_refinery":
                continue
            name, people = owners.get(f["id"], (f["name"], {}))
            if name != f["name"]:
                raise ValueError(("Refinery renamed", f["id"]))
            f["owners"] = [dict(name=v, source_id=k, share_pct=None) for k, v in sorted(people.items()) if v] or None
            f["detail"] = dict(owner_source_key=OWNER_KEY, owner_as_of=None, owner_basis="immediate_source_owner")
            if iso == "CAN":
                continue
            label, key = REFINERIES[f["id"]]
            if label != f["name"]:
                raise ValueError(("Review EIA refinery link", f["id"]))
            entry = dict(source_key=CAPACITY_KEY, as_of="2026-01-01", listed=key is not None)
            if key:
                used.add(tuple(key))
                entry.update(listed[tuple(key)], unit="barrels per calendar day",
                             basis="Atmospheric crude distillation capacity, not output")
            f["detail"]["eia_refinery"] = entry
    if used != listed.keys():
        raise ValueError(("EIA refinery without a reviewed link", listed.keys() - used))


def validate_refinery(f):
    detail = f["detail"]
    ok = (detail["owner_source_key"] == OWNER_KEY and detail["owner_as_of"] is None and f["operator"] is None
          and all(o["share_pct"] is None and o["source_id"] and o["name"] for o in f["owners"] or []))
    if f["country_iso3"] == "USA":
        e = detail["eia_refinery"]
        key = REFINERIES[f["id"]][1]
        cap = e.get("capacity", {})
        ok = (ok and e["source_key"] == CAPACITY_KEY and e["listed"] is (key is not None)
              and (not key or [e["state"], e["site"], e["company"]] == key and cap["operable"] > 0
                   and cap["operable"] == cap.get("operating", 0) + cap.get("idle", 0)))
    return ok
