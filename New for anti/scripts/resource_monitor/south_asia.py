"""Reviewed South Asian links. Two candidates, conflicting operators or a different spelling stay unlinked."""

# USGS facility ID -> exact annual name, ICMM ID, exact ICMM name.
# Unlinked on purpose: Rajpura-Dariba mine (inside two ICMM groups), Birla Copper Complex smelter (Dahej Flash and
# Dahej Mitsubishi), Saruabil, Mahagiri, Kaliapani and Bangur chromite mines (one ICMM group, several operators).
YEARBOOK_LINKS = {
    "IND0001": ("Korba I refinery", "08417", "Korba"),
    "IND0002": ("Korba II refinery", "08417", "Korba"),
    "IND0005": ("Renukoot smelter-refinery", "13776", "Renukoot refinery"),
    "IND0009": ("Aditya smelter", "13269", "Aditya"),
    "IND0010": ("Hirakud smelter", "13516", "Hirakud"),
    "IND0013": ("Angul smelter", "07936", "Angul Aluminium Smelter"),
    "IND0014": ("Jharsuguda I smelter", "08355", "Jharsuguda Aluminium Smelter"),
    "IND0015": ("Jharsuguda II smelter", "08355", "Jharsuguda Aluminium Smelter"),
    "IND0028": ("Bodai Daldali (Kawardha) Mine", "17437", "Bodai Daldali"),
    "IND0045": ("Panchpatmali (North and Central Block) Mine", "08634", "Panchpatmali"),
    "IND0059": ("Chanderiya smelter", "08088", "Chanderiya Smelter"),
    "IND0060": ("Debari smelter", "08140", "Debari Smelter"),
    "IND0571": ("Rakha Mine (Indian Copper Complex)", "14367", "Indian Copper Complex"),
    "IND0572": ("Malanjkhand Copper Complex Mines", "07257", "Malanjhkhand Mine"),
    "IND0573": ("Khetri Mine (Khetri Copper Complex)", "13591", "Khetri refinery"),
    "IND0575": ("Indian Copper Complex smelter-refinery", "14367", "Indian Copper Complex"),
    "IND0576": ("Khetri Copper Complex refinery", "13591", "Khetri refinery"),
    "IND0811": ("Kayad Mine", "08375", "Kayad"),
    "IND0813": ("Rampura-Agucha Mine", "08714", "Rampura Agucha"),
    "IND0814": ("Sindesar-Khurd Mine", "07225", "Sindesar Khurd"),
    "IND0816": ("Dariba Smelting Complex", "08133", "Dariba Smelter"),
    "IND1007": ("Balaria Mine (Zawar Mines)", "07240", "Zawar"),
    "IND1008": ("Baroi Mine (Zawar Mines)", "07240", "Zawar"),
    "IND1009": ("Mochia Mine (Zawar Mines)", "07240", "Zawar"),
    "IND1010": ("Zawarmala Mine (Zawar Mines)", "07240", "Zawar"),
    "IND1064": ("Kendadih Mine (Indian Copper Complex)", "14367", "Indian Copper Complex"),
    "IND1065": ("Kolihan Mine (Khetri Copper Complex)", "13591", "Khetri refinery"),
    "IND1066": ("Surda Mine (Indian Copper Complex)", "14367", "Indian Copper Complex"),
    "IND1067": ("Pantnagar plant", "08636", "Pantnagar"),
    # Nicomet runs one plant in Goa. ICMM names it after the company, USGS after the town.
    "IND1128": ("Cuncolim plant", "20567", "Nicomet Plant"),
    "PAK0043": ("Saindak Mine", "06070", "Saindak"),
    "PAK0044": ("Smelter in Saindak", "06070", "Saindak"),
    "PAK0064": ("Duddar lead-zinc mine", "13424", "Duddar"),
}

# Jasansky reporting ID -> ICMM ID, ISO3, exact source name. Every row is an April-March year, never a calendar year.
# Held: Rajpura Dariba (two ICMM groups), Bodai-Daldali (spelling), Chanderiya (four units and a silver row, no plant total),
# Korba and Jharsuguda (ingot, rod and billet weights without a total), Silvassa, Mainpat and Reko Diq (no usable match
# or output). Metal weights that the database calculated from ore grades are excluded by production.UNVERIFIED. Coal companies, iron ore and steel histories wait for the GEM workbooks.
HISTORY_LINKS = {
    "COM00046.00": ("ICMM07936", "IND", "Angul Aluminium Smelter"),
    "COM00313.00": ("ICMM08133", "IND", "Dariba Smelter"),
    "COM00323.00": ("ICMM08140", "IND", "Debari Smelter"),
    "COM00625.00": ("ICMM08375", "IND", "Kayad"),
    "COM00956.00": ("ICMM08634", "IND", "Panchpatmali"),
    "COM00958.00": ("ICMM08636", "IND", "Pantnagar"),
    "COM01062.00": ("ICMM08714", "IND", "Rampura Agucha"),
    "COM01305.00": ("ICMM08892", "IND", "Tuticorin"),
    "COM01339.00": ("ICMM08921", "IND", "Vizag"),
    "COM01416.00": ("ICMM07240", "IND", "Zawar"),
}
# Smelter output is listed under the plain metal name in these company reports.
OUTPUT = {"Zinc": "zinc", "Lead": "lead", "Silver": "silver", "Primary aluminium": "aluminum"}
