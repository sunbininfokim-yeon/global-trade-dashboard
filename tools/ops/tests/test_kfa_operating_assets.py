import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build_kfa_operating_assets as oa  # noqa: E402
from build_kfa_pecr_snapshots import audit_fresh  # noqa: E402


def test_parse_units_and_group():
    row = ('c1 = "{}"; c2 = "{}"; c11 = "x"; gridData.push({{"c1":c1,"c2":c2,"c3":"1","c4":"{}","c5":"m","c6":"{}","c7":"{}","c9":"b"}});\n')
    text = row.format('가발전(주)', '가복합', '1,000.5', '중앙', 'LNG') + row.format('가발전(주)', '나화력', '500', '중앙', '유연탄') + row.format('나', '다', '3', '비중앙', '태양광')
    c = oa.by_company(oa.parse_units(text))
    assert list(c) == ['가발전(주)'] and c['가발전(주)']['mw'] == 1500.5 and c['가발전(주)']['by_fuel'][0] == {'name': 'LNG', 'mw': 1000.5}


def test_short_names_resolve_to_kepco_family_not_a_listed_namesake():
    listed = {'동서': 'FOOD'}
    idx = {'한국동서발전': ['EWP'], '지에스파워': ['A', 'B']}
    assert oa.resolve('동서', listed, idx, [('한국동서발전㈜', 9.0)]) == ['EWP']
    assert oa.resolve('지에스파워(주)', listed, idx, [], {'B'}) == ['B', 'A']  # 동명 회사는 확인된 계열사 먼저


def test_abbreviation_keeps_order():
    assert oa.abbreviates('한수원', '한국수력원자력') and not oa.abbreviates('남부', '한국중부발전')


def test_audit_only_rechecked_monthly():
    t = dt.date(2026, 12, 24)
    assert audit_fresh({'audit_only': True, 'generated_at': '2026-12-01'}, t)
    assert not audit_fresh({'audit_only': True, 'generated_at': '2026-11-01'}, t) and not audit_fresh({'generated_at': '2026-12-23'}, t)


def test_small_units_and_audit_sentence():
    row = 'c1 = "라열병합(주)"; c2 = "라"; c11 = "x"; gridData.push({"c1":c1,"c2":c2,"c4":"48.4","c6":"비중앙","c7":"석탄","c9":"b"});'
    assert oa.parse_units(row) == [] and oa.parse_units(row, '비중앙')[0]['mw'] == 48.4
    assert oa.report_capacity('당사가 소유한 설비용량 800MW(100MW급 8기) ... 설비용량 80 0MW급 ... 설비용량 800MW급') == 800
    assert oa.report_capacity('설비용량 800MW, 설비용량 100MW') is None and oa.report_capacity('설비용량 5MWh') is None
