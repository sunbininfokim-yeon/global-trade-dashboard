"""Bounded archive of public CPI briefing evidence in the existing output."""
from copy import deepcopy

ARCHIVE_MONTHS = 4
SOURCES = {"eia_gasoline", "eia_jet", "eia_heating_oil", "eia_residential_propane", "auto_insurance_rate_actions",
           "electricity_rate_actions", "utility_gas_rate_actions"}
FIELDS = ("id", "source_url", "observation")


def add_capture(archive, report):
    brief = report.get("briefing", {})
    ref, captured, release = (brief.get(k) for k in ("target_reference_period", "as_of_eastern", "release_date"))
    if not (ref and captured and release and captured < release):
        return
    alerts = {a["source_id"]: a["id"] for a in brief.get("alerts", [])
              if a.get("target_reference_period") == ref}
    for row in report.get("external_prices", []):
        key, obs = row["id"], row["observation"]
        if not (key in SOURCES and obs.get("status") == "observed" and obs.get("reference_period") == ref):
            continue
        if key.startswith("eia_") and (obs.get("matched_weeks", 0) < 3 or
                                      not (obs.get("observed_on", "")[:7] == ref and obs["observed_on"] <= captured)):
            continue
        entry = {"as_of_eastern": captured, "release_date": release, "external_price": {k: row[k] for k in FIELDS}}
        if key in alerts:
            entry["alert_id"] = alerts[key]
        bucket = archive.setdefault(ref, {}).setdefault(key, {})
        first, latest = bucket.get("first_alert"), bucket.get("latest")
        if "alert_id" in entry and (first is None or captured < first["as_of_eastern"]):
            bucket["first_alert"] = entry
        if latest is None or captured >= latest["as_of_eastern"]:
            bucket["latest"] = entry


def carry_forward(report, previous, seed):
    archive = deepcopy(previous.get("pre_release_archive", {}))
    for snapshot in (seed, previous, report):
        add_capture(archive, snapshot)
    return {ref: archive[ref] for ref in sorted(archive)[-ARCHIVE_MONTHS:]}
