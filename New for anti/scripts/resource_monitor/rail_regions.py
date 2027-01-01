#!/usr/bin/env python3
"""Representative mineral rail routes of China, Mongolia, Australia, Brazil and
across the borders of Eurasia, inside the former Soviet Union, in more of
Africa than rail_africa.py names, in Latin America, in South and
Southeast Asia, and in the Middle East.

Everything is done by rail_africa.py: the same rules for owners and articles,
the same way of following Natural Earth's tracks. This file only names the
routes. Owners, funders and articles are written by hand in
rail_<region>_inputs.json.

A line that ends at a border or an inland town has no PortWatch port: `port`
is None, and `end_town` is Natural Earth's town when it has one.

    python rail_regions.py --cache DIR [--region asia_oceania|brazil|eurasia|cis|africa_more|latin|asia_south|mideast]
"""
import argparse
import json
from pathlib import Path

from rail_africa import publish

HERE = Path(__file__).parent
UNSURE_ROUTE = "이 광산의 물량이 이 길로 가는지는 확인하지 못함"

ASIA_OCEANIA = [
    {"key": "chn-daqin", "group": "cn", "name_ko": "다퉁 → 친황다오", "via_ko": "다친선", "countries": ["CHN"], "commodities": ["coal"],
     "start": "gem-gcmt:M0358", "start_ko": "타산 탄광", "rule_ko": "다퉁 일대에서 가동 중이고 위치가 정확한 탄광 가운데 최근 생산량이 가장 큰 곳", "via": [], "until": ("Datong", "Qinhuangdao", "Changping"), "port": "port1072", "port_ko": "친황다오"},
    {"key": "chn-shuohuang", "group": "cn", "name_ko": "선무 → 황화항", "via_ko": "선수오선·수오황선", "countries": ["CHN"], "commodities": ["coal"], "no_track": True,
     "start": "gem-gcmt:M0202", "start_ko": "다류타 탄광", "rule_ko": "선무 일대의 중국선화 탄광 가운데 직접 고른 곳", "via": [], "port": "port154", "port_ko": "황화"},
    {"key": "chn-xinyan-rizhao", "group": "cn", "name_ko": "산시 남부 → 르자오", "via_ko": "타이자오선·신옌선(진청·신샹·허쩌 경유)", "countries": ["CHN"], "commodities": ["coal"],
     "start": "gem-gcmt:M0218", "start_ko": "가오허 탄광(창즈)", "rule_ko": "창즈·진청 일대에서 가동 중이고 위치가 정확한 탄광 가운데 최근 생산량이 가장 큰 곳. 이 탄광의 석탄이 이 항으로 가는지는 확인하지 못함", "via": ["Jincheng", "Xinxiang", "Heze"], "port": "port1105", "port_ko": "르자오"},
    {"key": "chn-shitai-qingdao", "group": "cn", "name_ko": "양취안 → 칭다오", "via_ko": "스타이선·스더선·자오지선(스자좡·지난 경유)", "countries": ["CHN"], "commodities": ["coal"],
     "start": "gem-gcmt:M0406", "start_ko": "양취안 2호 탄광", "rule_ko": "양취안 일대에서 가동 중이고 위치가 정확한 탄광 가운데 최근 생산량이 가장 큰 곳. 이 탄광의 석탄이 이 항으로 가는지는 확인하지 못함", "via": ["Shijiazhuang", "Dezhou", "Jinan"], "port": "port1069", "port_ko": "칭다오"},
    {"key": "chn-wari", "group": "cn", "name_ko": "산시 뤼량 → 르자오", "via_ko": "와르선(석탄 전용 중량선)", "countries": ["CHN"], "commodities": ["coal"], "no_track": True,
     "start": "gem-gcmt:M0384", "start_ko": "샤오자와 탄광(싱현)", "rule_ko": "와르선이 시작하는 싱현에서 생산량이 큰 탄광. 이 노선을 쓰는지는 확인하지 못함", "via": [], "port": "port1105", "port_ko": "르자오"},
    {"key": "chn-tangbao", "group": "cn", "name_ko": "네이멍구 준거얼 → 차오페이뎬", "via_ko": "탕바오선(탕산~바오터우)", "countries": ["CHN"], "commodities": ["coal"], "no_track": True,
     "start": "gem-gcmt:M0341", "start_ko": "헤이다이거우 노천탄광", "rule_ko": "준거얼 일대에서 가동 중이고 위치가 정확한 탄광 가운데 최근 생산량이 가장 큰 곳. 이 탄광의 석탄이 이 노선으로 가는지는 확인하지 못함", "via": [], "port": "port1195", "port_ko": "차오페이뎬"},
    {"key": "chn-haoji", "group": "cn", "name_ko": "네이멍구·산시 → 지안(중부)", "via_ko": "하오지선", "countries": ["CHN"], "commodities": ["coal"], "no_track": True,
     "start": "gem-gcmt:M0200", "start_ko": "다하이쩌 탄광", "rule_ko": "하오지철도와 함께 전용선을 짓는다고 회사가 공시한 탄광", "via": [], "port": None, "end_town": "Jian", "port_ko": "지안(장시성)"},
    {"key": "aus-newman-port-hedland", "group": "au-pilbara", "name_ko": "뉴먼 → 포트헤들랜드", "via_ko": "BHP 뉴먼선", "countries": ["AUS"], "commodities": ["iron_ore"],
     "start": "gem-giomt:P100000128037", "start_ko": "마운트뉴먼 광산", "rule_ko": "이 노선이 시작하는 광산", "via": [], "port": "port955", "port_ko": "포트헤들랜드"},
    {"key": "aus-tom-price-dampier", "group": "au-pilbara", "name_ko": "톰프라이스 → 댐피어", "via_ko": "리오틴토 필바라 철도망", "countries": ["AUS"], "commodities": ["iron_ore"],
     "start": "gem-giomt:P100000128070", "start_ko": "파라버두 광산", "rule_ko": "톰프라이스를 지나는 이 노선의 남쪽 끝에 있는 광산", "via": ["Tom Price"], "port": "port276", "port_ko": "댐피어"},
    {"key": "aus-tom-price-cape-lambert", "group": "au-pilbara", "name_ko": "톰프라이스 → 케이프램버트", "via_ko": "리오틴토 필바라 철도망", "countries": ["AUS"], "commodities": ["iron_ore"],
     "start": "gem-giomt:P100000128070", "start_ko": "파라버두 광산", "rule_ko": "톰프라이스를 지나는 노선의 남쪽 끝에 있는 광산. 광산과 항만을 하나의 망으로 운영해 이 광산의 광석이 이 항으로 가는지는 확인하지 못함", "via": ["Tom Price"], "port": "port981", "port_ko": "케이프램버트(포트월컷)"},
    {"key": "aus-goonyella-hay-point", "group": "au-qld", "name_ko": "보언 분지 북부 → 헤이포인트", "via_ko": "구니엘라선", "countries": ["AUS"], "commodities": ["coal"],
     "start": "gem-gcmt:M0043", "start_ko": "구니엘라 리버사이드 탄광", "rule_ko": "이 노선의 이름이 된 탄광", "via": [], "port": "port458", "port_ko": "헤이포인트"},
    {"key": "aus-blackwater-gladstone", "group": "au-qld", "name_ko": "보언 분지 남부 → 글래드스톤", "via_ko": "블랙워터선, 록햄프턴 경유", "countries": ["AUS"], "commodities": ["coal"],
     "start": "gem-gcmt:M0011", "start_ko": "블랙워터 탄광", "rule_ko": "이 노선의 이름이 된 탄광", "via": ["Rockhampton"], "port": "port398", "port_ko": "글래드스톤"},
    {"key": "aus-newlands-abbot-point", "group": "au-qld", "name_ko": "콜린스빌 → 애벗포인트", "via_ko": "뉴랜즈선, 보언 경유", "countries": ["AUS"], "commodities": ["coal"],
     "start": "gem-gcmt:M0035", "start_ko": "드레이크 탄광", "rule_ko": "콜린스빌 근처에서 가동 중이고 위치가 정확한 탄광 가운데 최근 생산량이 가장 큰 곳", "via": ["Bowen"], "port": "port0", "port_ko": "애벗포인트"},
    {"key": "aus-hunter-newcastle", "group": "au-nsw", "name_ko": "헌터밸리 → 뉴캐슬", "via_ko": "싱글턴·메이틀랜드 경유", "countries": ["AUS"], "commodities": ["coal"],
     "start": "gem-gcmt:M0075", "start_ko": "마운트아서 탄광", "rule_ko": "머스웰브룩·싱글턴 일대에서 가동 중이고 위치가 정확한 탄광 가운데 최근 생산량이 가장 큰 곳", "via": ["Singleton", "Maitland"], "port": "port816", "port_ko": "뉴캐슬"},
    {"key": "mng-tavantolgoi-gantsmod", "group": "mn", "name_ko": "타반톨고이 → 가순수하이트 → 간치마오두", "via_ko": "국경 구간은 공사 중", "countries": ["MNG", "CHN"], "commodities": ["coal"], "no_track": True,
     "start": "gem-gcmt:M0736", "start_ko": "타반톨고이 탄광", "rule_ko": "이 노선이 시작하는 탄광", "via": [], "port": None, "port_ko": "간치마오두(중국 국경)"},
    {"key": "mng-erdenet-erenhot", "group": "mn", "name_ko": "에르데네트 → 자민우드 → 얼롄", "via_ko": "몽골 종단철도, 울란바토르 경유", "countries": ["MNG", "CHN"], "commodities": ["copper"],
     "start": "icmm:ICMM13442", "start_ko": "에르데네트 광산", "rule_ko": "구리 정광을 이 철도로 내보내는 광산", "via": ["Ulaanbaatar", "Buyant-Uhaa"], "port": None, "end_town": "Erenhot", "port_ko": "얼롄(중국 국경)"},
]
BRAZIL = [
    {"key": "bra-carajas-sao-luis", "group": "br-north", "name_ko": "카라자스 → 상루이스(폰타다마데이라)", "via_ko": "카라자스 철도, 마라바 경유", "countries": ["BRA"], "commodities": ["iron_ore", "manganese", "copper"],
     "start": "gem-giomt:P100000128206", "start_ko": "세하노르치 광산", "rule_ko": "카라자스 철도의 원래 시작점에 있는 광산. 같은 철도로 아줄 광산의 망간과 소세구·살로부 광산의 구리 정광도 나름", "via": [], "port": "port506", "port_ko": "이타키(폰타다마데이라)"},
    {"key": "bra-minas-tubarao", "group": "br-southeast", "name_ko": "미나스제라이스 → 투바랑", "via_ko": "비토리아-미나스 철도", "countries": ["BRA"], "commodities": ["iron_ore"],
     "start": "gem-giomt:P100000128136", "start_ko": "이타비라 광산", "rule_ko": "이 노선이 시작하는 광산", "via": ["Ipatinga", "Governador Valadares"], "port": "port1328", "port_ko": "투바랑"},
    {"key": "bra-minas-itaguai", "group": "br-southeast", "name_ko": "미나스제라이스 → 이타과이(세페치바)", "via_ko": "MRS 철도, 볼타헤돈다 경유", "countries": ["BRA"], "commodities": ["iron_ore"],
     "start": "gem-giomt:P100000128830", "start_ko": "카자지페드라 광산", "rule_ko": "이타과이항으로 광석을 보낸다고 회사가 공시한 광산", "via": ["Barra Mansa"], "until": ("Volta Redonda", "Nova Iguacu", "Duque de Caxias"), "port": "port2045", "port_ko": "이타과이"},
    {"key": "bra-trombetas", "group": "br-north", "name_ko": "트롬베타스 광산 → 포르투트롬베타스", "via_ko": "광산 전용선", "countries": ["BRA"], "commodities": ["bauxite"], "no_track": True,
     "start": None, "start_ko": "트롬베타스 철도 광산 쪽 끝", "rule_ko": "이 철도로 보크사이트를 강가 항만에 보내는 광산. 광산 좌표가 자료에 없어 철도 끝을 썼음", "via": [], "port": "port2373", "port_ko": "트롬베타스"},
    {"key": "bra-juruti", "group": "br-north", "name_ko": "주루치 광산 → 주루치항", "via_ko": "광산 전용선. 여기서 배로 아마존강을 내려감", "countries": ["BRA"], "commodities": ["bauxite"], "no_track": True,
     "start": "icmm:ICMM17357", "start_ko": "주루치 광산", "rule_ko": "이 노선을 쓰는 광산", "via": [], "port": "port2361", "port_ko": "주루치"},
]
EURASIA = [
    {"key": "rus-chn-manzhouli-coal", "group": "eu-rus", "name_ko": "쿠즈바스 → 자바이칼스크 → 만저우리", "via_ko": "시베리아 횡단철도·치타 경유", "countries": ["RUS", "CHN"], "commodities": ["coal"],
     "start": "gem-gcmt:M0772", "start_ko": "쿠즈바스(바차츠키 탄광)", "rule_ko": f"러시아 노선과 같은 쿠즈바스의 큰 탄광. {UNSURE_ROUTE}", "via": ["Achinsk", "Krasnoyarsk", "Tayshet", "Irkutsk", "Chita"], "port": None, "end_town": "Manzhouli", "port_ko": "만저우리(중국 국경)"},
    {"key": "rus-chn-suifenhe-coal", "group": "eu-rus", "name_ko": "남야쿠티아 → 그로데코보 → 쑤이펀허 → 무단장", "via_ko": "BAM·하바롭스크·우수리스크 경유", "countries": ["RUS", "CHN"], "commodities": ["coal"],
     "start": "gem-gcmt:M1265", "start_ko": "이나글린스카야 탄광(야쿠티아)", "rule_ko": f"네륜그리 일대에서 최근 생산량이 가장 큰 탄광. {UNSURE_ROUTE}", "via": ["Tynda", "Komsomolsk na Amure", "Khabarovsk", "Ussuriysk"], "port": None, "end_town": "Mudangiang", "port_ko": "무단장(헤이룽장성)"},
    {"key": "rus-chn-tongjiang-iron", "group": "eu-rus", "name_ko": "킴칸 → 니즈넬레닌스코예 → 퉁장", "via_ko": "아무르강 철도 다리", "countries": ["RUS", "CHN"], "commodities": ["iron_ore"], "no_track": True,
     "start": "gem-giomt:P100000129477", "start_ko": "킴칸 광산", "rule_ko": "아무르강 다리로 중국에 철광석을 보낸다고 회사가 공시한 광산", "via": [], "port": None, "end_town": "Fujin", "port_ko": "푸진(헤이룽장성)"},
    {"key": "rus-chn-manzhouli-ore", "group": "eu-rus", "name_ko": "비스트린스키 → 자바이칼스크 → 만저우리", "via_ko": "보르자 경유", "countries": ["RUS", "CHN"], "commodities": ["copper", "iron_ore"],
     "start": "icmm:ICMM08053", "start_ko": "비스트린스키 광산(자바이칼)", "rule_ko": f"구리·철광석 정광을 중국에 팔아 온 광산. {UNSURE_ROUTE}", "via": [], "port": None, "end_town": "Manzhouli", "port_ko": "만저우리(중국 국경)"},
    {"key": "kaz-chn-aktogay", "group": "eu-kaz", "name_ko": "악토가이 → 도스티크 → 아라산커우 → 우루무치", "via_ko": "카자흐스탄·중국 국경 도스티크", "countries": ["KAZ", "CHN"], "commodities": ["copper"],
     "start": "icmm:ICMM07909", "start_ko": "악토가이 광산", "rule_ko": "철도로 이틀이면 아라산커우에 닿는다고 회사가 소개한 광산", "via": [], "port": None, "end_town": "Urumqi", "port_ko": "우루무치"},
    {"key": "kaz-rus-ust-luga", "group": "eu-kaz", "name_ko": "슈바르콜 → 우스트루가", "via_ko": "페트로파블·예카테린부르크·볼로그다 경유", "countries": ["KAZ", "RUS"], "commodities": ["coal"],
     "start": "gem-gcmt:M0722", "start_ko": "슈바르콜 탄광", "rule_ko": f"카자흐스탄의 수출 탄광 가운데 직접 고른 곳. {UNSURE_ROUTE}. 2026년 10~11월에는 발트해 항만으로 가는 수송 승인이 거의 끊겼다는 보도가 있음", "via": ["Petropavlovsk", "Yekaterinburg", "Perm", "Kirov", "Vologda", "Cherepovets", "Tikhvin", "Volkhov", "Gatchina"], "port": "port1095", "port_ko": "우스트루가"},
    {"key": "mng-chn-khangi", "group": "eu-mng", "name_ko": "타반톨고이 → 준바얀 → 항기 → 만달", "via_ko": "타반톨고이~준바얀, 준바얀~항기 선", "countries": ["MNG", "CHN"], "commodities": ["coal"], "no_track": True,
     "start": "gem-gcmt:M0736", "start_ko": "타반톨고이 탄광", "rule_ko": f"이 철도의 서쪽 끝에 있는 탄광. {UNSURE_ROUTE}", "via": [], "port": None, "port_ko": "항기(중국 국경)"},
    {"key": "mng-chn-erenhot-iron", "group": "eu-mng", "name_ko": "다르항 → 자민우드 → 얼롄", "via_ko": "몽골 종단철도, 울란바토르 경유", "countries": ["MNG", "CHN"], "commodities": ["iron_ore"],
     "start": "gem-giomt:P100000129321", "start_ko": "투무르테이 광산", "rule_ko": f"다르항 일대에서 가동 중이고 위치가 정확한 철광석 광산 가운데 직접 고른 곳. {UNSURE_ROUTE}", "via": ["Ulaanbaatar", "Buyant-Uhaa"], "port": None, "end_town": "Erenhot", "port_ko": "얼롄(중국 국경)"},
    {"key": "pak-karachi-sahiwal", "group": "eu-pak", "name_ko": "카라치항 → 사히왈 석탄발전소", "via_ko": "수쿠르·물탄 경유(ML-1)", "countries": ["PAK"], "commodities": ["coal"],
     "start": "Karachi", "start_ko": "카라치", "rule_ko": "수입 석탄을 항만에서 발전소로 나르는 노선이라 출발점이 항만 도시임", "via": ["Sukkur", "Multan"], "port": None, "end_town": "Sahiwal", "port_ko": "사히왈"},
    {"key": "pak-thar-karachi", "group": "eu-pak", "name_ko": "타르 탄전 → 카라치·포트카심", "via_ko": "미르푸르카스·하이데라바드 경유. 탄전 연결선은 공사 중", "countries": ["PAK"], "commodities": ["coal"],
     "start": "gem-gcmt:M6768", "start_ko": "타르 2광구 탄광", "rule_ko": "타르 탄전에서 가동 중이고 위치가 정확한 탄광. 탄전과 기존 철도를 잇는 선은 2026년 7월 현재 공사 중이라 아직 석탄이 다니지 않음", "via": ["Hyderabad"], "port": "port775", "port_ko": "포트카심"},
    {"key": "pak-reko-diq-karachi", "group": "eu-pak", "name_ko": "레코디크 → 퀘타 → 카라치", "via_ko": "ML-3 개량 계획, 수쿠르 경유", "countries": ["PAK"], "commodities": ["copper"],
     "start": "icmm:ICMM08727", "start_ko": "레코디크 광산", "rule_ko": "2028년 생산을 목표로 하는 광산이라 아직 구리가 다니지 않음. 기존 철도를 고쳐 잇는 계획", "via": ["Quetta", "Sukkur"], "port": "port543", "port_ko": "카라치"},
    {"key": "pak-chn-khunjerab", "group": "eu-pak", "name_ko": "하벨리안 → 쿤자랍 → 카슈가르(계획)", "via_ko": "중국·파키스탄을 잇는 철도는 아직 없음", "countries": ["PAK", "CHN"], "commodities": ["coal", "copper"], "no_track": True,
     "start": "Abbottabad", "start_ko": "하벨리안(아보타바드 부근)", "rule_ko": "지금 철도가 끝나는 곳. 여기서 중국 국경까지는 계획만 있음", "via": [], "port": None, "end_town": "Kashgar", "port_ko": "카슈가르(신장)"},
    {"key": "lao-chn-kunming", "group": "eu-lao", "name_ko": "비엔티안 → 보텐 → 모한 → 쿤밍", "via_ko": "중국·라오스 철도", "countries": ["LAO", "CHN"], "commodities": ["iron_ore"], "no_track": True,
     "start": "Vientiane", "start_ko": "비엔티안", "rule_ko": "라오스 철광석이 이 철도로 나간다는 보도가 있으나 싣는 역을 확인하지 못해 철도의 남쪽 끝 도시를 썼음", "via": [], "port": None, "end_town": "Kunming", "port_ko": "쿤밍"},
]
CIS = [
    {"key": "kaz-rus-reftinskaya", "group": "cis-kaz", "name_ko": "에키바스투즈 → 레프틴스키 발전소(우랄)", "via_ko": "아스타나·페트로파블·쿠르간 경유", "countries": ["KAZ", "RUS"], "commodities": ["coal"],
     "start": "gem-gcmt:M0717", "start_ko": "보가티르 탄광", "rule_ko": "에키바스투즈에서 생산량이 가장 큰 탄광. 레프틴스키 발전소는 이 탄전 석탄의 가장 큰 해외 고객으로 보도됨", "via": ["Astana", "Kokshetau", "Petropavlovsk", "Kurgan", "Kamensk Uralskiy"], "port": None, "end_town": "Asbest", "port_ko": "아스베스트(레프틴스키 발전소 부근)"},
    {"key": "kaz-chn-rudny", "group": "cis-kaz", "name_ko": "루드니 → 아라산커우 → 우루무치", "via_ko": "아스타나·카라간다·도스티크 경유", "countries": ["KAZ", "CHN"], "commodities": ["iron_ore"],
     "start": "gem-giomt:P100000128577", "start_ko": "소콜로프·사르바이 광산", "rule_ko": "러시아 판매를 멈춘 뒤 중국으로만 수출한다고 회사가 밝힌 광산. 2026년 초에는 러시아 제철소로 일부 다시 간다는 보도도 있음", "via": ["Tobol", "Esil", "Astana", "Qaraghandy", "Aqadyr", "Ayakoz"], "port": None, "end_town": "Urumqi", "port_ko": "우루무치"},
    {"key": "kaz-chn-bozshakol", "group": "cis-kaz", "name_ko": "보즈샤콜 → 아라산커우 → 우루무치", "via_ko": "아스타나·카라간다·도스티크 경유", "countries": ["KAZ", "CHN"], "commodities": ["copper"],
     "start": "icmm:ICMM08032", "start_ko": "보즈샤콜 광산", "rule_ko": "철도로 구리 정광을 고객에게 보낸다고 회사가 소개한 광산. 정광은 대부분 중국 제련소로 감", "via": ["Astana", "Qaraghandy"], "port": None, "end_town": "Urumqi", "port_ko": "우루무치"},
    {"key": "kaz-uranium-aktau", "group": "cis-kaz", "name_ko": "자나타스 → 악타우항", "via_ko": "제즈카즈간~베이네우 선. 악타우에서 배로 카스피해를 건넘", "countries": ["KAZ"], "commodities": ["uranium_ore"], "no_track": True,
     "start": None, "start_ko": "자나타스역", "rule_ko": "우라늄 컨테이너를 모아 악타우로 보낸다고 보도된 역. 광산마다 싣는 곳은 확인하지 못함", "via": [], "port": "port16", "port_ko": "악타우"},
    {"key": "kaz-khromtau-aktobe", "group": "cis-kaz", "name_ko": "흐롬타우 → 악토베 합금철 공장", "via_ko": "칸디아가시 경유", "countries": ["KAZ"], "commodities": ["chromium"],
     "start": "icmm:ICMM17476", "start_ko": "돈스코이 광산", "rule_ko": "악토베와 악수의 합금철 공장에 크롬 정광을 대는 광산. 정광이 철도로 가는지는 확인하지 못함", "via": [], "port": None, "end_town": "Aqtobe", "port_ko": "악토베"},
    {"key": "uzb-tkm-almalyk", "group": "cis-ca", "name_ko": "알말리크 → 투르크멘바시항", "via_ko": "사마르칸트·부하라·아시가바트 경유. 여기서 배로 카스피해를 건넘", "countries": ["UZB", "TKM"], "commodities": ["copper"], "no_track": True,
     "start": "icmm:ICMM13285", "start_ko": "알말리크 선광장", "rule_ko": "2022년 12월 이 길로 유럽에 구리 정광을 처음 보낸 곳. 지금도 이 길을 쓰는지는 확인하지 못함", "via": [], "port": "port1330", "port_ko": "투르크멘바시"},
    {"key": "uzb-rus-navoi", "group": "cis-ca", "name_ko": "나보이 → 상트페테르부르크", "via_ko": "타슈켄트·아랄·오렌부르크·사마라 경유", "countries": ["UZB", "KAZ", "RUS"], "commodities": ["uranium_ore"],
     "start": "Navoi", "start_ko": "나보이", "rule_ko": "우라늄을 열차로 카자흐스탄과 러시아를 지나 상트페테르부르크항으로 보낸다고 회사 채권 자료에 나온 곳. 거쳐 가는 도시는 확인하지 못해 간선을 따름", "via": ["Tashkent", "Shymkent", "Turkistan", "Aral", "Aqtobe", "Orenburg", "Samara", "Ryazan", "Tver"], "port": "port1150", "port_ko": "상트페테르부르크"},
    {"key": "tjk-uzb-coal", "group": "cis-ca", "name_ko": "두샨베 → 데나우 → 테르메즈", "via_ko": "두샨베 서쪽 국경 경유", "countries": ["TJK", "UZB"], "commodities": ["coal"],
     "start": "Dushanbe", "start_ko": "두샨베", "rule_ko": "타지키스탄 석탄은 거의 모두 우즈베키스탄이 사지만, 싣는 역을 확인하지 못해 철도가 있는 가장 가까운 대도시를 썼음", "via": ["Denow"], "port": None, "end_town": "Termiz", "port_ko": "테르메즈"},
    {"key": "kgz-kara-keche", "group": "cis-ca", "name_ko": "카라케체 → 코치코르 → 비슈케크", "via_ko": "발릭치 경유. 카라케체~코치코르는 아직 철도가 없음", "countries": ["KGZ"], "commodities": ["coal"], "no_track": True,
     "start": "gem-gcmt:M1413", "start_ko": "카라케체 탄광", "rule_ko": "코치코르역에서 비슈케크 발전소로 가는 석탄을 싣는 탄광. 발릭치~코치코르 구간은 2026년 7월에 완공된 것으로 보도됨", "via": [], "port": None, "end_town": "Bishkek", "port_ko": "비슈케크"},
    {"key": "chn-kgz-uzb", "group": "cis-ca", "name_ko": "카슈가르 → 토루가르트 → 잘랄아바트 → 안디잔(공사 중)", "via_ko": "중국·키르기스스탄·우즈베키스탄 철도", "countries": ["CHN", "KGZ", "UZB"], "commodities": ["coal", "copper"], "no_track": True,
     "start": "Kashgar", "start_ko": "카슈가르", "rule_ko": "2024년 12월 착공한 철도. 개통 목표는 2031년으로 보도됐고 더 늦어진다는 보도도 있음. 아직 화물이 다니지 않음", "via": [], "port": None, "end_town": "Andijon", "port_ko": "안디잔"},
    {"key": "aze-geo-poti", "group": "cis-cau", "name_ko": "바쿠 → 트빌리시 → 포티항", "via_ko": "간자·트빌리시 경유. 카스피해를 건넌 화물이 이어 타는 길", "countries": ["AZE", "GEO"], "commodities": ["uranium_ore", "copper"],
     "start": "Baku", "start_ko": "바쿠", "rule_ko": "카자흐스탄 우라늄과 우즈베키스탄 구리 정광이 배에서 내려 철도로 갈아타는 곳", "via": ["Ganca", "Tbilisi"], "port": "port1016", "port_ko": "포티"},
    {"key": "geo-madneuli-poti", "group": "cis-cau", "name_ko": "카즈레티 → 포티항", "via_ko": "마르네울리·트빌리시 경유", "countries": ["GEO"], "commodities": ["copper"],
     "start": "icmm:ICMM05876", "start_ko": "마드네울리 광산", "rule_ko": "조지아산 구리 정광이 철도로 포티항에 왔다고 항만이 알린 기사와 같은 품목의 주요 광산", "via": ["Tbilisi"], "port": "port1016", "port_ko": "포티"},
    {"key": "geo-chiatura-poti", "group": "cis-cau", "name_ko": "치아투라 → 제스타포니 → 포티항", "via_ko": "제스타포니 합금철 공장 경유", "countries": ["GEO"], "commodities": ["manganese"], "no_track": True,
     "start": None, "start_ko": "치아투라역", "rule_ko": "망간 광산 도시의 철도역. 2024년 11월부터 갱내 채굴이 멈춘 것으로 보도돼 지금 광석이 다니는지는 확인하지 못함", "via": [], "port": "port1016", "port_ko": "포티"},
    {"key": "blr-rus-ust-luga", "group": "cis-west", "name_ko": "솔리고르스크 → 우스트루가항", "via_ko": "오르샤·비쳅스크·가치나 경유", "countries": ["BLR", "RUS"], "commodities": ["potash"], "no_track": True,
     "start": None, "start_ko": "솔리고르스크역", "rule_ko": "칼륨 광산 도시의 철도역. 벨라루스 칼륨비료를 러시아 항만에서 싣는다는 보도가 있음", "via": [], "port": "port1095", "port_ko": "우스트루가"},
    {"key": "ukr-chop", "group": "cis-west", "name_ko": "크리비리흐 → 르비우 → 우주호로드(슬로바키아 국경)", "via_ko": "테르노필·르비우 경유", "countries": ["UKR"], "commodities": ["iron_ore"],
     "start": "gem-giomt:P100000129374", "start_ko": "북부 광산(크리비리흐)", "rule_ko": f"크리비리흐에서 위치가 정확한 수출 광산 가운데 직접 고른 곳. {UNSURE_ROUTE}. 2026년 12월 이 국경으로 가는 광석 수송이 한때 제한된 것으로 보도됨", "via": ["Ternopil", "Lvov"], "port": None, "end_town": "Uzhgorod", "port_ko": "우주호로드(슬로바키아 국경)"},
    {"key": "ukr-izov", "group": "cis-west", "name_ko": "크리비리흐 → 코벨(폴란드 국경 방면)", "via_ko": "지토미르 경유. 폴란드행 광석은 코벨을 지나 이조우 국경으로 감", "countries": ["UKR"], "commodities": ["iron_ore"],
     "start": "gem-giomt:P100000129375", "start_ko": "중부 광산(크리비리흐)", "rule_ko": f"크리비리흐에서 위치가 정확한 수출 광산 가운데 직접 고른 곳. {UNSURE_ROUTE}", "via": ["Zhytomyr"], "port": None, "end_town": "Kovel", "port_ko": "코벨"},
    {"key": "ukr-pivdennyi", "group": "cis-west", "name_ko": "폴타바 광산 → 피우덴니항", "via_ko": "크레멘추크 경유", "countries": ["UKR"], "commodities": ["iron_ore"], "no_track": True,
     "start": "gem-giomt:P100000128675", "start_ko": "폴타바 광산(페렉스포)", "rule_ko": "흑해 항만과 철도로 펠릿을 수출하는 광산. 2025년 12월부터 흑해 수출이 막혀 서쪽 국경 철도로 돌렸다고 회사가 밝힘", "via": [], "port": "port1419", "port_ko": "피우덴니"},
    {"key": "rus-norilsk-dudinka", "group": "cis-rus", "name_ko": "노릴스크 → 두딘카", "via_ko": "노릴스크 철도. 본토 철도와 이어지지 않음", "countries": ["RUS"], "commodities": ["nickel", "copper"],
     "start": "icmm:ICMM08596", "start_ko": "노릴스크 일대 광산(타이미르)", "rule_ko": "항만과 노릴스크 사이 화물만 나르는 철도를 쓰는 곳. 금속과 중간재는 두딘카에서 배로 나감", "via": [], "port": "port308", "port_ko": "두딘카"},
]
AFRICA_MORE = [
    {"key": "dza-gara-djebilet", "group": "af-north", "name_ko": "가라제빌레트 → 베샤르 → 아르제우", "via_ko": "틴두프·베샤르 경유. 2026년 개통한 서부 광산선", "countries": ["DZA"], "commodities": ["iron_ore"], "no_track": True,
     "start": "gem-giomt:P100000128018", "start_ko": "가라제빌레트 광산", "rule_ko": "2026년 2월 이 광산의 철광석이 처음으로 철도를 타고 오랑 근처 제철소에 닿은 것으로 보도됨", "via": [], "port": "port70", "port_ko": "아르제우"},
    {"key": "dza-ouenza-annaba", "group": "af-north", "name_ko": "우엔자 → 안나바", "via_ko": "수크아흐라스 경유. 동부 광산선으로 고치는 중", "countries": ["DZA"], "commodities": ["iron_ore"], "no_track": True,
     "start": "gem-giomt:P100000128024", "start_ko": "우엔자 광산", "rule_ko": "안나바의 제철소에 철광석을 대 온 광산. 이 광산의 물량이 이 길로 가는지는 확인하지 못함", "via": [], "port": "port53", "port_ko": "안나바"},
    {"key": "mar-khouribga-casablanca", "group": "af-north", "name_ko": "쿠리브가 → 카사블랑카", "via_ko": "국영철도 인광석 노선", "countries": ["MAR"], "commodities": ["phosphate"], "no_track": True,
     "start": None, "start_ko": "쿠리브가역", "rule_ko": "인광석 광산 도시의 철도역. 같은 광산에서 조르프라스파르로는 관으로도 보내 철도로 가는 몫은 확인하지 못함", "via": [], "port": "port220", "port_ko": "카사블랑카"},
    {"key": "tun-metlaoui-sfax", "group": "af-north", "name_ko": "메틀라위 → 스팍스", "via_ko": "가프사 경유", "countries": ["TUN"], "commodities": ["phosphate"], "no_track": True,
     "start": None, "start_ko": "메틀라위역", "rule_ko": "인광석 광산 도시의 철도역. 2026년에도 스팍스항과 비료 공장으로 인광석을 나른 것으로 보도됨", "via": [], "port": "port733", "port_ko": "스팍스"},
    {"key": "lbr-yekepa-buchanan", "group": "af-west2", "name_ko": "예케파(토카데) → 부캐넌항", "via_ko": "아르셀로미탈 철도", "countries": ["LBR"], "commodities": ["iron_ore"], "no_track": True,
     "start": "gem-giomt:P100000128592", "start_ko": "웨스턴레인지 광산(토카데)", "rule_ko": "이 노선을 쓰는 광산. 국경 너머 기니의 철광석도 이 길로 내보낼 계획", "via": [], "port": "port181", "port_ko": "부캐넌"},
    {"key": "sle-tonkolili-pepel", "group": "af-west2", "name_ko": "통콜릴리 → 페펠항", "via_ko": "룬사르 경유", "countries": ["SLE"], "commodities": ["iron_ore"], "no_track": True,
     "start": "gem-giomt:P100000128844", "start_ko": "통콜릴리 광산", "rule_ko": "이 노선을 쓰는 광산", "via": [], "port": None, "port_ko": "페펠"},
    {"key": "gha-nsuta-takoradi", "group": "af-west2", "name_ko": "은수타 → 타코라디", "via_ko": "가나 서부선", "countries": ["GHA"], "commodities": ["manganese"], "no_track": True,
     "start": None, "start_ko": "타르콰역(은수타 부근)", "rule_ko": "망간 광산이 있는 은수타 바로 옆의 철도역. 철도로 나른다는 보도와 트럭만 쓴다는 보도가 엇갈림", "via": [], "port": "port1255", "port_ko": "타코라디"},
    {"key": "zwe-shurugwi-beira", "group": "af-south2", "name_ko": "슈루귀 → 하라레 → 베이라", "via_ko": "퀘퀘·무타레 경유", "countries": ["ZWE", "MOZ"], "commodities": ["chromium"], "no_track": True,
     "start": "icmm:ICMM07672", "start_ko": "셀루퀘 크롬 광산(슈루귀)", "rule_ko": "크롬 회사가 철도로 베이라와 마푸투에 제품을 보낸다고 보도된 지역의 광산. 이 광산의 물량이 이 길로 가는지는 확인하지 못함", "via": [], "port": "port137", "port_ko": "베이라"},
    {"key": "zwe-gwanda-maputo", "group": "af-south2", "name_ko": "관다 → 치콸라콸라 → 마푸투", "via_ko": "베이트브리지·림포푸선 경유", "countries": ["ZWE", "MOZ"], "commodities": ["lithium"], "no_track": True,
     "start": "Gwanda", "start_ko": "관다", "rule_ko": "2026년 7월 관다 리튬 광산의 정광이 이 길로 처음 떠난 것으로 보도됨. 광산 좌표가 자료에 없어 도시 위치를 썼음", "via": [], "port": "port702", "port_ko": "마푸투"},
    {"key": "zaf-chrome-maputo", "group": "af-south2", "name_ko": "스틸푸트 → 벨파스트 → 마푸투", "via_ko": "코마티푸트 경유", "countries": ["ZAF", "MOZ"], "commodities": ["chromium"], "no_track": True,
     "start": "icmm:ICMM07748", "start_ko": "스틸푸트 크롬 광산", "rule_ko": "크롬 열차가 마푸투항으로 다니는 지역의 광산. 이 광산의 물량이 이 길로 가는지는 확인하지 못함", "via": [], "port": "port702", "port_ko": "마푸투"},
    {"key": "zaf-palabora-richards-bay", "group": "af-south2", "name_ko": "팔라보르와 → 에스와티니 → 리처즈베이", "via_ko": "코마티푸트·에스와티니 경유", "countries": ["ZAF", "SWZ"], "commodities": ["iron_ore"], "no_track": True,
     "start": "gem-giomt:P100000128613", "start_ko": "팔라보라 광산", "rule_ko": "에스와티니 철도가 이곳의 자철석을 리처즈베이와 마푸투로 나른다고 밝힌 광산", "via": [], "port": "port1099", "port_ko": "리처즈베이"},
    {"key": "nam-tsumeb-walvis-bay", "group": "af-south2", "name_ko": "추메브 → 월비스베이", "via_ko": "오치와롱고·우사코스 경유", "countries": ["NAM"], "commodities": ["copper"], "no_track": True,
     "start": "Tsumeb", "start_ko": "추메브", "rule_ko": "구리 제련소 도시. 정광 대부분을 철도로 나른다고 보도됨. 자료의 광산 좌표가 실제와 멀어 도시 위치를 썼음", "via": [], "port": "port1381", "port_ko": "월비스베이"},
    {"key": "nam-rossing-walvis-bay", "group": "af-south2", "name_ko": "뢰싱 → 월비스베이", "via_ko": "아란디스·스바코프문트 경유", "countries": ["NAM"], "commodities": ["uranium_ore"], "no_track": True,
     "start": "usgs:NAM0038", "start_ko": "뢰싱 광산", "rule_ko": "우라늄을 컨테이너에 담아 철도로 항만에 보낸다고 보도된 광산", "via": [], "port": "port1381", "port_ko": "월비스베이"},
    {"key": "nam-ariamsvlei-luderitz", "group": "af-south2", "name_ko": "아리암스블레이 → 뤼데리츠", "via_ko": "카라스부르크·제하임 경유", "countries": ["NAM"], "commodities": ["manganese"], "no_track": True,
     "start": None, "start_ko": "아리암스블레이역", "rule_ko": "남아공 북부의 망간을 여기서 열차에 실어 보낸다고 보도된 국경역. 광산에서 여기까지는 트럭으로 옴", "via": [], "port": "port668", "port_ko": "뤼데리츠"},
]
LATIN = [
    {"key": "chl-chuquicamata-mejillones", "group": "la-chl", "name_ko": "추키카마타 → 메히요네스", "via_ko": "칼라마 경유. 안토파가스타 철도(FCAB)", "countries": ["CHL"], "commodities": ["copper"], "no_track": True,
     "start": "icmm:ICMM01372", "start_ko": "추키카마타 광산", "rule_ko": "이 철도가 칼라마 일대의 구리를 나르는 곳", "via": [], "port": "port728", "port_ko": "메히요네스"},
    {"key": "chl-teniente-ventanas", "group": "la-chl", "name_ko": "랑카과 → 벤타나스", "via_ko": "산티아고 경유", "countries": ["CHL"], "commodities": ["copper"], "no_track": True,
     "start": "Rancagua", "start_ko": "랑카과(엘테니엔테 광산)", "rule_ko": "엘테니엔테의 구리를 벤타나스항으로 나르던 열차가 2024년에 보도됨. 광산 좌표가 자료에 없어 도시 위치를 썼음", "via": [], "port": "port90", "port_ko": "벤타나스"},
    {"key": "chl-andina-ventanas", "group": "la-chl", "name_ko": "살라디요 → 벤타나스", "via_ko": "로스안데스 경유", "countries": ["CHL"], "commodities": ["copper"], "no_track": True,
     "start": None, "start_ko": "리오블랑코역(살라디요 부근)", "rule_ko": "안디나 광산의 구리 정광을 철도로 벤타나스항에 보낸다고 회사가 소개한 곳", "via": [], "port": "port90", "port_ko": "벤타나스"},
    {"key": "chl-colorados-huasco", "group": "la-chl", "name_ko": "로스콜로라도스 → 우아스코", "via_ko": "바예나르·마이텐시요 경유", "countries": ["CHL"], "commodities": ["iron_ore"], "no_track": True,
     "start": "gem-giomt:P100000128215", "start_ko": "로스콜로라도스 광산", "rule_ko": "철광석을 철도로 우아스코 펠릿 공장에 보낸다고 감독기관 보고서에 나온 광산", "via": [], "port": None, "end_town": "Huasco", "port_ko": "우아스코"},
    {"key": "bol-san-cristobal", "group": "la-and", "name_ko": "산크리스토발 → 오야구에 → 메히요네스", "via_ko": "아바로아 국경·칼라마 경유", "countries": ["BOL", "CHL"], "commodities": ["zinc", "lead", "silver"], "no_track": True,
     "start": "icmm:ICMM01309", "start_ko": "산크리스토발 광산", "rule_ko": "아연·납 정광을 컨테이너에 담아 이 철도로 보낸다고 운영사와 칠레 감독기관이 밝힌 광산", "via": [], "port": "port728", "port_ko": "메히요네스"},
    {"key": "per-cerro-callao", "group": "la-and", "name_ko": "세로데파스코 → 라오로야 → 카야오", "via_ko": "페루 중앙철도", "countries": ["PER"], "commodities": ["zinc", "lead", "copper"], "no_track": True,
     "start": "Cerro de Pasco", "start_ko": "세로데파스코", "rule_ko": "중앙철도가 시작하는 광산 도시. 어느 광산이 얼마나 쓰는지는 확인하지 못함", "via": [], "port": "port1045", "port_ko": "카야오"},
    {"key": "per-pillones-matarani", "group": "la-and", "name_ko": "피요네스 → 아레키파 → 마타라니", "via_ko": "페루 남부철도. 라스밤바스 광산에서 피요네스까지는 트럭", "countries": ["PER"], "commodities": ["copper"], "no_track": True,
     "start": None, "start_ko": "피요네스역", "rule_ko": "라스밤바스의 구리 정광을 트럭에서 열차로 옮겨 싣는 역", "via": [], "port": "port88", "port_ko": "마타라니"},
    {"key": "per-cuajone-ilo", "group": "la-and", "name_ko": "콰호네 → 토케팔라 → 일로", "via_ko": "서던코퍼 전용 철도", "countries": ["PER"], "commodities": ["copper"], "no_track": True,
     "start": "icmm:ICMM01048", "start_ko": "콰호네 광산", "rule_ko": "일로 제련소로 정광을 보내는 광산", "via": [], "port": "port1047", "port_ko": "일로"},
    {"key": "col-cerrejon", "group": "la-north", "name_ko": "세레혼 → 푸에르토볼리바르", "via_ko": "광산 전용선", "countries": ["COL"], "commodities": ["coal"], "no_track": True,
     "start": "gem-gcmt:M0440", "start_ko": "세레혼 탄광", "rule_ko": "이 노선이 시작하는 탄광", "via": [], "port": "port1027", "port_ko": "푸에르토볼리바르"},
    {"key": "col-la-loma-cienaga", "group": "la-north", "name_ko": "라로마 → 시에나가", "via_ko": "페노코 철도", "countries": ["COL"], "commodities": ["coal"], "no_track": True,
     "start": "gem-gcmt:M0441", "start_ko": "엘데스칸소 탄광", "rule_ko": "페노코 철도로 석탄을 항만에 보내는 세사르주의 탄광 가운데 직접 고른 곳", "via": [], "port": "port1054", "port_ko": "푸에르토누에보"},
    {"key": "mex-nacozari-guaymas", "group": "la-north", "name_ko": "나코사리 → 나코 → 과이마스", "via_ko": "아과프리에타·카나네아 부근·노갈레스 경유", "countries": ["MEX"], "commodities": ["copper"], "no_track": True,
     "start": "Nacozari de Garcia", "start_ko": "나코사리(라카리다드 광산)", "rule_ko": "2026년 7월 나코에서 구리 정광을 실은 열차가 탈선한 것으로 보도된 노선. 이 광산의 물량이 이 길로 가는지는 확인하지 못함", "via": [], "port": "port427", "port_ko": "과이마스"},
    {"key": "ven-ciudad-piar", "group": "la-north", "name_ko": "시우다드피아르 → 푸에르토오르다스", "via_ko": "광산 전용선", "countries": ["VEN"], "commodities": ["iron_ore"], "no_track": True,
     "start": "gem-giomt:P100000128426", "start_ko": "산이시드로 광산", "rule_ko": "시우다드피아르 일대 광산의 철광석을 이 철도로 오리노코강 항만에 보냄", "via": [], "port": "port878", "port_ko": "팔루아(푸에르토오르다스 부근)"},
]
ASIA_SOUTH = [
    {"key": "ind-kirandul-vizag", "group": "as-ind", "name_ko": "키란둘(바일라딜라) → 비샤카파트남", "via_ko": "코라푸트 경유. 코타발라사~키란둘 선", "countries": ["IND"], "commodities": ["iron_ore"], "no_track": True,
     "start": "gem-giomt:P100000128117", "start_ko": "바일라딜라 14호 광산(키란둘)", "rule_ko": "NMDC가 이 철도로 비샤카파트남에 철광석을 보내는 광산", "via": [], "port": "port1367", "port_ko": "비샤카파트남"},
    {"key": "ind-joda-paradip", "group": "as-ind", "name_ko": "조다 → 파라디프", "via_ko": "케온자르·자즈푸르 경유", "countries": ["IND"], "commodities": ["iron_ore"], "no_track": True,
     "start": "gem-giomt:P100000128477", "start_ko": "조다 동부 광산", "rule_ko": "파라디프항에 철광석을 대는 오디샤 북부에서 위치가 정확한 큰 광산. 이 광산의 물량이 이 길로 가는지는 확인하지 못함", "via": [], "port": "port883", "port_ko": "파라디프"},
    {"key": "ind-talcher-paradip", "group": "as-ind", "name_ko": "탈체르 → 파라디프", "via_ko": "쿠타크 경유. 여기서 배로 남부 발전소에 보냄", "countries": ["IND"], "commodities": ["coal"], "no_track": True,
     "start": "gem-gcmt:M0486", "start_ko": "부바네스와리 탄광(탈체르)", "rule_ko": "철도로 파라디프에 와서 배로 갈아타는 석탄의 주산지에 있는 큰 탄광", "via": [], "port": "port883", "port_ko": "파라디프"},
    {"key": "ind-damanjodi-vizag", "group": "as-ind", "name_ko": "다만조디 → 비샤카파트남", "via_ko": "코라푸트 경유", "countries": ["IND"], "commodities": ["bauxite", "aluminum"], "no_track": True,
     "start": "icmm:ICMM08634", "start_ko": "판치파트말리 보크사이트 광산", "rule_ko": "날코의 보크사이트 광산. 바로 옆 다만조디 공장에서 만든 알루미나가 철도로 항만에 감", "via": [], "port": "port1367", "port_ko": "비샤카파트남"},
    {"key": "idn-tanjung-enim-tarahan", "group": "as-sea", "name_ko": "탄중에님 → 타라한", "via_ko": "프라부물리 경유", "countries": ["IDN"], "commodities": ["coal"], "no_track": True,
     "start": "gem-gcmt:M0691", "start_ko": "부킷아삼 탄광", "rule_ko": "이 노선을 쓰는 탄광", "via": [], "port": "port881", "port_ko": "타라한(판장)"},
    {"key": "idn-tanjung-enim-kertapati", "group": "as-sea", "name_ko": "탄중에님 → 크르타파티", "via_ko": "프라부물리 경유. 무시강 부두", "countries": ["IDN"], "commodities": ["coal"], "no_track": True,
     "start": "gem-gcmt:M0691", "start_ko": "부킷아삼 탄광", "rule_ko": "이 노선을 쓰는 탄광", "via": [], "port": "port875", "port_ko": "팔렘방(크르타파티)"},
    {"key": "vnm-lao-cai-hai-phong", "group": "as-sea", "name_ko": "폼한(라오까이) → 하노이 → 하이퐁", "via_ko": "옌바이·푸토 경유", "countries": ["VNM"], "commodities": ["phosphate"], "no_track": True,
     "start": None, "start_ko": "폼한역", "rule_ko": "인회석 광산 도시의 역. 인회석을 싣는 철도로 보도됐지만 하이퐁까지 가는 몫은 확인하지 못함", "via": [], "port": "port434", "port_ko": "하이퐁"},
]
MIDEAST = [
    {"key": "irn-gol-gohar-bandar-abbas", "group": "me-irn", "name_ko": "골고하르 → 반다르아바스", "via_ko": "하지아바드 경유", "countries": ["IRN"], "commodities": ["iron_ore"], "no_track": True,
     "start": "gem-giomt:P100000128556", "start_ko": "골고하르 광산", "rule_ko": "철도로 반다르아바스에 철광석을 보낸다고 소개된 광산", "via": [], "port": "port106", "port_ko": "반다르아바스(샤히드라자이)"},
    {"key": "irn-bafq-bandar-abbas", "group": "me-irn", "name_ko": "바프크 → 반다르아바스", "via_ko": "시르잔 경유", "countries": ["IRN"], "commodities": ["iron_ore"], "no_track": True,
     "start": "gem-giomt:P100000128554", "start_ko": "초가르트 광산(바프크)", "rule_ko": "바프크 일대에서 위치가 정확한 큰 광산. 이 일대 철광석이 반다르아바스로 수출된다고 보도됨. 이 광산의 물량이 이 길로 가는지는 확인하지 못함", "via": [], "port": "port106", "port_ko": "반다르아바스(샤히드라자이)"},
    {"key": "irn-sangan-bafq", "group": "me-irn", "name_ko": "상간 → 바프크", "via_ko": "토르바트헤이다리예·타바스 경유", "countries": ["IRN"], "commodities": ["iron_ore"], "no_track": True,
     "start": "gem-giomt:P100000128560", "start_ko": "상간 광산", "rule_ko": "동부의 철광석을 중부 제철소로 보내는 길. 수송 능력이 모자라 늘리자는 제안이 나옴", "via": [], "port": None, "port_ko": "바프크"},
    {"key": "sau-jalamid-ras-al-khair", "group": "me-sau", "name_ko": "알잘라미드 → 라스알카이르", "via_ko": "알자우프·하일 부근 경유. 북남 광물 철도", "countries": ["SAU"], "commodities": ["phosphate"], "no_track": True,
     "start": None, "start_ko": "알잘라미드 광산 쪽 철도 끝", "rule_ko": "인광석을 이 철도로 보내는 광산. 광산 좌표가 자료에 없어 지도에는 철도 끝을 썼음", "via": [], "port": "port1089", "port_ko": "라스알카이르"},
    {"key": "sau-baitha-ras-al-khair", "group": "me-sau", "name_ko": "알바이타 → 라스알카이르", "via_ko": "북남 광물 철도", "countries": ["SAU"], "commodities": ["bauxite"], "no_track": True,
     "start": "icmm:ICMM07911", "start_ko": "알바이타 보크사이트 광산", "rule_ko": "보크사이트를 철도로 라스알카이르 알루미나 공장에 보내는 광산", "via": [], "port": "port1089", "port_ko": "라스알카이르"},
    {"key": "tur-divrigi-iskenderun", "group": "me-tur", "name_ko": "디브리이 → 말라티아 → 이스켄데룬", "via_ko": "헤킴한·말라티아 경유", "countries": ["TUR"], "commodities": ["iron_ore"], "no_track": True,
     "start": "gem-giomt:P100000129389", "start_ko": "디브리이 광산", "rule_ko": "이 일대의 철광석을 철도로 이스켄데룬 제철소에 보낸다고 철도회사가 밝힌 곳", "via": [], "port": "port1406", "port_ko": "이스켄데룬(야카즉)"},
    {"key": "tur-guleman-iskenderun", "group": "me-tur", "name_ko": "굴레만(엘라즈으) → 이스켄데룬", "via_ko": "말라티아 경유", "countries": ["TUR"], "commodities": ["chromium"], "no_track": True,
     "start": "icmm:ICMM05981", "start_ko": "케프다으 크롬 광산(굴레만)", "rule_ko": "굴레만 일대의 크롬을 화차로 이스켄데룬항에 보낸다고 항만회사가 소개한 지역의 광산. 이 광산의 물량이 이 길로 가는지는 확인하지 못함", "via": [], "port": "port503", "port_ko": "이스켄데룬"},
]
REGIONS = {
    "asia_oceania": {"routes": ASIA_OCEANIA, "box": (87.0, -45.0, 154.0, 54.0),
                     "groups": {"cn": "중국", "mn": "몽골", "au-pilbara": "호주 필바라", "au-qld": "호주 퀸즐랜드", "au-nsw": "호주 뉴사우스웨일스"}},
    "brazil": {"routes": BRAZIL, "box": (-60.0, -34.0, -34.0, 6.0), "groups": {"br-north": "브라질 북부", "br-southeast": "브라질 남동부"}},
    "eurasia": {"routes": EURASIA, "box": (25.0, 5.0, 150.0, 70.0),
                "groups": {"eu-rus": "러시아–중국", "eu-kaz": "카자흐스탄 연결", "eu-mng": "몽골–중국", "eu-pak": "파키스탄", "eu-lao": "라오스–중국"}},
    "cis": {"routes": CIS, "box": (20.0, 34.0, 100.0, 70.0),
            "groups": {"cis-kaz": "카자흐스탄", "cis-ca": "중앙아시아", "cis-cau": "캅카스", "cis-west": "벨라루스·우크라이나", "cis-rus": "러시아 북극권"}},
    "africa_more": {"routes": AFRICA_MORE, "box": (-20.0, -36.0, 45.0, 38.0), "groups": {"af-north": "북아프리카", "af-west2": "서아프리카", "af-south2": "남부 아프리카(추가)"}},
    "latin": {"routes": LATIN, "box": (-118.0, -56.0, -57.0, 33.0), "groups": {"la-chl": "칠레", "la-and": "볼리비아·페루", "la-north": "콜롬비아·베네수엘라·멕시코"}},
    "asia_south": {"routes": ASIA_SOUTH, "box": (68.0, -9.0, 120.0, 36.0), "groups": {"as-ind": "인도", "as-sea": "동남아시아"}},
    "mideast": {"routes": MIDEAST, "box": (26.0, 12.0, 64.0, 42.0), "groups": {"me-irn": "이란", "me-sau": "사우디아라비아", "me-tur": "튀르키예"}},
}


def inputs(region):
    return json.loads((HERE / f"rail_{region}_inputs.json").read_text(encoding="utf-8"))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--region", choices=REGIONS)
    args = parser.parse_args()
    for key in [args.region] if args.region else REGIONS:
        publish(key, args.cache, inputs(key), **REGIONS[key])


if __name__ == "__main__":
    main()
