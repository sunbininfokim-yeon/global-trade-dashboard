"""Points GEM placed on another site, or marked onshore for offshore, and sites ICMM filed under another country.
Applied after the workbook is read, before the location check.

A fix needs an official position for the very site GEM names, and stops when GEM's own point changes, so a
corrected release is noticed. The workbook's values stay in detail.location_raw and detail.setting_raw.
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

# NSTA public wellbore search (WONS), read 2026-12-31. ED50 to WGS84 by EPSG:1311, British National Grid by EPSG:27700.
# well_id is the registration number. Each point was outside the block NSTA or GEM itself gives for the field.
NSTA = "nsta_wons"
UK = {
    # Point of Egmanton, an onshore field. The first well in the only field NSTA lists in 43/19; GEM also has 1989.
    "gem-goget:L100000301942": dict(name="Cavendish Oil and Gas Field (United Kingdom)", raw=(-0.8698, 53.1963),
                                    point=(1.75272, 54.47737), well="43/19-1"),
    # The only 1992 exploration well in 44/23, where NSTA lists Hunter. Its development well is 1 km away.
    "gem-goget:L100000302069": dict(name="Hunter Oil and Gas Field (United Kingdom)", raw=(2.8121, 53.0915),
                                    point=(2.41894, 54.31651), well="44/23a-10"),
    # GEM's point is in 44/23. The 1984 well in 44/28, where Ketch is the only field NSTA lists.
    "gem-goget:L100000302086": dict(name="Ketch Oil and Gas Field (United Kingdom)", raw=(2.4192, 54.3122),
                                    point=(2.44653, 54.06092), well="44/28-1"),
    # Point of Markham, 240 km out to sea. The well is registered as MALTON 1.
    "gem-goget:L100000302125": dict(name="Malton Oil and Gas Field (United Kingdom)", raw=(2.8876, 53.8366),
                                    point=(-0.84477, 54.17784), well="L41/21-1 (MALTON 1)"),
    # The well is registered as ISABELLA.
    "gem-goget:L100000313116": dict(name="Isabella Oil and Gas Field (United Kingdom)", raw=(2.1903, 56.8236),
                                    point=(2.22035, 56.6475), well="30/12d-11 (ISABELLA)"),
    # The production wells are registered as MUR.
    "gem-goget:L100000317492": dict(name="Murlach (redevelopment) Oil and Gas Field (United Kingdom)", raw=(1.233, 57.083),
                                    point=(1.62788, 57.23472), well="22/24h-13 (MUR SD)"),
    # GEM dropped a digit of the longitude. The only wells in 21/3d, drilled by the operator GEM names.
    "gem-goget:L100000317409": dict(name="Leverett Gas Field (United Kingdom)", raw=(0.0462, 57.852),
                                    point=(0.5283, 57.97819), well="21/3d-9"),
    # The same slip, 0.0849 for 0.849. The only 1981 well in GEM's three blocks, the year GEM gives for the discovery.
    "gem-goget:L100000317406": dict(name="Cheviot Oil and Gas Field (United Kingdom)", raw=(0.0849, 60.699),
                                    point=(0.95489, 60.66497), well="2/15-1"),
}

# Queensland borehole register, GDA94, which is within two metres of WGS84.
QLD = "qld_bores"
AU = {
    # 67 km from all three boreholes named SCOTIA.
    "gem-goget:L100000310710": dict(name="Scotia Gas Field (Queensland, Australia)", raw=(149.6494, -25.48436),
                                    point=(150.08076, -25.94781), well="SCOTIA 1", well_id="BH001007"),
}

# ANP field outlines, SIRGAS 2000, which is within a metre of WGS84. A point inside the outline, not a well.
ANP = "anp_outline"
BR = {
    # GEM's point lies in Agulhinha Oeste, a separate field, 5.6 km outside the outline of Agulhinha.
    "gem-goget:L100000320321": dict(name="Agulhinha Oil and Gas Field (Sergipe, Brazil)", raw=(-36.3012, -10.967), point=(-36.12533, -10.9885), well="AGULHINHA", well_id="4847"),
}

# BSEE borehole file, read 2026-12-31, NAD27 to WGS84 by EPSG:15856. Position of the well bottom; well_id is the API number.
BSEE = "bsee_bore"
US = {
    # One degree of latitude off. Shell's well in block MC612.
    "gem-goget:L100000317960": dict(name="Dover (MC612) - Shell Oil and Gas Asset (Federal offshore, United States)", raw=(-87.9919, 27.3683),
                                    point=(-88.00164, 28.38859), well="MC612 DV001", well_id="608174150800"),
    # 54 km from every producing well of the field.
    "gem-goget:L100000318925": dict(name="Whale (AC772) - Shell Oil and Gas Asset (Federal offshore, United States)", raw=(-94.2048, 26.2944),
                                    point=(-94.75027, 26.21024), well="AC772 WS301", well_id="608054009800"),
    # 26 km from the only producing well.
    "gem-goget:L100000319532": dict(name="Leon (KC642) - LLOG Oil and Gas Asset (Federal offshore, United States)", raw=(-92.9129, 26.3366),
                                    point=(-92.65276, 26.32721), well="KC642 SS002", well_id="608084007601"),
    # 171 km from block KC964. The well Kosmos drilled there in 2023, the year GEM gives for the discovery.
    "gem-goget:L100000320669": dict(name="Tiberius (KC964) - Kosmos Oil Asset (Federal offshore, United States)", raw=(-93.1807, 27.1396),
                                    point=(-91.99229, 26.03475), well="KC964 004", well_id="608084007401"),
    # 10 km from every well in block WR051.
    "gem-goget:L100000319529": dict(name="Shenandoah (WR051) - Beacon Oil and Gas Asset (Federal offshore, United States)", raw=(-91.4737, 26.9315),
                                    point=(-91.58107, 26.91154), well="WR051 SA009", well_id="608124014400"),
}

# Far offshore, so the nearest land is another country's or an Australian territory's, and the location check held them
# back. Register: point equal to the Western Australian field register. EEZ: point inside Australia's zone (Marine
# Regions 8323, oceania_supply.json) and NOPIMS lists the field's wells in Commonwealth waters.
# Laminaria East lies under Indonesia's water column but Australia's seabed, by the 1972 seabed boundary.
COUNTRY_OK = {
    "gem-goget:L100000310006": "register",  # Ichthys
    "gem-goget:L100000310067": "register",  # Laminaria East
    "gem-goget:L100000310170": "register",  # Prelude
    "gem-goget:L100000320352": "eez",  # Crux
    "gem-goget:L100000310810": "eez",  # Barossa
}

# ICMM's country for a site on another country's island. Stops when ICMM changes the row.
# Wetar is an Indonesian island north of Timor. USGS lists the Wetar mine under Maluku Province (IDN0050), and its
# owner PT Merdeka Copper Gold reports it among its Indonesian mines. ICMM's own point is on the island.
COUNTRY = {
    "ICMM08937": dict(name="Wetar", raw="TLS", iso3="IDN"),
}

# GEM's onshore/offshore against NSTA: a block in the offshore consent list, or a well or field of that name registered landward.
SETTING = {
    "gem-goget:L100000301942": ("onshore", "offshore", "43/19"),
    "gem-goget:L100000301975": ("onshore", "offshore", "110/2b"),  # Dalton
    "gem-goget:L100000302050": ("onshore", "offshore", "48/17b"),  # Guinevere
    "gem-goget:L100000302094": ("onshore", "offshore", "21/18"),  # Kittiwake
    "gem-goget:L100000302129": ("onshore", "offshore", "49/5"),  # Markham
    "gem-goget:L100000302125": ("offshore", "onshore", "MALTON 1"),
    "gem-goget:L100000302092": ("offshore", "onshore", "KIRKLEATHAM 1"),
    "gem-goget:L100000302093": ("offshore", "onshore", "KIRKLINGTON"),
    "gem-goget:L100000302204": ("offshore", "onshore", "SOUTH LEVERTON 1"),
    "gem-goget:L100000302239": ("offshore", "onshore", "WADDOCK CROSS 1"),
}


def apply(f):
    fix, source = FIXES.get(f["id"]), SOURCE
    for table, key in ((UK, NSTA), (AU, QLD), (BR, ANP), (US, BSEE)):
        if f["id"] in table:
            fix, source = table[f["id"]], key
    if fix:
        loc = f["location"]
        if f["name"].strip() != fix["name"] or (loc["lon"], loc["lat"]) != fix["raw"]:
            raise ValueError(("GEM changed a corrected site, review site_fixes.py", f["id"], f["name"], loc))
        f["location"] = {**loc, "lon": fix["point"][0], "lat": fix["point"][1]}
        f["detail"].update(location_source_key=source, location_source_id=fix.get("well_id", fix["well"].split(" (")[0]),
                           location_name=fix["well"], location_raw=dict(lon=loc["lon"], lat=loc["lat"]))
    if f["id"] in SETTING:
        was, now, basis = SETTING[f["id"]]
        if f["location"]["setting"] != was:
            raise ValueError(("GEM changed a corrected setting, review site_fixes.py", f["id"], f["name"]))
        f["location"] = {**f["location"], "setting": now}
        f["detail"].update(setting_raw=was, setting_basis=basis)


def country(uid, name, iso):
    fix = COUNTRY.get(uid)
    if not fix:
        return iso
    if (name, iso) != (fix["name"], fix["raw"]):
        raise ValueError(("ICMM changed a corrected country, review site_fixes.py", uid, name, iso))
    return fix["iso3"]


def country_ok(f, check):
    """The check after a source settled which country's waters a held site lies in."""
    if check != "mismatch" or f["id"] not in COUNTRY_OK:
        return check
    f["detail"]["country_basis"] = COUNTRY_OK[f["id"]]
    return "offshore_ok"
