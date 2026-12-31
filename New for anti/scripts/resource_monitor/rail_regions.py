#!/usr/bin/env python3
"""Representative mineral rail routes of China, Mongolia, Australia, Brazil and
across the borders of Eurasia.

Everything is done by rail_africa.py: the same rules for owners and articles,
the same way of following Natural Earth's tracks. This file only names the
routes. Owners, funders and articles are written by hand in
rail_<region>_inputs.json.

A line that ends at a border or an inland town has no PortWatch port: `port`
is None, and `end_town` is Natural Earth's town when it has one.

    python rail_regions.py --cache DIR [--region asia_oceania|brazil|eurasia]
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
    {"key": "bra-carajas-sao-luis", "group": "br-north", "name_ko": "카라자스 → 상루이스(폰타다마데이라)", "via_ko": "카라자스 철도, 마라바 경유", "countries": ["BRA"], "commodities": ["iron_ore"],
     "start": "gem-giomt:P100000128206", "start_ko": "세하노르치 광산", "rule_ko": "카라자스 철도의 원래 시작점에 있는 광산", "via": [], "port": "port506", "port_ko": "이타키(폰타다마데이라)"},
    {"key": "bra-minas-tubarao", "group": "br-southeast", "name_ko": "미나스제라이스 → 투바랑", "via_ko": "비토리아-미나스 철도", "countries": ["BRA"], "commodities": ["iron_ore"],
     "start": "gem-giomt:P100000128136", "start_ko": "이타비라 광산", "rule_ko": "이 노선이 시작하는 광산", "via": ["Ipatinga", "Governador Valadares"], "port": "port1328", "port_ko": "투바랑"},
    {"key": "bra-minas-itaguai", "group": "br-southeast", "name_ko": "미나스제라이스 → 이타과이(세페치바)", "via_ko": "MRS 철도, 볼타헤돈다 경유", "countries": ["BRA"], "commodities": ["iron_ore"],
     "start": "gem-giomt:P100000128830", "start_ko": "카자지페드라 광산", "rule_ko": "이타과이항으로 광석을 보낸다고 회사가 공시한 광산", "via": ["Barra Mansa"], "until": ("Volta Redonda", "Nova Iguacu", "Duque de Caxias"), "port": "port2045", "port_ko": "이타과이"},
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
REGIONS = {
    "asia_oceania": {"routes": ASIA_OCEANIA, "box": (87.0, -45.0, 154.0, 54.0),
                     "groups": {"cn": "중국", "mn": "몽골", "au-pilbara": "호주 필바라", "au-qld": "호주 퀸즐랜드", "au-nsw": "호주 뉴사우스웨일스"}},
    "brazil": {"routes": BRAZIL, "box": (-60.0, -34.0, -34.0, 6.0), "groups": {"br-north": "브라질 북부", "br-southeast": "브라질 남동부"}},
    "eurasia": {"routes": EURASIA, "box": (25.0, 5.0, 150.0, 70.0),
                "groups": {"eu-rus": "러시아–중국", "eu-kaz": "카자흐스탄 연결", "eu-mng": "몽골–중국", "eu-pak": "파키스탄", "eu-lao": "라오스–중국"}},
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
