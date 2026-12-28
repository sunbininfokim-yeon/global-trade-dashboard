"""Local entry comparisons only. Do not infer throughput or clearance."""

from operator import ge, gt, lt, le

LINKS = {
    "ph": "https://www.pilbaraports.com.au/ports/port-of-port-hedland/port-operations/permits%2C-procedures%2C-and-forms/form/2026/november/port-of-port-hedland-%E2%80%93-weather-parameters-for-vess#page=3",
    "rb": "https://www.etenders.gov.za/home/Download/?blobName=690139da-ecdb-4dfa-bdfe-3fff4506d327.pdf&downloadedFileName=Promulgated+drafts-April-2024-Final..pdf",
    "cn": "https://www.sz.msa.gov.cn/u/cms/portal_wai/202208/1659334872601.pdf",
    "nw": "https://www.portauthoritynsw.com.au/sites/default/files/media/migrated/files/important-information-for-vessels-calling-the-port-of-newcastle.pdf",
    "ts": "https://pnp.chart.msa.gov.cn/CorrectionPdf/Download/eec24c7e-62fc-45c0-a9b2-da0700d593da?y=2025#page=19",
}
KT = 1852 / 3600
LOCAL = {
    "port955": (
        "포트헤들랜드 · 입출항",
        "입항 B31·출항 B16의 10분 평균풍과 유의파고 기준값은 같습니다. 센서별 실측이 없어 동일한 시간별 예보로 비교합니다. 출항 시 조위와 흘수는 별도 확인하세요.",
        LINKS["ph"],
        [
            (
                "FMG",
                "25kt 초과 또는 1.5m부터 주의 · 35kt 또는 1.7m부터 적색",
                dict(knots=35, wave=1.7),
            ),
            (
                "BHP",
                "25kt 초과 또는 1.5m부터 주의 · 35kt 또는 2.0m부터 적색",
                dict(knots=35, wave=2.0),
            ),
        ],
    ),
    "port816": (
        "뉴캐슬 · 공선 입항",
        "PF-28 2024년판의 평형수 적재 선박 기준입니다. 전장에 따라 적용 구간이 다릅니다.",
        LINKS["nw"] + "#page=2",
        [
            ("전장 240m 초과", "25kt 초과 시 취급 제한 가능", dict(over=25 * KT)),
            ("전장 240m 이하", "통상 35kt까지 취급", dict(over=35 * KT)),
        ],
    ),
    "port1099": (
        "리처즈베이 · 항구 입구",
        "공개 선석표에 기재된 과거 참고 한도입니다. 방파제 밖 시정을 항만 격자로 비교합니다. 입구 너울 3.5m 초과 시 주의가 필요합니다. Open-Meteo 자동 선택 모델의 주 너울 예보를 별도로 비교해 접안 어려움으로 표시합니다.",
        LINKS["rb"],
        [
            (
                "입항 기상",
                "풍속 35kt 초과 또는 시정 1해리 미만",
                dict(over=35 * KT, below=1852),
            ),
        ],
    ),
    "port154": (
        "황화 · 석탄항 도선",
        "중국 교통운수부 공고의 승선 구역 기준입니다. 흘수와 지정 구역이 일치할 때만 적용합니다.",
        LINKS["cn"] + "#page=7",
        [
            (
                "1~3번 승선 구역",
                "풍력 6급 초과 또는 시정 1km 이하 · 흘수 각각 12·10·8m 미만",
                dict(wind=13.9, atMost=1000),
            )
        ],
    ),
    "port1072": (
        "친황다오 · 도선",
        "일반선의 도선사 승하선 구역에 한정한 참고 조건입니다.",
        LINKS["cn"] + "#page=5",
        [
            (
                "2~4번 승하선 구역",
                "풍력 7급 초과 또는 시정 1km 이하 · 흘수 각각 10m 초과, 12.8m 미만, 10m 미만",
                dict(wind=17.2, atMost=1000),
            )
        ],
    ),
    "port1266": (
        "징탕 · 도선",
        "2025년 제1001호 수로 통보입니다. 5번과 6·7번은 시정 1km의 적용 방식이 다릅니다.",
        LINKS["ts"],
        [
            (
                "5번 · 흘수 15m 초과",
                "풍력 7급 초과 또는 시정 1km 이하",
                dict(wind=17.2, atMost=1000),
            ),
            (
                "6·7번 · 흘수 조건별",
                "풍력 7급 초과 또는 시정 1km 미만 · 6번 15m 초과, 7번 16m 이하",
                dict(wind=17.2, below=1000),
            ),
        ],
    ),
}


def assess(rule, values):
    wind, _, vis, wave, _ = values
    tests = []
    if "knots" in rule:
        if wind is not None:
            tests.append(3 if wind >= rule["knots"] * KT else int(wind > 25 * KT))
        if wave is not None:
            tests.append(3 if wave >= rule["wave"] else int(wave >= 1.5))
        return 3 if 3 in tests else max(tests) if len(tests) == 2 else None
    for field, value, compare in [
        ("wind", wind, ge),
        ("over", wind, gt),
        ("below", vis, lt),
        ("atMost", vis, le),
    ]:
        if field in rule:
            tests.append(None if value is None else compare(value, rule[field]))
    if any(tests):
        return rule.get("severity", 2)
    return None if None in tests else 0
