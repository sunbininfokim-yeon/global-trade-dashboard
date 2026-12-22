"""Separate EIA International and STEO series. No forecast enters historical data."""
import csv
import json
import math
import re
from datetime import date
from pathlib import Path
from zipfile import ZipFile

from regional import AFRICA

STEO = "https://api.eia.gov/bulk/STEO.zip"
OIL = "https://www.eia.gov/international/data/csv/petroleum_monthly.csv"
CODES = json.loads((Path(__file__).parent.parent / "energy_production/eia_codes.json").read_bytes())
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
SERIES = ("SU", "CF", "EK", "GB", "NI", "OD")


def period(raw):
    if not re.fullmatch(r"[12]\d{3}(0[1-9]|1[0-2])", raw):
        raise ValueError(raw)
    return raw[:4] + "-" + raw[4:]


def outlook(path, as_of, codes=SERIES):
    result = {}
    expected = {"STEO.COPR_" + k + ".M" for k in codes}
    with ZipFile(path) as archive, archive.open("STEO.txt") as stream:
        for line in stream:
            row = json.loads(line, parse_float=str, parse_int=str)
            key = row.get("series_id", "")
            if key not in expected:
                continue
            iso, country = CODES[key.split("_")[1][:2]]
            if iso == "COG":
                country = "Congo (Brazzaville)"
            if (row["name"] != f"Crude Oil Production, {country}, Monthly"
                    or row["f"] != "M" or row.get("geography") not in (None, iso)
                    or row["units"] not in ("million barrels per day", "million barrles per day")
                    or row["copyright"] != "None" or row["source"] != "U.S. Energy Information Administration (EIA) - Short Term Energy Outlook"
                    or iso in result):
                raise ValueError("Review EIA series " + key)
            cutoff = period(row["lastHistoricalPeriod"])
            history, outlook_only = {}, {}
            for stamp, raw in row["data"]:
                month = period(stamp)
                if month < "2000-01" or month >= as_of[:7] or raw in (None, "NA", "--"):
                    continue
                if month in history or month in outlook_only or not math.isfinite(float(raw)) or float(raw) < 0:
                    raise ValueError((key, month))
                target = history if month <= cutoff else outlook_only
                target[month] = [float(raw), raw]
            if not history or max(history) != cutoff:
                raise ValueError("Historical cutoff not found " + key)
            result[iso] = dict(series=key, basis=row["name"], unit="million barrels per day",
                               unit_raw=row["units"], release=row["last_updated"], last_historical=cutoff,
                               history=dict(sorted(history.items())), outlook_only=dict(sorted(outlook_only.items())))
    if len(result) != len(codes):
        raise ValueError("Missing STEO series")
    return result


# Separate EIA series. None is calculated from the others or substituted for crude.
RUSSIA_LIQUIDS = {
    "crude oil, NGPL, and other liquids": "crude_ngpl_other",
    "total petroleum and other liquids": "total_petroleum_liquids",
    "other liquids": "other_liquids",
    "refinery processing gain": "refinery_gain",
}


def liquids(path, scope=AFRICA, *, include_russia=False):
    result = {}
    additional = {key: {} for key in RUSSIA_LIQUIDS.values()}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for line, row in enumerate(csv.DictReader(stream), 2):
            code = row["FIPSCODE"]
            if code not in CODES or CODES[code][0] not in scope:
                continue
            iso, name = CODES[code]
            product = row["PRODUCT"]
            extra = RUSSIA_LIQUIDS.get(product) if include_russia and iso == "RUS" else None
            if product != "NGPL" and not extra:
                continue
            if (row["ACTIVITY"] != "production" or row["UNIT"] != "MBPD" or row["FREQUENCY"] != "M"
                    or row["GEOGRAPHY"].strip() != name or row["UNIT_DESCRIPTION"] != "thousand barrels per day"):
                raise ValueError((product, line))
            if row["SOURCE_NAME"] != "Energy Information Administration, United States":
                continue
            day, mon, year = row["DATE"].split("-")
            raw = row["DATAVALUE_UNROUNDED"].strip()
            if int(year) < 2000 or raw in ("", "--", "NA", "w"):
                continue
            month = period(year + f"{MONTHS.index(mon)+1:02}")
            series = additional[extra] if extra else result.setdefault(iso, {})
            if (day != "01" or month > date.today().isoformat()[:7] or row["NOTE"].strip()
                    or month in series or not math.isfinite(float(raw))
                    or (float(raw) < 0 and extra != "refinery_gain")):
                raise ValueError((product, line))
            series[month] = [float(raw), raw, line]
    if include_russia:
        return result, {key: dict(basis=label + " / production", unit="thousand barrels per day",
                                  columns=["value", "raw", "CSV record"], countries={"RUS": additional[key]})
                        for label, key in RUSSIA_LIQUIDS.items()}
    return result
