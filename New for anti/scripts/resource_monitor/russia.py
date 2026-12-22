"""Reviewed Russia-only links. Keep indistinguishable regional and plant groups unlinked."""

HISTORY_LINKS = {
    "COM00167.00": ("ICMM08036", "RUS", "Bratsk Aluminium Smelter"),
    "COM00575.00": ("ICMM08339", "RUS", "Irkutsk Aluminium Smelter"),
    "COM00614.00": ("ICMM08368", "RUS", "Kandalaksha Aluminium Smelter"),
    "COM00637.00": ("ICMM13814", "RUS", "Khakas Aluminium Smelter"),
    "COM00677.00": ("ICMM08425", "RUS", "Krasnoyarsk Aluminium Smelter"),
    "COM01142.00": ("ICMM13814", "RUS", "Sayanogorsk Aluminium Smelter"),
    "COM01340.00": ("ICMM08922", "RUS", "Volgograd Aluminium Smelter"),
    "COM00185.00": ('ICMM08050', 'RUS', 'Buruktal'),
    "COM00684.00": ('ICMM08430', 'RUS', 'Kupol'),
    "COM00917.00": ('ICMM08603', 'RUS', 'North Urals'),
    "COM01283.00": ('ICMM08877', 'RUS', 'Timan'),
}

YEARBOOK_LINKS = {
    "RUS0006": ("Plant in Bratsk", "08036", "Bratsk Aluminium Smelter"),
    "RUS0007": ("Plant in Irkutsk Oblast", "08339", "Irkutsk Aluminium Smelter"),
    "RUS0008": ("Plant on Kola Peninsula", "08368", "Kandalaksha Aluminium Smelter"),
    "RUS0010": ("Plant in Krasnoyarsk Kray", "08425", "Krasnoyarsk Aluminium Smelter"),
    "RUS0013": ("Plant in Sayanogorsk", "13814", "Sayanogorsk"),
    "RUS0014": ("Plant in Volgograd Oblast", "08922", "Volgograd Aluminium Smelter"),
    "RUS0018": ("Olimpiadninskoye Mine", "13711", "Olimpiada"),
    "RUS0028": ("Mine in Severoural'sk region", "08603", "North Urals"),
    "RUS0049": ("Mines (Saranovskiy complex) in Perm Kray", "05642", "Saranov Complex"),
    "RUS0067": ("Udokanskoye Mine", "14127", "Udokan"),
    "RUS0122": ("Mines in Chukotka Autonomous Okrug (Kupol Mine)", "08430", "Kupol"),
    "RUS0415": ("Bystrinskiy GOK", "08053", "Bystrinsky GOK"),
    "RUS0186": ("Dalpolymetal mining-beneficiation complex", "06940", "Dal'Polymetal Complex"),
}


# The ICMM group explicitly lists two reporting units. Never add their tonnages.
SAYANOGORSK_UNITS = {"COM00637.00", "COM01142.00"}

# Jasansky reporting ID -> GEM ID, exact historical label and current asset name.
# Exclude groups that cannot be assigned to one GEM asset, e.g. Sibirginsky.
GEM_HISTORY = {
    "COM00053.00": ("gem-gcmt:M1560", "Antonovskaya", "Antonovskaya Coal Mine"),
    "COM00125.00": ("gem-gcmt:M4243", "Berezovskaya", "Berezovskaya Coal Mine"),
    "COM00158.00": ("gem-gcmt:M0779", "Bolshevik", "Bolshevik Coal Mine"),
    "COM00175.00": ("gem-gcmt:M0781", "Bryansky", "Bryansky Coal Mine"),
    "COM00247.00": ("gem-gcmt:M0786", "Cheremshansky", "Cheremshansky Coal Mine"),
    "COM00249.00": ("gem-gcmt:M0787", "Chernigovets", "Chernigovets Coal Mine"),
    "COM00362.00": ("gem-gcmt:M1567", "Dzhebariki-Khaya", "Dzhebariki-Khaya Coal Mine"),
    "COM00574.00": ("gem-gcmt:M1364", "Irbeysky", "Irbeysky Coal Mine"),
    "COM00621.00": ("gem-gcmt:M0803", "Karakansky-South", "Karakansky-South Coal Mine"),
    "COM00653.00": ("gem-gcmt:M1348", "Kiselevsky", "Kiselevsky Coal Mine"),
    "COM00672.00": ("gem-gcmt:M1343", "Kostromovskaya", "Kostromovskaya Coal Mine"),
    "COM00685.00": ("gem-gcmt:M0814", "Kuprinsky", "Kuprinsky Coal Mine"),
    "COM00731.00": ("gem-gcmt:M0818", "Listvyazhnaya", "Listvyazhnaya Coal Mine"),
    "COM00753.00": ("gem-gcmt:M4267", "Luchegorsky", "Luchegorsky Coal Mine"),
    "COM00798.00": ("gem-gcmt:M1271", "Mezhdurechenskiy", "Mezhdurechenskiy Coal Mine"),
    "COM00888.00": ("gem-gcmt:M0822", "Neryungrinsky", "Neryungrinsky Coal Mine"),
    "COM00935.00": ("gem-gcmt:M1358", "Oktyabrskaya", "Oktyabrskaya Coal Mine"),
    "COM00938.00": ("gem-gcmt:M4273", "Olzherassky", "Olzherassky Coal Mine"),
    "COM01001.00": ("gem-gcmt:M1518", "Polosukhinskaya", "Polosukhinskaya Coal Mine"),
    "COM01014.00": ("gem-gcmt:M2342", "Prokopyevsky", "Prokopyevsky Coal Mine"),
    "COM01177.00": ("gem-gcmt:M0844", "Shestaki", "Shestaki Coal Mine"),
    "COM01186.00": ("gem-gcmt:M1381", "Sibenergougol", "Sibenergougol Coal Mine"),
    "COM01226.00": ("gem-gcmt:M0850", "Stepnoy", "Stepnoy Coal Mine"),
    "COM01288.00": ("gem-gcmt:M1096", "Tomusinsky", "Tomusinsky Coal Mine"),
    "COM01336.00": ("gem-gcmt:M0866", "Vinogradovsky", "Vinogradovsky Coal Mine"),
    "COM01408.00": ("gem-gcmt:M1294", "Yuzhnaya", "Yuzhnaya Coal Mine"),
    "COM01415.00": ("gem-gcmt:M4292", "Zarechnaya", "Zarechnaya Coal Mine"),
    "COM00622.00": ("gem-giomt:P100000128769", "Karelsky Okatysh", "Severstal Karelsky Okatysh Complex Mine"),
    "COM00658.00": ("gem-giomt:P100000128717", "KMAruda", "KMAruda Korobkovskoye Gubkin Mine"),
    "COM00674.00": ("gem-giomt:P100000128812", "Kovdorskiy GOK", "Kovdorsky GOK Kovdorskoye Mine"),
    "COM00714.00": ("gem-giomt:P100000128790", "Lebedinsky GOK", "Metalloinvest Lebedinsky Mine"),
    "COM00764.00": ("gem-giomt:P100000128822", "Maly Kuybas", "Magnitogorsk Malyi Kuibas Mine"),
    "COM00811.00": ("gem-giomt:P100000128817", "Mikhailovsky GOK", "Metalloinvest Mikhailovsky Mine"),
    "COM00936.00": ("gem-giomt:P100000129380", "Olcon", "Severstal Olcon Complex Mine"),
    "COM01229.00": ("gem-giomt:P100000128605", "Stoilensky", "NLMK Stoilensky Mine"),
    "COM00945.00": ("gem-gist:P100000120812", "Oskol Electrometallurgical Plant", "Metalloinvest OEMK steel plant"),
    "COM01321.00": ("gem-gist:P100000120819", "Ural Steel", "Ural Steel Metallurgical Plant"),
}
