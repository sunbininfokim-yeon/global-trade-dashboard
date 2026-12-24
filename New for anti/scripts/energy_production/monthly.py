"""National monthly observations, independent of annual and well-level series."""
import csv
from datetime import date
import math
from pathlib import Path
from build_csv import ABSENT, CODES, INPUTS, BASE

URL = BASE + "petroleum_monthly.csv"
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def production(path: Path):
    result = {iso: {} for iso, _ in CODES.values() if iso not in ABSENT["oil"]}
    _, product, unit, label = INPUTS["oil"]
    periods = set()
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for line, r in enumerate(csv.DictReader(stream), 2):
            if None in r or None in r.values():
                raise ValueError(("truncated EIA CSV", line))
            code = r["FIPSCODE"]
            if code not in CODES or (r["PRODUCT"],r["ACTIVITY"],r["UNIT"]) != (product,"production",unit):
                continue
            iso, country = CODES[code]
            if (r["GEOGRAPHY"].strip(), r["UNIT_DESCRIPTION"], r["FREQUENCY"]) != (country, label, "M"):
                raise ValueError(("EIA identity", line))
            day, month, year = r["DATE"].split("-")
            if int(year) < 2000:
                continue
            period = f"{year}-{MONTHS.index(month)+1:02}"
            if day != "01" or period > date.today().isoformat()[:7] or (iso,period) in periods:
                raise ValueError(("EIA period",line))
            periods.add((iso,period))
            if r["SOURCE_NAME"] != "Energy Information Administration, United States":
                continue
            raw = r["DATAVALUE_UNROUNDED"].strip()
            if raw in ("", "NA", "--", "w"):
                continue
            if r["NOTE"].strip() or not math.isfinite(float(raw)) or float(raw)<0:
                raise ValueError(("review EIA note or number",line))
            result[iso][period] = [float(raw), raw, line]
    if not all(result.values()):
        raise ValueError("EIA missing countries")
    return dict(schema="eia-monthly-v1", url=URL, source="U.S. Energy Information Administration",
                license_url="https://www.eia.gov/about/copyrights_reuse.php",
                commodity="oil", basis=product+" / production", unit=label, frequency="monthly",
                columns=["value","raw","CSV record"], countries=result)
