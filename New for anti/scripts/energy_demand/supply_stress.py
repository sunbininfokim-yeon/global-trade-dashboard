"""Evidence and comparable recent generation limits for power fuel supply scenarios."""

JANUARY_2027 = {
    "period": "2027-01",
    "checked_at": "2026-12-07",
    "storage": {
        "published": "2026-12-06",
        "url": "https://www.gie.eu/",
        "levels": {
            "EU27": {"fill_pct": 61.33, "twh": 694.50},
            "DEU": {"fill_pct": 47.95, "twh": 118.61},
            "POL": {"fill_pct": 86.35, "twh": 31.82},
            "FRA": {"fill_pct": 60.54, "twh": 75.00},
            "NLD": {"fill_pct": 52.22, "twh": 75.21},
        },
    },
    "lng_sendout": {
        "published": "2026-12-06",
        "url": "https://alsi.gie.eu/",
        "gwh_day": {"EU27": 4115.6, "DEU": 356.1, "POL": 123.0, "FRA": 487.9, "NLD": 695.1},
    },
    "factors": [
        {"title": "EU 러시아산 장기계약 LNG",
         "text": "2027년 1월 1일부터 기존 장기계약에 적용되던 예외가 종료됩니다. 대체 화물과 저장·배관 공급이 발전소 인도분을 얼마나 보완하는지가 변수입니다.",
         "url": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32026R0261"},
        {"title": "LNG 조달 긴축",
         "text": "ENTSOG는 동절기 LNG 확보가 제한될 경우 저장고 인출 부담과 한파 취약성이 커지는 경우를 검토했습니다.",
         "url": "https://www.entsog.eu/media/38034"},
        {"title": "라인강 내륙 석탄 운송", "regions": ["EU27", "DEU", "NLD"],
         "text": "카우프 수위 89cm(12월 7일 05시 현지). 선박 적재와 운임에 영향을 줄 수 있는 관측 지표입니다.",
         "url": "https://www.elwis.de/DE/dynamisch/Wasserstaende/Pegeleinzeln:KAUB"},
    ],
}


def supply_limits(history, target, shift):
    if not history:
        return None

    def window(years, minimum):
        same_month = [period for year in range(1, years + 1) if (period := shift(target, -12 * year)) in history]
        if len(same_month) < minimum:
            return None
        return {"comparison_months": same_month, "limits_twh": {
            fuel: max(history[period][i] for period in same_month)
            if any(row[i] > 0 for row in recent) else 0.0 for i, fuel in enumerate(("coal", "gas"), 1)
        }}

    latest = max(history)
    recent = [history[period] for step in range(3) if (period := shift(latest, -step)) in history]
    short = window(3, 2)
    extended = window(5, 4)
    if short and extended:
        short["extended"] = extended
    return short
