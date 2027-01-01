"""Reviewed Southeast Asian additions: USGS facility links and points, and dated production histories.

Every pair below was read in both sources. Rows with two candidates, another operator or a doubtful place stay unlinked.
"""

# USGS facility ID -> exact annual name, ICMM ID, exact ICMM name.
# Unlinked on purpose:
# - PHL0046 Runruno, PHL0063 Urbiztondo, PHL0143 Legazpi: the ICMM point lies in another province than the USGS mine.
# - PHL0043 Acupan, PHL0081 Libjo, PHL0065 and PHL0077 Santa Cruz: two or more ICMM candidates.
# - PHL0025, PHL0076, PHL0085, PHL0086 Homonhon: four operators, one ICMM point.
# - LAO0022 Sepon plant: USGS names another operator than for the Sepon mine. PHL0045 Masbate plant: the same.
# - IDN0088 Mt Muro: the operator printed for 2024 is a former owner. MMR0057 Namtu smelter: not at the Bawdwin mine.
# - IDN0043, IDN0044, IDN0045, IDN0109, IDN0111, IDN0113, IDN0114, IDN0154, IDN0156: ICMM groups of many plants and mines.
YEARBOOK_LINKS = {
    "IDN0005": ("Tayan Mine", "08869", "Tayan"),
    # ICMM files this Indonesian island under Timor-Leste. site_fixes.py corrects the country.
    "IDN0050": ("Wetar Mine", "08937", "Wetar"),
    "IDN0055": ("Wetar solvent extraction- electrowinning facility", "08937", "Wetar"),
    "IDN0053": ("Smelter and refinery in Gresik", "08706", "Gresik Refinery"),
    "IDN0082": ("Toka Tindung Mine", "14626", "Toka Tindung"),
    "IDN0084": ("Bakan Mine", "07969", "Bakan"),
    "IDN0107": ("Mine in Morowali", "08693", "PT Central Omega Resources Tbk"),
    "IDN0158": ("Pakal Island Mine", "22376", "Pulau Pakal"),
    "KHM0009": ("Okvau gold mine", "13710", "Okvau"),
    "LAO0021": ("Phu Kham copper-gold mine", "15104", "Phu Kham"),
    "LAO0026": ("Ban Houayxai gold-silver mine", "13319", "Ban Houayxai"),
    # One ICMM point covers the whole Monywa complex, which has two operators.
    "MMR0035": ("Letpadaung copper mine", "14287", "Monywa"),
    "MMR0036": ("Sabetaung copper mine", "14287", "Monywa"),
    "MMR0037": ("Kyisintaung copper mine", "14287", "Monywa"),
    "MMR0038": ("Letpadaung solvent extraction electrowinning plant", "14287", "Monywa"),
    "MMR0039": ("Monywa solvent extraction electrowinning plant", "14287", "Monywa"),
    "MMR0054": ("Bawdwin lead-zinc mine", "07248", "Bawdwin Mine"),
    "MMR0070": ("Tagaung Taung (Mya Tuang) nickel mine", "15103", "Tagaung Taung"),
    "MYS0001": ("Smelter in Mukah", "22708", "Mukah"),
    "MYS0083": ("RHT Mine", "07365", "Rahman Hydraulic Tin Bhd"),
    "PHL0035": ("Toledo copper mine (Carmen mining area)", "06110", "Toledo"),
    "PHL0036": ("Lepanto Mine", "06083", "Lepanto"),
    "PHL0038": ("Padcal copper mine", "06089", "Padcal"),
    "PHL0039": ("Refinery in Leyte Industrial Development Estate", "13729", "Pasar refinery"),
    "PHL0040": ("Smelter in Leyte Industrial Development Estate", "13729", "Pasar refinery"),
    "PHL0042": ("Maco gold mine", "06124", "Masara"),
    "PHL0048": ("Siana gold mine", "08802", "Siana"),
    "PHL0051": ("Co-O gold mine in Rosario Bunawan", "13393", "Co O"),
    "PHL0067": ("Cagdianao nickel mine", "21653", "Cagdianao"),
    "PHL0068": ("Carrascal nickel mine", "21667", "Carrascal Nickel Project"),
    "PHL0071": ("Toronto Narra Mine", "22346", "Palawan"),
    "PHL0072": ("Pulot Sofronio nickel mine", "22346", "Palawan"),
    "PHL0075": ("Isabela nickel mine", "17933", "Dinapigue"),
    "PHL0078": ("Cagdianao nickel mine", "08219", "FNI Cagdianao"),
    "PHL0079": ("Tagana-an nickel mine", "08312", "Hinatuan"),
    "PHL0080": ("Ipilan nickel mine", "22701", "Ipilan"),
    "PHL0082": ("LNL AM Santa Cruz Mine", "22028", "LNL AM Sta. Cruz"),
    "PHL0084": ("Cantilan nickel mine", "21658", "Cantilan Nickel Project"),
    "PHL0087": ("Banaybanay nickel laterite mine", "22702", "Banaybanay"),
    "PHL0089": ("H.Y. nickel-chromite mine", "21873", "H.Y. Nickel-Chromite"),
    "PHL0090": ("Tubay nickel mine", "15692", "Tubay"),
    "PHL0091": ("SRMI-VBMC Dinagat Mine", "22703", "SRMI-VBMC Dinagat"),
    "PHL0092": ("Santa Cruz-Candelaria nickel mine", "22673", "ZDMC Sta. Cruz-Candelaria"),
}

# USGS annual ID -> older USGS GIS ID, GIS product, exact GIS name, exact annual name. These have no ICMM site.
# Held: VNM0096 and VNM0097 Lao Cai refineries (the GIS address and point disagree), VNM0099 and VNM0100 Bong Mieu
# (one point for two mines), VNM0070 Nui Nua (another operator at Co Dinh), MMR0055 Kalaw (about 45 km apart), MMR0046
# Kyauk Pa Htoe (another operator). MMR0099, MMR0100 and link PHL0144 cite a source that this repository excludes.
POINTS = {
    "MMR0047": ("MMR024", "Gold", "Moehti Moemi Mine", "Moehti Moemi Mine"),
    "MMR0056": ("MMR080", "Lead", "Smelter in Myaung Da Kar Special Foundry Industrial Zone",
                "Plant in Myaung Da Kar Special Foundry Industrial Zone"),
    "MMR0058": ("MMR079", "Lead", "Smelter in Hmawbi", "Plant in Hmawbi"),
    "MMR0094": ("MMR068", "Tin", "Heinda Tin Mine", "Heinda tin mine"),
    "MMR0097": ("MMR069", "Tin", "Kanbauk Mine", "Kanbauk Mine"),
    "MYS0003": ("MYS021", "Bauxite", "Mine in Pengerang", "Mine in Pengerang"),
    "MYS0004": ("MYS024", "Bauxite", "Mine in Pengerang", "Mine in Pengerang"),
    "MYS0029": ("MYS083", "Gold", "Sokor Gold Field", "Ulu Sokor Mine"),
    "MYS0030": ("MYS185", "Gold", "Selinsing Gold Mine", "Mine in Bukit Selinsing Koyan"),
    "MYS0048": ("MYS130", "Manganese", "Mine in Felda Chini", "Mine in Chini"),
    "MYS0079": ("MYS279", "Tin", "Mine in Puchong", "Mine in Puchong"),
    "MYS0080": ("MYS220", "Tin", "Mine in Lahat", "Mine in Lahat"),
    "MYS0082": ("MYS196", "Tin", "Mine in Batu Gajah", "Mine in Batu Gajah"),
    "MYS0084": ("MYS214", "Tin", "Mine in Kampar", "Mine in Kampar"),
    "MYS0085": ("MYS215", "Tin", "Mine in Kampar", "Mine in Kampar"),
    "MYS0086": ("MYS186", "Tin", "Butterworth Smelter", "Butterworth Smelter"),
    "MYS0087": ("MYS190", "Tin", "Pulau Indah Smelter", "Pulau Indah Smelter"),
    "PHL0026": ("PHL038", "Chromium", "Redondo Mine", "Redondo Mine"),
    "PHL0050": ("PHL072", "Gold", "Victoria Mine", "Victoria gold mine"),
    "PHL0052": ("PHL035", "Gold", "Mindanao Mineral Processing and Refining Corp. Refinery",
                "Co-O gold processing plant in Rosario Bunawan"),
    "PHL0053": ("PHL110", "Gold", "Balabag Mine", "Balabag gold-silver mine"),
    "PHL0062": ("PHL031", "Nickel", "Dinagat Chromite-Nickel Mine", "Dinagat chromite-nickel mine"),
    "PHL0064": ("PHL022", "Nickel", "Agata Nickel Laterite Mine", "Agata nickel laterite mine"),
    "PHL0073": ("PHL021", "Nickel", "Adlay Nickel Mine", "Adlay nickel mine"),
    "PHL0074": ("PHL030", "Nickel", "Dahican Nickel Mine", "Dahican nickel mine"),
    "PHL0138": ("PHL017", "Tin", "Refinery in Rosario", "Plant in Rosario"),
    "SGP0001": ("SGP004", "Gold", "Metalor Gold Refinery", "Gold refinery in Jurong West"),
    "SGP0002": ("SGP003", "Gold", "Gold Refinery", "E-waste Refinery in Tuas"),
    "VNM0006": ("VNM088", "Bauxite", "Tan Rai Mine", "Tan Rai Mine"),
    "VNM0007": ("VNM042", "Bauxite", "Nhan Co Mine", "Nhan Co Mine"),
    # Two products of this mine differ by about 300 m in the GIS, so the point is approximate.
    "VNM0008": ("VNM176", "Copper ", "Nui Phao Mine", "Nui Phao Mine"),
    "VNM0092": ("VNM101", "Copper ", "Ta Phoi Mine", "Ta Phoi Mine"),
    "VNM0093": ("VNM100", "Copper", "Sin Quyen Copper Mine", "Sin Quyen copper mine"),
    "VNM0101": ("VNM096", "Gold", "Minh Luong Mine", "Minh Luong Mine"),
    "VNM0102": ("VNM134", "Gold", "Phuoc Son Mine", "Dak Sa Mine"),
    "VNM0103": ("VNM097", "Graphite", "Nam Thi Mine", "Nam Thi Mine"),
    "VNM0114": ("VNM015", "Lead", "Cho Dien Lead-Zinc Mine", "Cho Dien lead-zinc mine"),
    "VNM0115": ("VNM020", "Lead", "Ben Cat Refinery", "Ben Cat refinery"),
    "VNM0118": ("VNM039", "Manganese", "Toc Tat Mine", "Toc Tat Mine"),
    "VNM0119": ("VNM194", "Manganese", "Phuc Son Mine", "Mine in Chiem Hoa"),
    "VNM0120": ("VNM037", "Manganese", "Plant in Cao Bang", "Plant in Cao Bang"),
    "VNM0121": ("VNM063", "Manganese", "Plant in Phu Thu Town", "Plant in Phu Thu Town"),
    "VNM0207": ("VNM038", "Tin", "Tinh Tuc Tin Mine", "Tinh Tuc tin mine"),
    "VNM0208": ("VNM111", "Tin", "Suoi Bac Tin Mine", "Suoi Bac tin mine"),
    "VNM0209": ("VNM051", "Tin", "Mine in Sung Trai", "Mine in Ha Giang"),
    "VNM0210": ("VNM109", "Tin", "Smelter in Quy Hop", "Smelter in Quy Hop"),
    "VNM0211": ("VNM035", "Tin", "Electro-Mechanical Smelter", "Electro-mechanical facility in Tinh Tuc"),
    "VNM0212": ("VNM180", "Tin", "Smelter in Thai Nguyen", "Smelter in Thai Nguyen"),
    "VNM0213": ("VNM195", "Tin", "Smelter in Tan Quang City ", "Smelter in Trang Da"),
    "VNM0214": ("VNM081", "Tin", "Tin Ingot Smelter", "Smelter in My Hao"),
    "VNM0225": ("VNM016", "Lead", "Na Tum Mine", "Na Tum Mine"),
    "VNM0226": ("VNM183", "Zinc", "Zinc Electrolytic Plant", "Zinc electrolytic plant"),
}
APPROXIMATE = {"VNM0008"}
# Older GIS spelling or region -> annual table. The GIS writes Penang for the Pulau Indah smelter, but its point is in
# Selangor like the annual address.
DIVISIONS = {
    "MMR0047": ("Mandalay Region", "Mandalay"),
    "MMR0056": ("Yangon Region", "Yangon"),
    "MMR0058": ("Yangon Region", "Yangon"),
    "MMR0094": ("Tanintharyi Region", "Tanintharyi"),
    "MMR0097": ("Tanintharyi Region", "Tanintharyi"),
    "MYS0086": ("Penang", "Pulau Pinang"),
    "MYS0087": ("Penang", "Selangor"),
    "PHL0026": ("Caraga", "Dinagat Islands"),
    "PHL0050": ("Cordillera Administrative Region", "Benguet"),
    "PHL0052": ("Caraga", "Agusan del Sur"),
    "PHL0053": ("Zamboanga Peninsula", "Zamboanga del Sur"),
    "PHL0062": ("Caraga", "Dinagat Islands"),
    "PHL0064": ("Caraga", "Agusan del Norte"),
    "PHL0073": ("Caraga", "Surigao del Sur"),
    "PHL0074": ("Caraga", "Surigao del Sur"),
    "PHL0138": ("Calabarzon", "Cavite"),
    "SGP0001": ("West Region", "NA"),
    "SGP0002": ("West Region", "NA"),
}
# Spelling variants, a joint venture and its foreign partner (MMR0094), and two units of one Lao Cai group (VNM0093).
OPERATORS = {
    "MMR0094": ("Myanmar Pongpipat Co., Ltd.", "MPC-ME2 Joint Enterprise"),
    "MMR0097": ("Kanbauk Tin Tungsten Co., Ltd. ", "Kanbauk Tin Tungsten Co., Ltd."),
    "MYS0004": ("Tropical City (M) Sdn. Bhd.", "Tropical City Sdn. Bhd."),
    "MYS0086": ("Malaysia Smelting Corp. Bhd. ", "Malaysia Smelting Corp. Bhd. (MSC)"),
    "MYS0087": ("Malaysia Smelting Corp. Bhd. ", "Malaysia Smelting Corp. Bhd. (MSC)"),
    "PHL0026": ("Krominco, Inc.", "Krominco Inc."),
    "PHL0053": ("TVI Resource Development (Philippines), Inc.", "TVI Resource Development Philippines Inc."),
    "PHL0064": ("Agata Mining Ventures, Inc. (AMVI)", "Agata Mining Ventures Inc."),
    "PHL0073": ("CTP Construction & Mining Corp.", "CTP Construction and Mining Corp."),
    "PHL0074": ("CTP Construction & Mining Corp.", "CTP Construction and Mining Corp."),
    "PHL0138": ("O.M. Manufacturing Philippines, Inc. ", "O.M. Manufacturing Philippines Inc."),
    "SGP0001": ("Metalor Technologies Singapore Pte. Ltd.", "Metalor Technologies Singapore (Pte.) Ltd."),
    "SGP0002": ("SPM Refinery Pte. Ltd.", "SPM Refinery (Pte.) Ltd."),
    "VNM0006": ("Vietnam National Coal-Mineral Industries Group (VINACOMIN)", "Vietnam National Coal and Mineral Industries Group (VINACOMIN)"),
    "VNM0007": ("Vietnam National Coal-Mineral Industries Group (VINACOMIN)", "Vietnam National Coal and Mineral Industries Group (VINACOMIN)"),
    "VNM0093": ("Sin Quyen-Lao Cai Copper Mining Co.", "Lao Cai Copper Refining Co."),
    "VNM0115": ("Thye Ming Industrial Co., Ltd.", "Thye Ming (Vietnam) Industrial Co., Ltd."),
    "VNM0118": ("Cao Bang Manganese Industry Corp. (CAMICO)", "Cao Bang Manganese Industry JSC (CAMICO)"),
    "VNM0120": ("Cao Bang Manganese Industry Corp. (CAMICO)", "Cao Bang Manganese Industry JSC (CAMICO)"),
    "VNM0207": ("Cao Bang Minerals & Metallurgy JSC (CMAMC)", "Cao Bang Minerals & Metallurgy JSC"),
    "VNM0211": ("Cao Bang Minerals & Metallurgy JSC (CMAMC)", "Cao Bang Minerals & Metallurgy JSC"),
    "VNM0225": ("Crowe, Schaffalitzky & Associates (Csa)", "Crowe, Schaffalitzky & Associates"),
}

# Jasansky reporting ID -> ICMM ID, ISO3, exact source name.
HISTORY_LINKS = {
    "COM00865.00": ("ICMM14195", "IDN", "Mt Muro"),
    "COM01002.00": ("ICMM22370", "IDN", "Pomalaa"),
    "COM01003.00": ("ICMM08666", "IDN", "Pongkor and Cibaliung"),
    "COM01028.00": ("ICMM08693", "IDN", "PT Central Omega Resources Tbk"),
}
# The database reports the Pomalaa mine and smelter under one ID. ICMM has a point for each.
PROCESSING_SITES = {"COM01002.00": ("ICMM18181", "Pomalaa Smelter")}
OUTPUT = {"Nickel in ferronickel": "nickel"}

# Indonesian coal: reporting ID -> GEM ID, exact source name and current asset name. The company in the source is the only listed owner of
# one GEM mine, or the pit has the same name and owner group. Tonnages of shared years were compared before linking.
# Held: PT Adaro Indonesia, PT Kitadin and Balangan (several GEM mines), Tanjung Enim, MetCoal and Mulia/Jumbang (a
# different group of pits), Perkasa Inakakerta (another owner in GEM), Teguh Sinarabadi with Firman Ketaun Perkasa (two
# mines), Mamahak, Ombilin, Peranap, Sarongga and others without a matching GEM mine.
COAL = {
    "COM00071.00": ("gem-gcmt:M0657", "Asam-Asam", "Asam-Asam Coal Mine"),
    "COM00090.00": ("gem-gcmt:M1483", "Bangun Olahsarana Sukses", "BOS Coal Mine"),
    "COM00105.00": ("gem-gcmt:M0659", "Batulicin", "Batulicin Coal Mine"),
    "COM00134.00": ("gem-gcmt:M0662", "Binungan", "Binungan Coal Mine"),
    "COM00644.00": ("gem-gcmt:M0688", "Kideco", "Pasir Coal Mine"),
    "COM00646.00": ("gem-gcmt:M4089", "KIM BLOK", "KIM Coal Mine"),
    "COM00650.00": ("gem-gcmt:M0677", "Kintap", "Kintap Coal Mine"),
    "COM00711.00": ("gem-gcmt:M0679", "Lati", "Lati Coal Mine"),
    "COM00992.00": ("gem-gcmt:M4488", "Pit Bajau Bulungan Kaltara", "GTB Coal Mine"),
    "COM01017.00": ("gem-gcmt:M0652", "PT Adimitra Baratama Nusantara", "ABN Coal Mine"),
    "COM01019.00": ("gem-gcmt:M0654", "PT Antang Gunung Meratus", "AGM Coal Mine"),
    "COM01021.00": ("gem-gcmt:M3243", "PT Baramulti Suksessarana Tbk", "BSSR Coal Mine"),
    "COM01022.00": ("gem-gcmt:M1508", "PT Barasentosa Lestari", "BSL Coal Mine"),
    "COM01025.00": ("gem-gcmt:M0660", "PT Bharinto Ekatama", "Bharinto Ekatama Coal Mine"),
    "COM01026.00": ("gem-gcmt:M0661", "PT Borneo Indobara", "Borneo Indobara Coal Mine"),
    "COM01029.00": ("gem-gcmt:M1489", "PT Gunungbayan Pratamacoal", "GBP Coal Mine"),
    "COM01030.00": ("gem-gcmt:M0673", "PT Indominco Mandiri", "Indominco Mandiri Coal Mine"),
    "COM01031.00": ("gem-gcmt:M1509", "PT Indomining", "Indomining Coal Mine"),
    "COM01032.00": ("gem-gcmt:M0671", "PT Insani Baraperkasa", "IBP Coal Mine"),
    "COM01033.00": ("gem-gcmt:M4066", "PT Internasional Prima Coal", "IPC Coal Mine"),
    "COM01034.00": ("gem-gcmt:M1368", "PT Jorong Barutama Greston", "JBG Coal Mine"),
    "COM01036.00": ("gem-gcmt:M0678", "PT Kaltim Prima Coal", "KPC Operation Coal Mine"),
    "COM01037.00": ("gem-gcmt:M4098", "PT Karya Usaha Pertiwi", "KUP Coal Mine"),
    "COM01039.00": ("gem-gcmt:M0711", "PT Mahakam Sumber Jaya", "MSJ Coal Mine"),
    "COM01041.00": ("gem-gcmt:M3259", "PT Multi Tambangjaya Utama", "MTU Coal Mine"),
    "COM01042.00": ("gem-gcmt:M0684", "PT Mustika Indah Permai", "MIP Adaro Coal Mine"),
    "COM01043.00": ("gem-gcmt:M4171", "PT Santan Batubara", "SB Coal Mine"),
    "COM01045.00": ("gem-gcmt:M1505", "PT Triaryani", "Triaryani Coal Mine"),
    "COM01046.00": ("gem-gcmt:M4211", "PT Trisensa Mineral Utama", "TMU Coal Mine"),
    "COM01047.00": ("gem-gcmt:M4207", "PT Trisula Kencana Sakti", "TKS Coal Mine"),
    "COM01048.00": ("gem-gcmt:M0716", "PT Trubaindo Coal Mining", "Trubaindo Coal Mine"),
    "COM01115.00": ("gem-gcmt:M0695", "Sambarata", "Sambarata Coal Mine"),
    "COM01137.00": ("gem-gcmt:M0714", "Satui", "Satui Coal Mine"),
    "COM01148.00": ("gem-gcmt:M4181", "Senakin", "Senakin Coal Mine"),
    "COM01299.00": ("gem-gcmt:M6762", "Tuhup", "Tuhup Coal Mine"),
    "COM01348.00": ("gem-gcmt:M0706", "Wahana Baratama", "WBM Coal Mine"),
}
