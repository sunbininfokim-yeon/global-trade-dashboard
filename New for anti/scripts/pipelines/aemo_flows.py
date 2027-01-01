"""Daily flow per Australian gas pipeline from AEMO's Gas Bulletin Board.

The file (last 31 days, no key) is the one gas_storage/collect.py already reads
for storage; here the FacilityType PIPE rows are used. Per AEMO's report guide a
location row splits into Supply and TransferIn (into the pipe) and Demand and
TransferOut (out of it), in TJ. Flow is what left the pipe, summed over its
locations. A day whose in and out disagree by more than BALANCE is skipped, so
a misread column hides a value instead of publishing a wrong one.

Covers the east coast and the Northern Territory. Western Australia has its own
board, so Dampier-Bunbury and the Goldfields line are not here.
"""
import csv
import io
import re
from collections import defaultdict
from urllib.request import Request, urlopen

URL = "https://nemweb.com.au/Reports/Current/GBB/GasBBActualFlowStorageLast31.CSV"
PAGE = "https://www.aemo.com.au/energy-systems/gas/gas-bulletin-board-gbb/data-gbb/gas-flows"
NEEDED = {"GasDate", "FacilityId", "FacilityName", "FacilityType", "Demand", "Supply", "TransferIn", "TransferOut", "LastUpdated"}
BALANCE = 0.15          # line pack and own use move a few percent a day
OVER_CAPACITY = 1.5     # of GEM's nameplate; above it, wrong line or wrong column
MJ_PER_M3 = 38.0

# Plain name (see plain()) -> GEM id of the line it names. Only 520047, the
# Eastern Gas Pipeline, was seen in AEMO's guide; the other spellings are
# variants to try. A name that matches nothing is listed in the output.
NAMES = {
    "eastern": "P1153", "south west queensland": "P1188", "moomba sydney": "P1170", "moomba adelaide": "P1169", "roma brisbane": "P1182",
    "carpentaria": "P1139", "queensland": "P1196", "north queensland": "P1173", "northern": "P1174", "amadeus": "P1128", "tasmanian": "P1190",
    "port campbell adelaide": "P1183", "sea": "P1183", "south east australia": "P1183", "aplng": "P1130", "australia pacific lng": "P1130",
    "glng": "P1157", "gladstone lng": "P1157", "comet ridge wallumbilla": "P1144", "darling downs": "P1149", "berwyndale wallumbilla": "P1135",
    "reedy creek wallumbilla": "P1180", "spring gully wallumbilla": "P1189", "spring gully": "P1189", "mortlake": "P1171", "atlas": "P1359",
    "south gippsland": "P1187", "wallumbilla gladstone": "P3291", "victorian": "P1194",
}


def plain(name):
    s = re.sub(r"\(.*?\)", " ", name.lower())
    s = re.sub(r"[^a-z ]", " ", s)
    return " ".join(w for w in s.split() if w not in {"gas", "natural", "pipeline", "pipelines", "system", "transmission", "to", "the"})


def fetch():
    with urlopen(Request(URL, headers={"User-Agent": "ChokeMonitor-PipelineFlows/1.0"}), timeout=60) as r:
        return r.read(40 * 1024 * 1024)


def num(v):
    return float(v) if (v or "").strip() else 0.0


def parse(body):
    """{facility name: {day: TJ out}} for days that balance, plus skipped-day counts."""
    reader = csv.DictReader(io.StringIO(body.decode("utf-8-sig")))
    if not NEEDED <= set(reader.fieldnames or []):
        raise ValueError(f"AEMO columns changed: {reader.fieldnames}")
    place = "LocationId" if "LocationId" in reader.fieldnames else "LocationName"
    newest = {}  # a revised row replaces the earlier one
    for row in reader:
        if row["FacilityType"] != "PIPE":
            continue
        k = (row["FacilityName"].strip(), row["GasDate"][:10].replace("/", "-"), row[place])
        if k not in newest or row["LastUpdated"] > newest[k]["LastUpdated"]:
            newest[k] = row
    total = defaultdict(lambda: [0.0, 0.0])
    for (name, day, _), row in newest.items():
        total[name, day][0] += num(row["Supply"]) + num(row["TransferIn"])
        total[name, day][1] += num(row["Demand"]) + num(row["TransferOut"])
    days, skipped = defaultdict(dict), defaultdict(int)
    for (name, day), (into, out) in total.items():
        days[name]  # a pipe with no usable day is still reported
        if abs(into - out) <= BALANCE * max(into, out):
            days[name][day] = round(out, 1)
        else:
            skipped[name] += 1
    return days, skipped


def match(days, capacity_bcm):
    """(GEM id -> days, {name: why it is not shown})."""
    out, held = {}, {}
    for name, d in days.items():
        key = NAMES.get(plain(name))
        if not key:
            held[name] = "no_match"
        elif key in out:
            held[name] = "second_name_for_" + key
        elif not d:
            held[name] = "unbalanced"
        elif capacity_bcm.get(key) and max(d.values()) * 365 / MJ_PER_M3 / 1000 > OVER_CAPACITY * capacity_bcm[key]:
            held[name] = "over_capacity"
        else:
            out[key] = d
    return out, held
