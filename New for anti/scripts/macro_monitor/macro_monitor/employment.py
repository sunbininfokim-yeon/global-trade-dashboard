"""The 고용 tab: employment cards and which industries are adding or cutting jobs.

  USA   nonfarm payrolls by industry (BLS CES) and ADP private payrolls by industry, both read from FRED; job openings,
        quits, wages, participation, U-6, continuing claims
  KOR   employed persons by industry, unemployment and employment rate (Bank of Korea ECOS 901Y027, Statistics Korea's
        survey, seasonally adjusted); live with ECOS_API_KEY, else config/kr_employment_series_v1.json
  EMU, DEU, FRA, ITA, ESP, SWE, POL, CHE   employment by industry, quarterly (Eurostat namq_10_a10_e)
  GBR   workforce jobs by industry, quarterly (ONS JOBS02 series)
  CAN   employment by industry, monthly (Statistics Canada 14-10-0355)
  JPN, ISR, AUS   employment by broad sector, quarterly (OECD infra-annual labour statistics)

An industry panel (type "jobs") carries LEVELS in thousands of persons; macro.js takes the differences, so the month and
the comparison (previous month / a year earlier) can be picked on screen. Only observed values; the parts are checked
against the published total before a panel is written.
"""

from __future__ import annotations

import csv
import io
import json
from typing import Any, Callable

from . import us_public_series as ups
from . import world_public_series as wps

Points = list[tuple[str, float]]

TAB = {"id": "jobs", "label_ko": "고용", "label_en": "Jobs", "order": 5.5,
       "description_ko": "취업자 증감 · 산업별 고용 · 실업률 · 구인·임금"}
GROWTH_DESC = "GDP · GDPNow · PMI · 전력 · 산업생산"
MONTHS, QUARTERS = 37, 21            # kept per panel: 25 months (16 quarters) of bars plus a year to compare with

# Cards that already existed on other tabs and belong here.
MOVE = {"nfp", "unemployment", "sahm", "initial_claims", "employment_change", "job_applicant_ratio", "shunto_wage",
        "real_wage_yoy", "youth_unemployment", "sg_unemployment", "labor_shortage", "awe_ex_bonus", "awe_incl_bonus",
        "inactivity_rate"}
FIRST = ("nfp", "adp_private", "employment_change", "unemployment", "sg_unemployment")

ups._FORMATS.setdefault("k0s", lambda v: f"{v:+,.0f}K")
ups._FORMATS.setdefault("kr_man1", lambda v: f"{v:+,.1f}만 명")
ups._FORMATS.setdefault("mn2", lambda v: f"{v:,.2f}M")


# --- the industry panel ----------------------------------------------------------------------------------------

def panel(rows: list[tuple[str, Points, int | None]], total: Points, *, freq: str, note: str, source_url: str, source_label: str,
          pid: str = "industry", label: str = "산업별", tol: float = 0.01) -> dict[str, Any]:
    """rows: (label, levels in thousands, index of the parent row or None). Top-level rows must add up to the total
    (within `tol` of it) on the latest date, or the panel is refused."""
    keep = MONTHS if freq == "M" else QUARTERS
    tops = [dict(p) for _, p, parent in rows if parent is None]
    common = set(dict(total)).intersection(*tops)
    dates = sorted(common)[-keep:]
    if len(dates) < 14 and freq == "M" or len(dates) < 5:
        raise ValueError(f"only {len(dates)} common periods")
    tot = dict(total)
    gap = tot[dates[-1]] - sum(t[dates[-1]] for t in tops)
    if abs(gap) > tol * tot[dates[-1]]:
        raise ValueError(f"industries miss the total by {gap:,.1f}k of {tot[dates[-1]]:,.0f}k")
    name = (lambda d: d[:7]) if freq == "M" else ups.quarter_label
    out = []
    for lab, pts, parent in rows:
        have = dict(pts)
        out.append({"label": lab, "values": [None if d not in have else round(have[d], 1) for d in dates],
                    **({"parent": parent} if parent is not None else {})})
    return {"id": pid, "label": label, "type": "jobs", "freq": freq, "asof": name(dates[-1]), "dates": [name(d) for d in dates],
            "total": [round(tot[d], 1) for d in dates], "rows": out, "note_ko": note, "source_url": source_url,
            "source_label": source_label}


def diff(points: Points, lag: int = 1) -> Points:
    return [(points[i][0], points[i][1] - points[i - lag][1]) for i in range(lag, len(points))]


# --- United States ---------------------------------------------------------------------------------------------

BLS_ROWS = [("광업·벌목", "USMINE", None), ("건설", "USCONS", None), ("제조업", "MANEMP", None), ("내구재", "DMANEMP", 2),
            ("비내구재", "NDMANEMP", 2), ("도매", "USWTRADE", None), ("소매", "USTRADE", None), ("운송·창고", "CES4300000001", None),
            ("유틸리티(전기·가스·수도)", "CES4422000001", None), ("정보", "USINFO", None), ("금융·부동산", "USFIRE", None),
            ("전문·사업 서비스", "USPBS", None), ("전문·과학·기술", "CES6054000001", 11), ("파견(임시직)", "TEMPHELPS", 11),
            ("교육·의료", "USEHS", None), ("의료·사회복지", "CES6562000101", 14), ("민간 교육", "CES6561000001", 14),
            ("여가·숙박·음식", "USLAH", None), ("음식점", "CES7072200001", 17), ("기타 서비스", "USSERV", None),
            ("정부", "USGOVT", None), ("연방정부", "CES9091000001", 20), ("주정부", "CES9092000001", 20), ("지방정부", "CES9093000001", 20)]
ADP_ROWS = [("자원·광업", "NRMIN"), ("건설", "CON"), ("제조업", "MAN"), ("무역·운송·유틸리티", "TTU"), ("정보", "INFO"), ("금융", "FIN"),
            ("전문·사업 서비스", "PROBUS"), ("교육·의료", "EDHLT"), ("여가·숙박·음식", "LSHP"), ("기타 서비스", "OTHSRV")]
BLS_PAGE = "https://www.bls.gov/news.release/empsit.t17.htm"
ADP_PAGE = "https://adpemploymentreport.com/"

_S, _u = ups.Spec, ups._fred_urls
US_SPECS = {s.id: s for s in [
    _S("adp_private", "monthly", "k", "k0", "ADP가 급여 처리 자료로 집계한 민간 고용의 전월 대비 증감(천 명, 계절조정)입니다. 정부 고용은 빠지고, BLS 비농업고용보다 "
       "이틀쯤 먼저 나옵니다. 표본과 방법이 달라 달마다 BLS와 크게 어긋날 수 있습니다. 출처: ADP Research(FRED 경유).",
       "fred:ADPMNUSNERSA", _u("ADPMNUSNERSA"), "monthly", label_ko="ADP 민간고용 증감", chart_type="line"),
    _S("job_openings", "monthly", "mn", "mn2", "BLS JOLTS 구인 건수(백만 건, 계절조정)입니다. 고용보고서보다 약 한 달 늦습니다.",
       "fred:JTSJOL", _u("JTSJOL"), "monthly", label_ko="구인 건수 (JOLTS)", chart_type="line"),
    _S("quits_rate", "monthly", "%", "pct1", "BLS JOLTS 자발적 퇴직률(계절조정)입니다. 낮아지면 더 나은 일자리를 찾기 어렵다고 느낀다는 뜻입니다.",
       "fred:JTSQUR", _u("JTSQUR"), "monthly", label_ko="자발적 퇴직률 (JOLTS)", chart_type="line"),
    _S("wage_yoy", "monthly", "%", "pct1", "BLS 민간 전체 근로자 시간당 평균임금의 전년 같은 달 대비 상승률입니다. 산업 구성이 바뀌어도 움직입니다.",
       "fred:CES0500000003", _u("CES0500000003"), "monthly", label_ko="시간당 임금 (전년비)", chart_type="line"),
    _S("participation", "monthly", "%", "pct1", "16세 이상 인구 중 일하거나 구직 중인 사람의 비율(BLS 가계조사, 계절조정)입니다. 이 비율이 내려가면 고용이 늘지 않아도 "
       "실업률이 낮아질 수 있습니다.", "fred:CIVPART", _u("CIVPART"), "monthly", label_ko="경제활동참가율", chart_type="line"),
    _S("u6", "monthly", "%", "pct1", "구직 단념자와 원치 않는 시간제 근로자까지 넣은 넓은 실업률(BLS U-6, 계절조정)입니다.",
       "fred:U6RATE", _u("U6RATE"), "monthly", label_ko="광의 실업률 (U-6)", chart_type="line"),
    _S("continuing_claims", "weekly", "k", "k0", "실업수당을 계속 받는 사람 수(천 명, 계절조정, 주간)입니다. 신규 청구가 적은데 이 수가 늘면 해고보다 재취업이 어려워진 것입니다.",
       "fred:CCSA", _u("CCSA"), "weekly", label_ko="계속 실업수당", chart_type="line")]}


def us_series(card_id: str, fred: Callable[[str], Points]) -> Points:
    if card_id == "adp_private":
        return diff(ups.scale(fred("ADPMNUSNERSA"), 1e-3))
    if card_id == "wage_yoy":
        return ups.pct_change(fred("CES0500000003"), 12)
    return ups.scale(fred(US_SPECS[card_id].source[5:]), {"job_openings": 1e-3, "continuing_claims": 1e-3}.get(card_id, 1.0))


def us_panels(fred: Callable[[str], Points]) -> dict[str, list[dict[str, Any]]]:
    bls = panel([(lab, fred(sid), par) for lab, sid, par in BLS_ROWS], fred("PAYEMS"), freq="M", tol=0.0005,
                note="BLS 사업체 조사(CES)의 산업별 일자리 수(계절조정)로 계산한 증감입니다. 농업은 빠집니다. 최근 두 달은 다음 발표 때 고쳐지고, "
                     "해마다 초에 연간 개정이 있습니다. 출처: BLS(FRED 경유).", source_url=BLS_PAGE, source_label="BLS 산업별 표")
    adp = panel([(lab, ups.scale(fred(f"ADPMIND{k}NERSA"), 1e-3), None) for lab, k in ADP_ROWS],
                ups.scale(fred("ADPMNUSNERSA"), 1e-3), freq="M", tol=0.0005,
                note="ADP 고객사의 급여 자료로 집계한 민간 고용입니다(계절조정, 정부 제외). BLS와 산업 구분이 조금 달라 도매·소매·운송·유틸리티가 한 줄입니다. "
                     "출처: ADP Research, ADP National Employment Report(FRED 경유).", source_url=ADP_PAGE, source_label="ADP 보고서")
    a, b = dict(diff(ups.scale(fred("ADPMNUSNERSA"), 1e-3))), dict(diff(fred("USPRIV")))
    days = sorted(set(a) & set(b))[-24:]
    comp = {"id": "adp_vs_bls", "label": "ADP·BLS 비교", "type": "lines", "unit": "k", "compare_ko": "전월", "asof": days[-1][:7],
            "dates": [d[:7] for d in days], "refs": [{"value": 0, "label": "0"}],
            "series": [{"label": "BLS 민간", "values": [round(b[d], 1) for d in days]},
                       {"label": "ADP 민간", "values": [round(a[d], 1) for d in days]}],
            "note_ko": "정부를 뺀 민간 고용의 전월 대비 증감(천 명)입니다. ADP가 먼저 나오지만 최근 24개월 두 수치의 차이는 "
                       f"평균 {sum(abs(a[d] - b[d]) for d in days) / len(days):,.0f}천 명이라, 한 달치로 BLS 발표를 짐작하기는 어렵습니다."}
    return {"nfp": [bls, comp], "adp_private": [adp, comp]}


# --- Korea -----------------------------------------------------------------------------------------------------

KR_STAT = "901Y027"
KR_ROWS = [("농림어업", "I61BAAA"), ("광업", "I61BAABA"), ("제조업", "I61BAABB"), ("전기·가스", "I61BAABC"), ("수도·폐기물", "I61BAABD"),
           ("건설업", "I61BAABE"), ("도소매", "I61BAAEA"), ("운수·창고", "I61BAAEB"), ("숙박·음식점", "I61BAAEC"), ("정보통신", "I61BAAED"),
           ("금융·보험", "I61BAAEE"), ("부동산", "I61BAAEF"), ("전문·과학·기술", "I61BAAEG"), ("사업시설·지원", "I61BAAEH"),
           ("공공행정", "I61BAAEI"), ("교육", "I61BAAEJ"), ("보건·사회복지", "I61BAAEK"), ("예술·스포츠·여가", "I61BAAEL"),
           ("협회·수리·개인서비스", "I61BAAEM"), ("가구 내 고용", "I61BAAEN"), ("국제·외국기관", "I61BAAEO")]
KR_TOTAL, KR_NSA, KR_SA = "I61BA", "I28A", "I28B"
KR_PAGE = "https://ecos.bok.or.kr/"
KR_SPECS = {s.id: s for s in [
    _S("employment_change", "monthly", "만 명", "kr_man1", "취업자 수의 전년 같은 달 대비 증감(만 명, 원계열)입니다. 국내에서 '취업자 ○만 명 증가'로 보도되는 숫자입니다. "
       "'산업별' 탭에서 어느 산업이 늘고 줄었는지 볼 수 있습니다. 출처: 통계청 경제활동인구조사(한국은행 ECOS).",
       "ecos:901Y027", (KR_PAGE,), "monthly", label_ko="취업자 증감 (전년비)", chart_type="bar"),
    _S("unemployment", "monthly", "%", "pct1", "실업률(계절조정)입니다. 출처: 통계청 경제활동인구조사(한국은행 ECOS).",
       "ecos:901Y027", (KR_PAGE,), "monthly", label_ko="실업률", chart_type="line"),
    _S("employment_rate", "monthly", "%", "pct1", "15세 이상 인구 중 취업자의 비율(계절조정)입니다. 출처: 통계청 경제활동인구조사(한국은행 ECOS).",
       "ecos:901Y027", (KR_PAGE,), "monthly", label_ko="고용률", chart_type="line")]}


def kr_build(read: Callable[[str, bool], Points]) -> tuple[dict[str, Points], dict[str, Any]]:
    """read(item code, seasonally adjusted) -> levels in thousands (or a rate). Returns ({card: points}, industry panel)."""
    cards = {"employment_change": [(d, v / 10) for d, v in diff(read(KR_TOTAL, False), 12)],
             "unemployment": read("I61BC", True), "employment_rate": read("I61E", True)}
    ind = panel([(lab, read(code, True), None) for lab, code in KR_ROWS], read(KR_TOTAL, True), freq="M",
                note="통계청 경제활동인구조사의 산업별 취업자(계절조정, 천 명)로 계산한 증감입니다. 산업별로 따로 계절조정해 합계가 전체와 조금 다릅니다. "
                     "보도되는 전년비는 원계열이라 여기 '전년비'와 약간 다를 수 있습니다. 출처: 통계청(한국은행 ECOS).",
                source_url=KR_PAGE, source_label="한국은행 ECOS")
    return cards, ind


# --- Europe, UK, Canada, OECD ----------------------------------------------------------------------------------

EU_GEO = {"EMU": ("EA21", "SCA"), "DEU": ("DE", "SCA"), "ITA": ("IT", "SCA"), "ESP": ("ES", "SCA"), "SWE": ("SE", "SCA"),
          "FRA": ("FR", "SA"), "POL": ("PL", "SA"), "CHE": ("CH", "SA")}
EU_ROWS = [("농림어업", "A", None), ("광공업·에너지", "B-E", None), ("제조업", "C", 1), ("건설", "F", None), ("도소매·운송·숙박음식", "G-I", None),
           ("정보통신", "J", None), ("금융·보험", "K", None), ("부동산", "L", None), ("전문·사업 서비스", "M_N", None),
           ("공공·교육·의료", "O-Q", None), ("예술·기타 서비스", "R-U", None)]
EU_URL = ("https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/namq_10_a10_e?format=JSON&unit=THS_PER"
          "&na_item=EMP_DC&s_adj={adj}&geo={geo}&sinceTimePeriod=2014-Q1")
EU_PAGE = "https://ec.europa.eu/eurostat/databrowser/view/namq_10_a10_e/default/table"
GB_ROWS = [("농림어업", ("jwr5",)), ("광업·에너지·수도", ("jwr6", "jwr8", "jwr9")), ("제조업", ("jwr7",)), ("건설", ("jws2",)),
           ("도소매", ("jws3",)), ("운송·창고", ("jws4",)), ("숙박·음식점", ("jws5",)), ("정보통신", ("jws6",)), ("금융·보험", ("jws7",)),
           ("부동산", ("jws8",)), ("전문·과학·기술", ("jws9",)), ("사업지원", ("jwt2",)), ("공공행정", ("jwt3",)), ("교육", ("jwt4",)),
           ("보건·사회복지", ("jwt5",)), ("예술·여가", ("jwt6",)), ("기타 서비스", ("jwt7",))]
GB_PATH = "employmentandlabourmarket/peopleinwork/employmentandemployeetypes/timeseries/{c}/lms"
GB_PAGE = ("https://www.ons.gov.uk/employmentandlabourmarket/peopleinwork/employmentandemployeetypes/datasets/"
           "workforcejobsbyindustryjobs02")
CA_ROWS = [("농업", 3), ("임업·광업·석유가스", 4), ("유틸리티", 5), ("건설", 6), ("제조업", 7), ("도소매", 9), ("운송·창고", 10),
           ("금융·부동산", 11), ("전문·과학·기술", 12), ("사업지원", 13), ("교육", 14), ("보건·사회복지", 15), ("정보·문화·여가", 16),
           ("숙박·음식점", 17), ("기타 서비스", 18), ("공공행정", 19)]
CA_PAGE = "https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1410035501"
OECD_ISO = ("JPN", "ISR", "AUS")
OECD_ROWS = [("농림어업", "A", None), ("광공업·에너지", "BTE", None), ("제조업", "C", 1), ("건설", "F", None), ("서비스업 전체", "GTU", None)]
OECD_URL = ("https://sdmx.oecd.org/public/rest/data/OECD.SDD.TPS,DSD_LFS@DF_IALFS_EMP_ISIC4_Q,1.0/{geo}........"
            "?startPeriod=2014-Q1&dimensionAtObservation=AllDimensions&format=csvfile")
OECD_PAGE = "https://data-explorer.oecd.org/"
_ADJ_KO = {"SCA": "계절·조업일 조정", "SA": "계절조정"}


def _q(period: str) -> str:
    y, q = period.replace(" ", "-").split("-Q" if "-Q" in period.replace(" ", "-") else "Q")
    return f"{y}-{int(q) * 3 - 2:02d}-01"


def parse_eurostat(doc: dict[str, Any]) -> dict[str, Points]:
    nace, times = doc["dimension"]["nace_r2"]["category"]["index"], doc["dimension"]["time"]["category"]["index"]
    n = len(times)
    if doc["size"][doc["id"].index("nace_r2")] * n != _prod(doc["size"]):
        raise ValueError("Eurostat answer has more than one country or adjustment")
    return {k: [(_q(t), float(doc["value"][str(i * n + j)])) for t, j in sorted(times.items(), key=lambda x: x[1])
                if str(i * n + j) in doc["value"]] for k, i in nace.items()}


def _prod(xs: list[int]) -> int:
    out = 1
    for x in xs:
        out *= x
    return out


def parse_oecd(text: str) -> dict[str, dict[str, Points]]:
    out: dict[str, dict[str, dict[str, float]]] = {}
    for r in csv.DictReader(io.StringIO(text)):
        if (r["SEX"], r["AGE"], r["ADJUSTMENT"], r["FREQ"], r["UNIT_MEASURE"], r["UNIT_MULT"]) != ("_T", "_T", "Y", "Q", "PS", "3") or not r["OBS_VALUE"]:
            continue
        out.setdefault(r["REF_AREA"], {}).setdefault(r["ACTIVITY"], {})[_q(r["TIME_PERIOD"])] = float(r["OBS_VALUE"])
    return {g: {a: sorted(p.items()) for a, p in acts.items()} for g, acts in out.items()}


def add(series: list[Points]) -> Points:
    days = set(dict(series[0])).intersection(*(dict(s) for s in series[1:])) if len(series) > 1 else set(dict(series[0]))
    maps = [dict(s) for s in series]
    return [(d, sum(m[d] for m in maps)) for d in sorted(days)]


def eu_country(iso3: str, get: Callable[..., bytes] = wps._get) -> tuple[Points, dict[str, Any]]:
    geo, adj = EU_GEO[iso3]
    s = parse_eurostat(json.loads(get(EU_URL.format(geo=geo, adj=adj))))
    return s["TOTAL"], panel([(lab, s[k], par) for lab, k, par in EU_ROWS], s["TOTAL"], freq="Q",
                             note=f"국민계정 기준 산업별 취업자(국내 개념, {_ADJ_KO[adj]}, 천 명)로 계산한 증감입니다. 출처: Eurostat.",
                             source_url=EU_PAGE, source_label="Eurostat")


def quarterly_ons(path: str) -> Points:
    doc = json.loads(wps._get(f"https://www.ons.gov.uk/{path}/data"))
    return [(_q(r["date"]), float(r["value"])) for r in doc["quarters"] if r["value"] and r["date"] >= "2014"]


def gb_country(ons: Callable[[str], Points] = quarterly_ons) -> tuple[Points, dict[str, Any]]:
    got = {c: ons(GB_PATH.format(c=c)) for _, cs in GB_ROWS for c in cs}
    total = ons(GB_PATH.format(c="dydc"))
    return total, panel([(lab, add([got[c] for c in cs]), None) for lab, cs in GB_ROWS], total, freq="Q",
                        note="사람 수가 아닌 일자리 수(Workforce Jobs, 계절조정, 천 개)입니다. 한 사람이 일자리를 둘 가지면 둘로 셉니다. 출처: 영국 통계청(ONS).",
                        source_url=GB_PAGE, source_label="ONS JOBS02")


def parse_statcan(doc: list[dict[str, Any]]) -> dict[int, Points]:
    out = {}
    for x in doc:
        if x.get("status") != "SUCCESS":
            raise ValueError("Statistics Canada refused a series")
        o = x["object"]
        out[int(o["coordinate"].split(".")[1])] = [(p["refPer"], float(p["value"])) for p in o["vectorDataPoint"] if p["value"] is not None]
    return out


def ca_country(get: Callable[..., bytes] = wps._get) -> tuple[Points, dict[str, Any]]:
    body = json.dumps([{"productId": 14100355, "coordinate": f"1.{k}.1.1.0.0.0.0.0.0", "latestN": MONTHS + 3}
                       for k in (1, *(k for _, k in CA_ROWS))]).encode()
    s = parse_statcan(json.loads(get("https://www150.statcan.gc.ca/t1/wds/rest/getDataFromCubePidCoordAndLatestNPeriods", data=body,
                                     headers={"Content-Type": "application/json"})))
    return s[1], panel([(lab, s[k], None) for lab, k in CA_ROWS], s[1], freq="M",
                       note="노동력조사의 산업별 취업자(계절조정, 천 명)로 계산한 증감입니다. 표본조사라 한 달 증감은 오차가 큽니다. 출처: 캐나다 통계청.",
                       source_url=CA_PAGE, source_label="StatCan 14-10-0355")


def oecd_country(acts: dict[str, Points]) -> tuple[Points, dict[str, Any]]:
    total = add([acts[k] for _, k, par in OECD_ROWS if par is None])
    return total, panel([(lab, acts[k], par) for lab, k, par in OECD_ROWS], total, freq="Q",
                        note="산업별 취업자(계절조정, 천 명)로 계산한 증감입니다. 무료로 자동 수집되는 자료가 네 개 큰 부문까지만 있어 서비스업은 나눠 보여드리지 못합니다. "
                             "합계는 네 부문을 더한 값입니다. 출처: OECD.", source_url=OECD_PAGE, source_label="OECD")


def change_spec(iso3: str, source: str, url: str, label_src: str) -> ups.Spec:
    what = "일자리 수(Workforce Jobs)" if iso3 == "GBR" else "취업자 수"
    return _S("employment_change", "quarterly", "k", "k0s", f"{what}의 전분기 대비 증감(천 명, 계절조정)입니다. '산업별' 탭에서 어느 산업이 늘고 줄었는지 "
              f"볼 수 있습니다. 출처: {label_src}.", source, (url,), "quarterly", label_ko="고용 증감 (전분기비)", chart_type="bar")


# --- putting it in the pack ------------------------------------------------------------------------------------

def ensure_tab(pack: dict[str, Any]) -> bool:
    tabs = pack.setdefault("ui", {}).setdefault("category_tabs", [])
    old = json.dumps(tabs, ensure_ascii=False)
    tabs[:] = sorted([t for t in tabs if t.get("id") != TAB["id"]] + [dict(TAB)], key=lambda t: t.get("order", 99))
    for t in tabs:
        if t["id"] == "growth":
            t["label_en"], t["description_ko"] = "Growth", GROWTH_DESC
    return json.dumps(tabs, ensure_ascii=False) != old


def move_cards(country: dict[str, Any]) -> bool:
    """Take the employment cards off their old tab: indicator, chip and headline. Idempotent."""
    before = json.dumps([country.get("categories"), country.get("headlines"), country.get("active_categories")], ensure_ascii=False)
    cats = country.setdefault("categories", {})
    for ind in country["indicators"]:
        if ind["id"] in MOVE:
            ind["category"] = TAB["id"]
    mine = {i["id"] for i in country["indicators"] if i.get("category") == TAB["id"]}
    chips = {c["id"]: c for k, cs in cats.items() if k != TAB["id"] for c in cs if c["id"] in mine}
    chips.update({c["id"]: c for c in cats.get(TAB["id"], [])})
    for k in list(cats):
        if k != TAB["id"]:
            cats[k] = [c for c in cats[k] if c["id"] not in mine]
    if mine:
        order = [i["id"] for i in country["indicators"] if i["id"] in chips]
        cats[TAB["id"]] = [chips[i] for i in sorted(order, key=lambda i: FIRST.index(i) if i in FIRST else 99)]
    for h in country.get("headlines") or []:
        if h.get("id") in mine:
            h["category"] = TAB["id"]
    ups.sync_active_categories(country)
    return before != json.dumps([country.get("categories"), country.get("headlines"), country.get("active_categories")], ensure_ascii=False)


def put(country: dict[str, Any], spec: ups.Spec | None, points: Points | None, panels: list[dict[str, Any]], card_id: str,
        retrieved_at: str) -> bool:
    """Write one card (when a spec is given) and its panels. Returns True when the card changed."""
    changed = False
    if spec:
        patch = ups.build_patch(spec, points, retrieved_at=retrieved_at)
        changed = ups.ensure_card(country, card_id, TAB["id"], spec)
        ind = next(i for i in country["indicators"] if i["id"] == card_id)
        changed = ups.apply_patch(ind, patch) or changed
        ups.sync_chips(country, {card_id: ind}, {card_id})
    ind = next((i for i in country["indicators"] if i["id"] == card_id), None)
    if ind is None:
        raise ValueError(f"no {card_id} card")
    keep = [p for p in ind.get("panels") or [] if p["id"] not in {q["id"] for q in panels}]
    if panels and ind.get("panels") != panels + keep:
        ind["panels"] = panels + keep
        changed = True
    return changed
