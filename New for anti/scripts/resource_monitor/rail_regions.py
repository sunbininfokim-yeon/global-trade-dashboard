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
    {"key": "chn-haoji", "group": "cn", "name_ko": "네이멍구·산시 → 지안(중부)", "via_ko": "하오지선", "countries": ["CHN"], "commodities": ["coal"], "no_track": True,
     "start": "gem-gcmt:M0200", "start_ko": "다하이쩌 탄광", "rule_ko": "하오지철도와 함께 전용선을 짓는다고 회사가 공시한 탄광", "via": [], "port": None, "end_town": "Jian", "port_ko": "지안(장시성)"},
]
REGIONS = {
    "asia_oceania": {"routes": ASIA_OCEANIA, "box": (87.0, -45.0, 154.0, 54.0),
                     "groups": {"cn": "중국", "mn": "몽골", "au-pilbara": "호주 필바라", "au-qld": "호주 퀸즐랜드", "au-nsw": "호주 뉴사우스웨일스"}},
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
