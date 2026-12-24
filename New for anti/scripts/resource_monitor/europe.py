"""Reviewed European and Turkish links. Two candidates, conflicting operators or a different place stay unlinked."""

# USGS facility ID -> exact annual name, ICMM ID, exact ICMM name.
# Unlinked on purpose:
# - two ICMM candidates in the same province: Pirdop, Olympias, Agios Ioannis, Rudna, Polkowice-Sieroszowice, Bor,
#   Kure, Gumuskoy, Neuss
# - one ICMM group with several operators: Harjavalta, the cobalt refineries in Kokkola
# - the two sources give different places: Garpenberg, Bergsoe, Kastoria, Panasqueira, Boleslaw
# - the USGS row rests on a source that usgs.EXCLUDED leaves out: Auby
# - different names or products: Milici, Sokndal (Tellnes), Cukaru Peki (Timok), Stanterg (Stari Trg), Kavadarci
# A second candidate is ruled out only when its point lies in another first-level division than USGS prints.
# Casthouses, rolling mills and other downstream plants next to a smelter are not linked to it.
YEARBOOK_LINKS = {
    "ALB0005": ("Bulqiza Mine", "05872", "Bulquize Combine"),
    "BEL0001": ("Precious Metals Refining", "05682", "Hoboken"),
    "BEL0015": ("Smelter in Balen", "18204", "Balen/Overpelt Smelter"),
    "BGR0005": ("Metallurgical plant in Plovdiv", "13747", "Plovdiv"),
    "BGR0006": ("Smelter in Plovdiv", "13747", "Plovdiv"),
    "BGR0022": ("Asarel Mine", "14481", "Medet"),
    # ICMM14481 (Medet) also lists Chelopech, but lies in Pazardzhik, not Sofia Province.
    "BGR0024": ("Chelopech Mine", "13380", "Chelopech"),
    # USGS names this mine after the nearest town. The operator, Ellatzite-Med, carries the ICMM name.
    "BGR0025": ("Mine south of Etropole", "13436", "Elatsite"),
    "BGR0029": ("Ada Tepe Mine", "13268", "Ada Tepe"),
    "BGR0036": ("Refinery in Plovdiv", "13747", "Plovdiv"),
    "BIH0002": ("Smelter in Mostar", "18662", "Mostar Smelter"),
    "BIH0042": ("Vares Mine", "05779", "Vares Lead and Zinc Mine"),
    "DEU0017": ("Primary and secondary smelter in Voerde", "13887", "Voerde"),
    "DEU0049": ("Nordenham Smelter", "05652", "Nordenham"),
    "DEU0142": ("Refinery in Hamburg", "05650", "Hamburg refinery"),
    "DEU0145": ("Primary smelter in Hamburg", "05650", "Hamburg refinery"),
    "DEU0179": ("Primary smelter in Stolberg", "13834", "Stolberg Pb Refinery"),
    "DEU0180": ("Refinery in Hamburg", "05650", "Hamburg refinery"),
    "DEU0302": ("Primary smelter and refinery in Hamburg", "05650", "Hamburg refinery"),
    "ESP0002": ("Smelter in San Ciprian", "08751", "San Ciprian Refinery"),
    # ICMM13620, also called Las Cruces, lies in Badajoz Province.
    "ESP0037": ("Las Cruces Mine", "08106", "Cobre Las Cruces"),
    "ESP0042": ("Mine in Huelva", "06000", "Proyecto Riotinto"),
    "ESP0043": ("Smelter in Huelva Province", "07959", "Atlantic Copper"),
    "ESP0061": ("Smelter in San Juan de Nieva", "08754", "San Juan de Nieva"),
    "ESP0109": ("Electrolytic zinc plant in San Juan de Nieva", "08754", "San Juan de Nieva"),
    "ESP0111": ("Mine in Aguas Tenidas", "13273", "Aguas Tenidas"),
    "FIN0003": ("Mine in Kemi", "05584", "Kemi Mine"),
    "FIN0004": ("Kevitsa Mine", "08388", "Kevitsa"),
    "FIN0005": ("Talvivaara Mine", "13845", "Talvivaara"),
    "FIN0008": ("Talvivaara plant", "13845", "Talvivaara"),
    "FIN0011": ("Pyhasalmi Mine", "08712", "Pyhäsalmi"),
    "FIN0018": ("Mine in Kittila", "08405", "Kittila"),
    "FIN0048": ("Smelter in Kokkola", "08409", "Kokkola"),
    "FRA0004": ("Smelter", "08167", "Dunkerque"),
    "FRA0005": ("Smelter in Saint-Jean-de-Maurienne", "08744", "Saint Jean de Maurienne"),
    "GBR0001": ("Lochaber Smelter", "08468", "Lochaber"),
    "GRC0002": ("Smelter in Agios Nikolaos", "13416", "Distomon refinery"),
    "GRC0031": ("Stratoni Mine", "05903", "Stratoni"),
    "GRC0042": ("Evia Mine", "21780", "Evia"),
    "IRL0009": ("Tara Mine", "05649", "Tara"),
    "IRL0010": ("Galmoy Mine", "08234", "Galmoy"),
    "ISL0001": ("Fjardaal smelter", "08217", "Fjardaal Aluminium Smelter"),
    "ISL0003": ("ISAL smelter", "08344", "ISAL"),
    "ITA0038": ("Smelter in Portovesme", "05947", "Porto Vesme"),
    "MKD0008": ("Processing facility in Bucim", "05865", "Bucim"),
    "MKD0009": ("Bucim Mine", "05865", "Bucim"),
    "MKD0011": ("Solvent extraction and electrowinning plant in Bucim", "05865", "Bucim"),
    "MKD0017": ("Mill in Sasa", "13813", "Sasa"),
    "MKD0018": ("Sasa Mine", "13813", "Sasa"),
    "MNE0001": ("Smelter in Podgorica", "18698", "Podgorica Refinery"),
    "NOR0001": ("Smelter in Lista", "08465", "Lista Aluminium Smelter"),
    "NOR0002": ("Smelter in Mosjoen", "08556", "Mosjoen Aluminium Smelter"),
    "NOR0003": ("Smelter in Ardal", "18191", "Ardal Smelter"),
    "NOR0004": ("Smelter in Hoyanger", "13523", "Hoyanger"),
    "NOR0005": ("Smelter in Husnes", "08823", "Soral"),
    "NOR0006": ("Smelter in Karmoy", "13584", "Karmoy"),
    "NOR0007": ("Smelter in Sunndal", "18192", "Sunndal Smelter"),
    "POL0008": ("Refinery in Miasteczko Slaskie", "13653", "Miasteczko Slaskie"),
    "POL0042": ("Lubin Mine", "05672", "Lubin"),
    "POL0044": ("Glogow smelter and refinery", "08272", "Glogow metallurgical complex"),
    "POL0045": ("Legnica smelter and refinery", "08457", "Legnica metallurgical complex"),
    "POL0108": ("Imperial smelter", "13653", "Miasteczko Slaskie"),
    # ICMM05928, also called Aljustrel, lies 190 km north of Beja District.
    "PRT0007": ("Mine in Aljustrel", "05997", "Aljustrel Mines"),
    "PRT0008": ("Neves-Corvo Mine", "08582", "Neves Corvo"),
    "PRT0025": ("Barroso Mine", "13658", "Mina do Barroso"),
    "ROU0004": ("Liquid aluminum plant in Slatina", "18255", "Slatina Smelter"),
    "ROU0040": ("Rosia Poieni Mine", "05757", "Rosia Poieni"),
    "ROU0041": ("Moldova Noua Mine", "05774", "Florimunda"),
    "SRB0029": ("Rudnik Mine", "20869", "Rudnik"),
    "SRB0051": ("Majdanpek Mine", "05776", "Majdanpek"),
    "SRB0052": ("Veliki Krivelj Mine", "05781", "Serbia Zijin"),
    "SVN0008": ("Refinery in Zerjav", "05752", "Mezica"),
    "SWE0001": ("Smelter in Sundsvall", "08429", "KUBAL Aluminium Smelter"),
    "SWE0004": ("Aitik Mine", "07907", "Aitik"),
    "SWE0005": ("Kristineberg Mine (Boliden area mines)", "05588", "Kristineberg"),
    "SWE0006": ("Renstrom Mine (Boliden area mines)", "05589", "Renström"),
    "SWE0008": ("Zinkgruvan Mine", "05641", "Zinkgruvan"),
    "SWE0009": ("Refinery in Ronnskar", "08739", "Ronnskar Pb Refinery"),
    "SWE0010": ("Smelter in Ronnskar", "08739", "Ronnskar Pb Refinery"),
    "SWE0013": ("Bjorkdal Mine", "13337", "Bjorkdal"),
    "SWE0014": ("Kankberg Mine (Boliden area mines)", "22680", " Kankberg"),
    "SWE0020": ("Kankberg Mine", "22680", " Kankberg"),
    "SWE0021": ("Renstrom Mine", "05589", "Renström"),
    "SWE0022": ("Lovisa Mine", "22694", "Lovisagruvan"),
    "TUR0002": ("Smelter in Seydisehir", "13818", "Seydisehir refinery"),
    "TUR0115": ("Mines in Gordes", "21872", "Gördes HPAL Plant"),
    "TUR0117": ("Processing plant in Gordes", "21872", "Gördes HPAL Plant"),
    # ICMM13607 (Kure and Murgul) lies in Kastamonu, not Artvin Province.
    "TUR0120": ("Murgul facility", "05882", "Murgul"),
    "TUR0126": ("Çayeli Mine", "08073", "Cayeli"),
    "TUR0134": ("Samsun Smelter and Electrolysis Plant", "13794", "Samsun smelter"),
    "TUR0145": ("Çöpler Mine", "13399", "Copler"),
    # Oksut Madencilik runs one mine in Develi District. ICMM names it after the company, USGS after the district.
    "TUR0156": ("Develi Mine", "13709", "Oksut"),
    "TUR0161": ("Kisladag Mine", "13596", "Kisladag"),
    "TUR0162": ("Efemcukuru Mine", "13429", "Efemcukuru"),
    "TUR0301": ("Gokirmak Mine", "13476", "Gokirmak"),
}

# Jasansky reporting ID -> ICMM ID, ISO3, exact source name.
# Held: Rudna (two ICMM groups), the Boliden Area (several mines in one row), Eurallumina (alumina, not metal),
# Kittila, Aljustrel, Garpenberg, Lisheen and Tara (every row is derived or excluded by production.py),
# and sites without an ICMM record.
HISTORY_LINKS = {
    "COM00008.00": ("ICMM07902", "ESP", "Aguablanca"),
    "COM00013.00": ("ICMM07907", "SWE", "Aitik"),
    "COM00075.00": ("ICMM07959", "ESP", "Atlantic Copper"),
    "COM00216.00": ("ICMM08073", "TUR", "Cayeli"),
    "COM00269.00": ("ICMM08106", "ESP", "Cobre Las Cruces"),
    "COM00355.00": ("ICMM08167", "FRA", "Dunkerque"),
    "COM00439.00": ("ICMM08234", "IRL", "Galmoy"),
    "COM00481.00": ("ICMM08272", "POL", "Glogow metallurgical complex"),
    "COM00525.00": ("ICMM08302", "FIN", "Harjavalta"),
    "COM00580.00": ("ICMM08344", "ISL", "ISAL"),
    "COM00635.00": ("ICMM08388", "FIN", "Kevitsa"),
    "COM00660.00": ("ICMM08409", "FIN", "Kokkola"),
    "COM00682.00": ("ICMM08429", "SWE", "KUBAL Aluminium Smelter"),
    "COM00718.00": ("ICMM08457", "POL", "Legnica metallurgical complex"),
    "COM00734.00": ("ICMM08468", "GBR", "Lochaber"),
    "COM00752.00": ("ICMM05672", "POL", "Lubin"),
    "COM00889.00": ("ICMM08582", "PRT", "Neves Corvo"),
    "COM00908.00": ("ICMM05652", "DEU", "Nordenhamer Zinkhuette"),
    "COM01055.00": ("ICMM08712", "FIN", "Pyhäsalmi"),
    "COM01096.00": ("ICMM08739", "SWE", "Rönnskär"),
    "COM01122.00": ("ICMM08754", "ESP", "San Juan de Nieva"),
    "COM01207.00": ("ICMM08823", "NOR", "Soral"),
    "COM01432.00": ("ICMM05641", "SWE", "Zinkgruvan"),
}
# Smelter output is listed under the plain metal name in these company reports.
OUTPUT = {"Zinc": "zinc", "Lead": "lead", "Silver": "silver", "Gold": "gold", "Cathode copper": "copper",
          "Primary aluminium": "aluminum"}

# Jasansky reporting ID -> GEM steel plant, exact source name, exact GEM name. Place and owner agree and no other GEM
# plant in the town has the same owner. Owners changed after the reports in Zenica, Hunedoara and Taranto. There the
# 2019 output in both sources is the same.
# Held: Galati, Ostrava, Zaragoza and Smederevo (new owner and no common year), Aviles-Gijon, Belval-Differdange and
# Gipuzkoa 2015-2016 (one value for two plants), Zumarraga (not in GEM), LKAB Kiruna and Southern Division and
# Prijedor (a division or several pits, not one mine).
STEEL = {
    "COM00058.00": ("gem-gist:P100000120426", "ArcelorMittal Bremen", "ArcelorMittal Bremen steel plant"),
    "COM00060.00": ("gem-gist:P100000120428", "ArcelorMittal Duisburg steel plant", "ArcelorMittal Duisburg steel plant"),
    # The source lists Olaberria as a named sub-site with its own rows.
    "COM00061.01": ("gem-gist:P100000120458", "ArcelorMittal Gipuzkoa",
                    "ArcelorMittal Olaberria-Bergara (Olaberria) steel plant"),
    "COM00062.00": ("gem-gist:P100000120427", "ArcelorMittal Hamburg steel plant", "ArcelorMittal Hamburg steel plant"),
    "COM00064.00": ("gem-gist:P100000120790", "ArcelorMittal Warszawa steel plant", "ArcelorMittal Warszawa steel plant"),
    "COM00356.00": ("gem-gist:P100000120472", "Dunkirk steel plant", "ArcelorMittal Dunkerque steel plant"),
    "COM00370.00": ("gem-gist:P100000120425", "Eisenhüttenstadt steel plant", "ArcelorMittal Eisenhüttenstadt steel plant"),
    "COM00423.00": ("gem-gist:P100000120473", "Fos-sur-Mer steel plant", "ArcelorMittal Méditerranée Fos sur Mer steel plant"),
    "COM00449.00": ("gem-gist:P100000120027", "Gent steel plant", "ArcelorMittal Gent steel plant"),
    "COM00550.00": ("gem-gist:P100000120797", "Hunedoara steel plant", "UMB Hunedoara steel plant"),
    "COM01159.00": ("gem-gist:P100000120453", "Sestao steel plant", "ArcelorMittal Sestao steel plant"),
    "COM01262.00": ("gem-gist:P100000120620", "Taranto steel plant", "Acciaierie d'Italia Taranto steel plant"),
    # Reported as raw steel, the United States term. The label stays as printed.
    "COM01312.00": ("gem-gist:P100000120854", "U. S. Steel Kosice", "U. S. Steel Košice steel plant"),
    "COM01417.00": ("gem-gist:P100000120017", "Zenica steel plant", "Pavgord Zenica steel plant"),
}
STEEL_COUNTRY = {
    "COM00058.00": "DEU", "COM00060.00": "DEU", "COM00061.01": "ESP", "COM00062.00": "DEU", "COM00064.00": "POL",
    "COM00356.00": "FRA", "COM00370.00": "DEU", "COM00423.00": "FRA", "COM00449.00": "BEL", "COM00550.00": "ROU",
    "COM01159.00": "ESP", "COM01262.00": "ITA", "COM01312.00": "SVK", "COM01417.00": "BIH",
}
