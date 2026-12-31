"""Points GEM placed on another site of the same name. Applied after the workbook is read, before the location check.

A fix needs an official position for the very site GEM names, and stops when GEM's own point changes, so a
corrected release is noticed. The workbook's point stays in detail.location_raw.
"""

# Sodir FactPages wellbore register, ED50 converted to WGS84 as in norway_sodir.py. Position of the discovery well.
SOURCE = "sodir_wellbore"
FIXES = {
    # GEM gives block 35/10 but the point of 6507/8-9 (Carmen), 539 km north.
    "gem-goget:L100000320770": dict(name="35/10-10 S (Carmen) Oil and Gas Field (Norway)", raw=(7.4397, 65.4035),
                                    point=(3.16217, 61.0193), well="35/10-10 S", well_id="9794"),
    # 84 km from the only well that found it.
    "gem-goget:L100000321326": dict(name="Othello Oil and Gas Field (Norway)", raw=(4.6431, 57.3156),
                                    point=(3.78928, 56.72731), well="2/6-7 S", well_id="10171"),
}


def apply(f):
    fix = FIXES.get(f["id"])
    if not fix:
        return
    loc = f["location"]
    if f["name"].strip() != fix["name"] or (loc["lon"], loc["lat"]) != fix["raw"]:
        raise ValueError(("GEM changed a corrected site, review site_fixes.py", f["id"], f["name"], loc))
    f["location"] = {**loc, "lon": fix["point"][0], "lat": fix["point"][1]}
    f["detail"].update(location_source_key=SOURCE, location_source_id=fix["well_id"], location_name=fix["well"],
                       location_raw=dict(lon=loc["lon"], lat=loc["lat"]))
