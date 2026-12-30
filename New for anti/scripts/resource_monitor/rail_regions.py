#!/usr/bin/env python3
"""Representative mineral rail routes of China, Mongolia, Australia and Brazil.

Everything is done by rail_africa.py: the same rules for owners and articles,
the same way of following Natural Earth's tracks. This file only names the
routes. Owners, funders and articles are written by hand in
rail_asia_oceania_inputs.json and rail_brazil_inputs.json.

A line that ends at a border or an inland town has no PortWatch port: `port`
is None, and `end_town` is Natural Earth's town when it has one.

    python rail_regions.py --cache DIR [--region asia_oceania|brazil]
"""
import argparse
import json
from pathlib import Path

from rail_africa import publish

HERE = Path(__file__).parent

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
REGIONS = {
    "asia_oceania": {"routes": ASIA_OCEANIA, "box": (87.0, -45.0, 154.0, 54.0),
                     "groups": {"cn": "중국", "mn": "몽골", "au-pilbara": "호주 필바라", "au-qld": "호주 퀸즐랜드", "au-nsw": "호주 뉴사우스웨일스"}},
    "brazil": {"routes": BRAZIL, "box": (-60.0, -34.0, -34.0, 6.0), "groups": {"br-north": "브라질 북부", "br-southeast": "브라질 남동부"}},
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
