"""Reviewed links for China, Japan, South Korea and Taiwan. Country labels are the sources' own.

Not linked on purpose:
- every USGS "Site in <place>" row, because several companies share one city;
- names with two ICMM candidates: Changba, Lala, Deerni, Hikoshima, Onsan (Korea Zinc, LS MnM, KEMCO, COSMO);
- ICMM records that merge several companies: Chifeng, Daye, Hachinohe, Kaohsiung, Miaogou and Sanguikou, Shizishan;
- names whose stated county or type differs: Dahongshan, Iijima.
"""

# USGS facility ID -> exact annual name, ICMM ID, exact ICMM name.
YEARBOOK_LINKS = {
    "CHN1036": ("Ashele Mine", "13309", "Ashele"),
    "CHN1044": ("Chengmenshan Mine", "15123", "Chengmenshan"),
    "CHN0158": ("Dexing copper mine", "07172", "Dexing"),
    "CHN0167": ("Duobaoshan copper mine", "06893", "Duobaoshan Copper Mine"),
    "CHN1074": ("Duobaoshan Mine", "06893", "Duobaoshan Copper Mine"),
    "CHN0435": ("Jiama copper gold polymetallic mine", "13553", "Jiama"),
    "CHN0112": ("Kalatongke Mine", "21980", "Kalatongke 1"),
    "CHN0442": ("Kangjiawan Mine", "13577", "Kangjiawan"),
    # USGS gives the alias itself: Julong (Qulong/Rongmucuola), same operator and county.
    "CHN1038": ("Julong (Qulong/Rongmucuola) Mine", "15246", "Qulong"),
    "CHN1066": ("Julong Mine", "15246", "Qulong"),
    "CHN1053": ("Tongshankou Mine", "14743", "Tongshankou"),
    "CHN0453": ("Wulagen lead-zinc mine", "15400", "Wulagen"),
    "CHN1045": ("Wushan Mine", "14331", "Wushan"),
    "CHN1062": ("Yinshan Mine", "13922", "Yinshan"),
    "CHN1046": ("Yongping Mine", "13924", "Yongping"),
    "JPN0021": ("Annaka refinery", "07098", "Annaka"),
    "JPN0016": ("Chigirishima refinery", "13384", "Chigirishima Pb Refinery"),
    "JPN0086": ("Harima refinery", "18196", "Harima Smelter"),
    "JPN0066": ("Hishikari Mine", "07153", "Hishikari Mine"),
    "JPN0014": ("Refinery in Hosokura", "07059", "Hosokura Zn Pb Pyrite Mine"),
    # The operator is Kamioka Mining & Smelting and Hida is the city of the ICMM point.
    "JPN0020": ("Plant in Hida", "07096", "Kamioka Smelter"),
    "JPN0015": ("Refinery in Kosaka", "07029", "Kosaka Pb Refinery"),
    "JPN0085": ("Matsusaka plant", "22180", "Matsusaka Refinery"),
    "JPN0058": ("Naoshima smelter-refinery", "13278", "Naoshima Smelter"),
    "JPN0059": ("Onahama smelter-refinery", "18495", "Onahama Smelter"),
    "JPN0056": ("Saganoseki smelter-refinery", "13788", "Saganoseki refinery"),
    "JPN0070": ("Plant in Takehara", "07132", "Takehara"),
    "JPN0054": ("Tamano smelter-refinery", "13846", "Tamano refinery"),
    "JPN0061": ("Toyo smelter-refinery", "13865", "Toyo refinery"),
    "KOR0063": ("Korean Metals plant", "20714", "Korean Metals Plant"),
    "KOR0002": ("Seokpo refinery", "13835", "Sukpo/Seokpo"),
    "KOR0079": ("Seokpo smelter", "13835", "Sukpo/Seokpo"),
}

# Jasansky reporting ID -> ICMM ID, ISO3, exact source name. Held: Chifeng (company output), Deerni (two sites),
# Duobaoshan and Miaogou & Sanguikou (other spelling), Guizhou (region). Coal, iron ore, steel and the remaining
# aluminium records belong to GEM assets or have no mapped site and wait.
HISTORY_LINKS = {
    "COM00072.00": ("ICMM13309", "CHN", "Ashele"),
    "COM00255.00": ("ICMM08095", "CHN", "Chongli"),
    "COM00741.00": ("ICMM08474", "CHN", "Longnan"),
    "COM00801.00": ("ICMM08517", "CHN", "Mianchi"),
    "COM00986.00": ("ICMM08656", "CHN", "Pingguo"),
    "COM01166.00": ("ICMM08787", "CHN", "Shanggong"),
    "COM01183.00": ("ICMM08800", "CHN", "Shuguang"),
    "COM01184.00": ("ICMM08801", "CHN", "Shuiyindong"),
    "COM01379.00": ("ICMM15400", "CHN", "Wulagen"),
    "COM01403.00": ("ICMM08958", "CHN", "Yixingzhai"),
}

# China reports rare earths as two government quotas. The production table names only the first one a mine row.
# The country report gives both 2024 values with their stage, so the second row is smelting and separation.
QUOTA_LINE = ("shared the 2024 total production quotas, including 270,000 t of rare earths (rare-earth-oxide equivalent) "
              "from rare-earth mining and 254,000 t from rare-earth smelting and separating")
RARE_EARTH_QUOTAS = {("Mine", "Mineral concentrates"): ("mining", 270000),
                     ("", ""): ("smelting_separation", 254000)}


def mcs_quota(r):
    """Only the rows that the commodity summary itself footnotes as a mine production quota."""
    if "Production quota" in r["Notes"]:
        if (r["Country"], r["MCS chapter"], r["Statistics_detail"]) != ("China", "RARE EARTHS", "Mine production"):
            raise ValueError("Review production quota footnote")
        return dict(stage="mining", measure="quota", stage_source="mcs")
    return None


def quota_stages(rows, report):
    """Row ID -> stage for the Chinese rare-earth series, only while the reviewed text still supports it."""
    line, = [n for n, text in enumerate(report, 1) if QUOTA_LINE in text]
    stages, latest = {}, {}
    for r in rows:
        stage, _ = RARE_EARTH_QUOTAS[r["Level 3 (Type)"], r["Level 5 (Form)"]]
        stages[r["ObjectID"]] = dict(stage=stage, measure="quota", stage_source="myb_reports", stage_line=line)
        if r["Time Period"] == "2024":
            latest[stage] = r["Value"]
    if latest != {stage: str(value) for stage, value in RARE_EARTH_QUOTAS.values()} or len(stages) != 10:
        raise ValueError("Review Chinese rare-earth quota rows")
    return stages
