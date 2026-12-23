"""Reviewed CIS and Central Asia links. Leave groups, aliases with two candidates and conflicting operators unlinked."""

# USGS facility ID -> exact annual name, ICMM ID, exact ICMM name.
# Unlinked on purpose: Kusmuryn-Aktabasu (two ICMM sites named Kosmurun), Konyrat (two operations at Kounrad),
# Plant in Alaverdi, Almalyk concentrator and smelter, Jilau and Taror (one ICMM Zeravshan record).
YEARBOOK_LINKS = {
    "KAZ0038": ("10 Years Independence of Kazakhstan Mine (Donskoy GOK)", "17476", "Donskoy"),
    "KAZ0039": ("Dubersay Mine (Donskoy GOK)", "17476", "Donskoy"),
    "KAZ0040": ("Geologicheskiy Quarry (Donskoy GOK)", "17476", "Donskoy"),
    "KAZ0041": ("Geofizicheskoye IX Quarry (Donskoy GOK)", "17476", "Donskoy"),
    "KAZ0042": ("Geofizicheskoye-XI Quarry (Donskoy GOK)", "17476", "Donskoy"),
    "KAZ0043": ("Iyunskoye Quarry (Donskoy GOK)", "17476", "Donskoy"),
    "KAZ0044": ("Molodyezhnaya Mine (Donskoy GOK)", "17476", "Donskoy"),
    "KAZ0270": ("Bolashak Mine (Donskoy GOK)", "17476", "Donskoy"),
    "KAZ0003": ("Lead plant (Ust-Kamenogorsk metallurgical complex)", "06886", "Ust Kamenogorsk Pb Smelter"),
    "KAZ0061": ("Altay concentrator (Altay GOK)", "06888", "Altay Concentrator"),
    "KAZ0062": ("Ridder concentrator (Ridder GOK)", "06877", "Ridder Concentrator"),
    "KAZ0070": ("Sayak Mine", "08769", "Sayak"),
    "KAZ0071": ("Shartykul Mine", "08789", "Shatyrkul"),
    "KAZ0072": ("50 let Oktyabrya", "13265", "50 Years of October"),
    "KAZ0076": ("Nurkazgan Mine", "08612", "Nurkazgan"),
    "KAZ0078": ("Aktogay Mine", "07909", "Aktogay"),
    "KAZ0079": ("Bozshakol Mine", "08032", "Bozshakol"),
    "KAZ0080": ("Artemyevskiy Mine (East Region complex)", "07953", "Artemyevsky"),
    "KAZ0261": ("Artemyevsky Mine (East Region complex)", "07953", "Artemyevsky"),
    "KAZ0081": ("Irtyshskiy Mine (East Region complex)", "08342", "Irtyshsky"),
    "KAZ0262": ("Irtyshsky Mine", "08342", "Irtyshsky"),
    "KAZ0082": ("Orlovsky Mine (East Region complex)", "08624", "Orlovsky"),
    "KAZ0085": ("Ridder-Sokolny Mine", "08380", "Ridder-Sokolny Mine"),
    "KAZ0087": ("Tishinsky Mine", "08378", "Tishinsky Mine"),
    "KAZ0264": ("Tishinsky Mine (Ridder GOK)", "08378", "Tishinsky Mine"),
    "KAZ0089": ("Varvara Mine", "13883", "Varvara"),
    "KAZ0098": ("Balkhash copper smelting and refinery plant", "07972", "Balkhash Smelter"),
    "KAZ0100": ("Zhezkazgan copper smelting and refinery plant", "08971", "Zhezkazgan Smelter"),
    "KAZ0114": ("Bakyrchik Mine (Kyzyl Project)", "06889", "Kyzyl"),
    "KAZ0115": ("Vasilkovsky Mine", "08377", "Altyntau Kokshetau"),
    "KAZ0116": ("Suzdal Mine", "13839", "Suzdal"),
    "KAZ0147": ("Zhairem Mine (Zhairem GOK)", "06900", "Zhairem"),
    "KAZ0211": ("Koktaszhal Mine", "13598", "Koktaszhal"),
    "KAZ0259": ("Shaimerden Mine", "13821", "Shaimerden"),
    "UZB0014": ("Sary-Cheku Mine (AO Almalyk mining and metallurgical complex)", "07010", "Sary Cheku Mine"),
    "UZB0035": ("Sary-Cheku Mine (Almalyk mining and metallurgical complex)", "07010", "Sary Cheku Mine"),
    "KGZ0015": ("Bozymchak Mine", "08033", "Bozymchak"),
    "KGZ0016": ("Taldybulak Levoberezhny Mine", "08858", "Taldybulak Levoberezhny"),
    "KGZ0018": ("Kumtor Mine", "13604", "Kumtor"),
    "KGZ0019": ("Makmal Mine", "14492", "Makmal"),
    "ARM0004": ("Agarak copper-molybdenum mining and processing complex (ACMC)", "14830", "Agarak"),
    "ARM0005": ("Shahumian Mine", "05948", "Kapan"),
    "ARM0006": ("Kajaran Mine", "05950", "Kajaran"),
    "ARM0007": ("Teghout Mine", "13853", "Teghout"),
}

# Jasansky reporting ID -> ICMM ID, ISO3, exact source name.
# Balkhash Smelter (COM00089.00) splits one year into own and purchased feed, so it is held instead of summed.
# Aktogay, Artemyevsky, Nikolayevsky and Orlovsky only report oxide, sulphide or polymetallic ore or metal calculated from grades, so nothing is usable.
# Both ICMM Kosmurun records and the Belousov spelling need review. Coal, iron ore and steel histories 
# belong to GEM assets and wait for the GEM workbooks.
HISTORY_LINKS = {
    "COM00014.00": ("ICMM07908", "KAZ", "Akbastau"),
    "COM00163.00": ("ICMM08032", "KAZ", "Bozshakol"),
    "COM00578.00": ("ICMM08342", "KAZ", "Irtyshsky"),
    "COM00673.00": ("ICMM08421", "KAZ", "Kounrad"),
    "COM00928.00": ("ICMM08612", "KAZ", "Nurkazgan"),
    "COM01141.00": ("ICMM08769", "KAZ", "Sayak"),
    "COM01171.00": ("ICMM08789", "KAZ", "Shatyrkul"),
    "COM01421.00": ("ICMM08969", "KAZ", "Zhezkazgan Annensky"),
    "COM01423.00": ("ICMM08970", "KAZ", "Zhezkazgan North"),
    "COM01424.00": ("ICMM08971", "KAZ", "Zhezkazgan Smelter"),
    "COM01425.00": ("ICMM08972", "KAZ", "Zhezkazgan South and Stepnoy"),
    "COM00164.00": ("ICMM08033", "KGZ", "Bozymchak"),
    "COM01253.00": ("ICMM08858", "KGZ", "Taldybulak Levoberezhny"),
    "COM01418.00": ("ICMM08967", "TJK", "Zeravshan"),
}
