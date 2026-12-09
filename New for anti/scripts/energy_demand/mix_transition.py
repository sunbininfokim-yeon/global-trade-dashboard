"""Seasonal mix inputs and observed redistribution of generation shares."""

from statistics import mean

MIX = ("coal", "gas", "renewables", "nuclear", "other")
EU_NUCLEAR_SOURCE = "https://energy.ec.europa.eu/news/5-things-you-should-know-about-nuclear-energy-2026-05-19_en"
# European Commission and Eurostat identify the EU countries with operating reactors.
# Lithuania's operation ended in 2009, outside this model's history.
EU_NO_NUCLEAR = frozenset("AUT HRV CYP DNK EST GRC IRL ITA LVA LTU LUX MLT POL PRT".split())
POLICIES = {
    "EU27": [
        {"label": "재생에너지 지침 · 2030년 총최종에너지의 42.5% 이상", "kind": "법정 목표",
         "url": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A02018L2001-20240606"},
    ],
    "DEU": [
        {"label": "석탄발전 2038년 말까지 종료", "kind": "법정 종료", "fuel": "coal", "from_year": 2039,
         "url": "https://www.gesetze-im-internet.de/kvbg/BJNR181810020.html"},
        {"label": "2023년 4월 마지막 상업 원전 가동 종료", "kind": "설비 상태", "fuel": "nuclear", "from_year": 2024,
         "url": "https://www.bundesumweltministerium.de/themen/nukleare-sicherheit/ueberblick-nukleare-sicherheit"},
    ],
    "POL": [
        {"label": "첫 상업 원전 2036년 가동 계획", "kind": "정부 일정", "fuel": "nuclear", "before_year": 2036,
         "url": "https://www.gov.pl/web/energia/sprawniej-i-szybciej-do-polskiego-atomu-rzad-przyjal-projekt-zmian"},
    ],
    "FRA": [
        {"label": "PPE3 원전 연간 생산 목표 · 2030년 380 TWh, 2035년 420 TWh", "kind": "정부 목표",
         "url": "https://www.info.gouv.fr/actualite/ppe-3-la-nouvelle-feuille-de-route-energetique-de-la-france"},
    ],
    "NLD": [
        {"label": "2030년 1월부터 석탄 발전연료 사용 금지", "kind": "법정 금지", "fuel": "coal", "from_year": 2030,
         "url": "https://zoek.officielebekendmakingen.nl/stb-2019-493.html"},
    ],
    "ESP": [
        {"label": "PNIEC · 2030년 총발전량의 재생에너지 비중 81%", "kind": "정부 목표",
         "url": "https://www.miteco.gob.es/es/prensa/ultimas-noticias/2024/septiembre/el-gobierno-aprueba-la-actualizacion-del-plan-nacional-integrado.html"},
    ],
    "CZE": [
        {"label": "2033년 석탄 발전설비 퇴출 계획", "kind": "정부 계획",
         "url": "https://mpo.gov.cz/assets/cz/energetika/testovaci-clanky/2025/12/Czechia2025.pdf"},
    ],
    "KOR": [
        {"label": "제11차 전기본 2038년 발전 비중 전망 · 석탄 10.1%, LNG 10.6%, 재생 29.2%, 원전 35.2%",
         "kind": "2025년 확정 계획",
         "url": "https://kesis.keei.re.kr/pdfOpen.es?bid=0027&list_no=2482&seq=1#page=55"},
    ],
}


def mix_history(series, issue, code, pj_per_twh):
    needed = ("total", "coal", "gas", "renewables")
    common = set.intersection(*(set(series.get(fuel, {})) for fuel in needed))
    history = {}
    for period in sorted(p for p in common if p < issue):
        total, coal, gas, renewable = (series[fuel][period] / pj_per_twh for fuel in needed)
        nuclear = series.get("nuclear", {}).get(period)
        if nuclear is None:
            if code not in EU_NO_NUCLEAR and not (code == "DEU" and period >= "2023-05"):
                continue
            nuclear = 0
        nuclear /= pj_per_twh
        recorded = coal + gas + renewable + nuclear
        if total <= 0 or recorded > total + 0.005:
            continue
        scale = total / max(total, recorded)
        history[period] = (coal * scale, gas * scale, renewable * scale, nuclear * scale, max(0, total - recorded))
    return history


def observed_switches(history, shift):
    """Allocate each share loss across share gains in the same month, by size."""
    recent = sorted(history)[-60:]
    moved = [[0.0] * len(MIX) for _ in MIX]
    counts = [0] * len(MIX)
    for period in recent:
        previous = history.get(shift(period, -12))
        if previous is None:
            continue
        actual = history[period]
        total = sum(actual)
        scale = total / sum(previous)
        changes = [now - then * scale for now, then in zip(actual, previous)]
        gains = [max(0, change) for change in changes]
        gain = sum(gains)
        if gain == 0:
            continue
        for source, change in enumerate(changes):
            if -change < max(0.01, total * 0.0025):
                continue
            counts[source] += 1
            for destination, increase in enumerate(gains):
                moved[source][destination] += -change * increase / gain
    return {fuel: {"samples": counts[index], "weights": dict(zip(MIX, moved[index]))}
            for index, fuel in enumerate(MIX) if counts[index] >= 12}


def transition_data(series, market, issue, code, shift, pj_per_twh):
    history = mix_history(series, issue, code, pj_per_twh)
    if not history:
        return None
    baseline = []
    for month in market["months"]:
        reference = [history[period] for lag in (12, 24, 36)
                     if (period := shift(month["period"], -lag)) in history]
        if not reference:
            return None
        # Retain the operational coal/gas estimates; apportion remaining generation by historical composition.
        total = month["generation_twh"]
        coal, gas = (month[fuel]["generation_twh"] for fuel in MIX[:2])
        residual = max(0.0, total - coal - gas)
        fractions = [mean(row[index] for row in reference) for index in range(2, len(MIX))]
        if code == "DEU" and month["period"] >= "2023-05":
            fractions[1] = 0
        if sum(fractions) == 0 and residual > 1e-8:
            return None
        others = [residual * value / sum(fractions) if residual else 0.0 for value in fractions]
        baseline.append({"period": month["period"], "twh": dict(zip(MIX, (coal, gas, *others)))})
    policies = POLICIES.get(code, [])
    if code in EU_NO_NUCLEAR and code != "POL":
        policies = [*policies, {"label": "현재 가동 중인 상업 원전 없음", "kind": "설비 상태", "fuel": "nuclear",
                                "before_year": int(baseline[-1]["period"][:4]) + 1, "url": EU_NUCLEAR_SOURCE}]
    return {"months": baseline, "history_through": max(history), "switches": observed_switches(history, shift),
            "policies": policies}
