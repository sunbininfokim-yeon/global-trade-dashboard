"""Track gauge of every route, in millimetres, by route key.

One number is the whole route. Two mean the line meets, or carries, a second
gauge: coal and ore are reloaded, or wagons change bogies, where they meet.
By country unless a railway differs from its country's usual gauge. Written by
hand from general references (the CIA World Factbook's railways entry, and the
named railway's own article); China's and Mongolia's border line is from
Mongolian Mining Corporation's 2025 interim results.
"""
CAPE, METRE, YARD, STANDARD, RUSSIAN, IRISH, INDIAN = 1067, 1000, 914, 1435, 1520, 1600, 1676
SOURCE = {"title": "CIA World Factbook: Railways", "url": "https://www.cia.gov/the-world-factbook/about/archives/2023/field/railways"}
BREAK = "중국 국경에서 표준궤로 바뀌어 옮겨 싣거나 대차를 바꿉니다."
GAUGE = {
    # Africa
    "zaf-coal-richards-bay": [CAPE], "zaf-iron-saldanha": [CAPE], "zaf-manganese-gqeberha": [CAPE], "lobito": [CAPE], "tazara": [CAPE],
    "moz-nacala": [CAPE], "moz-beira": [CAPE],
    "gin-simandou": [STANDARD], "gin-cbg-kamsar": [STANDARD], "gin-dapilon": [STANDARD], "gab-transgabon": [STANDARD], "mrt-nouadhibou": [STANDARD],
    # China, Mongolia, Australia
    **dict.fromkeys(("chn-daqin", "chn-shuohuang", "chn-xinyan-rizhao", "chn-shitai-qingdao", "chn-wari", "chn-tangbao", "chn-haoji"), [STANDARD]),
    "mng-tavantolgoi-gantsmod": [RUSSIAN, STANDARD], "mng-erdenet-erenhot": [RUSSIAN, STANDARD],
    "aus-newman-port-hedland": [STANDARD], "aus-tom-price-dampier": [STANDARD], "aus-tom-price-cape-lambert": [STANDARD], "aus-hunter-newcastle": [STANDARD],
    "aus-goonyella-hay-point": [CAPE], "aus-blackwater-gladstone": [CAPE], "aus-newlands-abbot-point": [CAPE],
    # Brazil
    "bra-carajas-sao-luis": [IRISH], "bra-minas-tubarao": [METRE], "bra-minas-itaguai": [IRISH],
    # Across Eurasia's borders
    **dict.fromkeys(("rus-chn-manzhouli-coal", "rus-chn-suifenhe-coal", "rus-chn-tongjiang-iron", "rus-chn-manzhouli-ore", "kaz-chn-aktogay", "mng-chn-khangi", "mng-chn-erenhot-iron"), [RUSSIAN, STANDARD]),
    "kaz-rus-ust-luga": [RUSSIAN],
    "pak-karachi-sahiwal": [INDIAN], "pak-thar-karachi": [INDIAN], "pak-reko-diq-karachi": [INDIAN], "pak-chn-khunjerab": [INDIAN, STANDARD],
    "lao-chn-kunming": [STANDARD],
    # The former Soviet Union
    **dict.fromkeys((
        "kaz-rus-reftinskaya", "kaz-uranium-aktau", "kaz-khromtau-aktobe", "uzb-tkm-almalyk", "uzb-rus-navoi",
        "tjk-uzb-coal", "kgz-kara-keche", "aze-geo-poti", "geo-madneuli-poti", "geo-chiatura-poti",
        "blr-rus-ust-luga", "ukr-chop", "ukr-izov", "ukr-pivdennyi",
    ), [RUSSIAN]),
    "kaz-chn-rudny": [RUSSIAN, STANDARD], "kaz-chn-bozshakol": [RUSSIAN, STANDARD], "chn-kgz-uzb": [STANDARD, RUSSIAN],
    # More of Africa, and Latin America
    **dict.fromkeys(("sle-tonkolili-pepel", "gha-nsuta-takoradi", "zwe-shurugwi-beira", "zwe-gwanda-maputo", "zaf-chrome-maputo", "zaf-palabora-richards-bay", "nam-tsumeb-walvis-bay", "nam-rossing-walvis-bay", "nam-ariamsvlei-luderitz"), [CAPE]),
    **dict.fromkeys(("dza-gara-djebilet", "dza-ouenza-annaba", "mar-khouribga-casablanca", "lbr-yekepa-buchanan", "per-cerro-callao", "per-pillones-matarani", "per-cuajone-ilo", "col-cerrejon", "mex-nacozari-guaymas"), [STANDARD]),
    **dict.fromkeys(("tun-metlaoui-sfax", "chl-chuquicamata-mejillones", "chl-colorados-huasco", "bol-san-cristobal"), [METRE]),
    # South and Southeast Asia, and the Middle East
    **dict.fromkeys(("ind-kirandul-vizag", "ind-joda-paradip", "ind-talcher-paradip", "ind-damanjodi-vizag"), [INDIAN]),
    **dict.fromkeys(("idn-tanjung-enim-tarahan", "idn-tanjung-enim-kertapati"), [CAPE]),
    "vnm-lao-cai-hai-phong": [METRE],
    **dict.fromkeys(("irn-gol-gohar-bandar-abbas", "irn-bafq-bandar-abbas", "irn-sangan-bafq", "sau-jalamid-ras-al-khair", "sau-baitha-ras-al-khair", "tur-divrigi-iskenderun"), [STANDARD]),
    "bra-trombetas": [], "bra-juruti": [],  # not found in any source
    "rus-norilsk-dudinka": [RUSSIAN], "ven-ciudad-piar": [STANDARD], "tur-guleman-iskenderun": [STANDARD],
    "chl-teniente-ventanas": [INDIAN], "chl-andina-ventanas": [INDIAN], "col-la-loma-cienaga": [YARD],
}
NOTES = {
    **dict.fromkeys(("bra-trombetas", "bra-juruti"), "이 철도의 궤간을 적은 자료를 찾지 못했습니다."),
    **{k: BREAK for k in ("rus-chn-manzhouli-coal", "rus-chn-suifenhe-coal", "rus-chn-manzhouli-ore", "kaz-chn-aktogay", "mng-chn-khangi", "mng-chn-erenhot-iron", "mng-erdenet-erenhot", "kaz-chn-rudny", "kaz-chn-bozshakol")},
    "rus-chn-tongjiang-iron": "러시아는 광궤, 중국은 표준궤입니다. 아무르강 다리에서 만납니다.",
    "mng-tavantolgoi-gantsmod": "몽골 구간은 광궤이고, 짓고 있는 국경 구간은 광궤와 표준궤를 함께 놓습니다.",
    "chn-kgz-uzb": "중국은 표준궤, 우즈베키스탄은 광궤입니다. 키르기스스탄 안에서 두 궤간이 만날 계획입니다.",
    "pak-chn-khunjerab": "파키스탄은 광궤, 중국은 표준궤라 이어지더라도 궤간이 다릅니다.",
}


def gauge(key):
    return {"mm": GAUGE[key], "note_ko": NOTES.get(key, "")}
