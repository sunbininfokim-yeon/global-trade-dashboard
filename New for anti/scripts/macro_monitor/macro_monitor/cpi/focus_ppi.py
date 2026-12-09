"""Observed monthly BLS producer-price context, never CPI forecasts."""

from csv import DictReader
from datetime import date
from io import StringIO
from math import isfinite

from .monthly import shift


# External ID -> CPI item, BLS series via FRED, scope/label.
SERIES = {
    "ppi_flour_milling": ("flour_mixes", "PCU311211311211", "제분업 생산자물가",
                          "제분업 출하가격이며 소매 밀가루·조제 분말 가격이 아님"),
    "ppi_whole_fluid_milk": ("whole_milk", "PCU31151131151151", "포장 전지우유 생산자물가",
                             "초고온·가향 제품을 뺀 포장 전지우유 제조업 가격; 소매가와 구분"),
    "ppi_frozen_produce": ("frozen_produce", "PCU311411311411", "냉동 과일·채소 제조업 생산자물가",
                           "냉동 과일·채소 제조업 출하가격; 소매 바구니와 구성 비중이 다름"),
    "ppi_passenger_car_rental": ("car_truck_rental", "PCU532111532111", "승용차 대여업 생산자물가",
                                 "승용차 대여업이 받는 가격; 소비자용 자동차·트럭 CPI 전체가 아님"),
    "ppi_general_hospitals": ("hospital_services", "PCU622110622110", "일반 내·외과 병원 생산자물가",
                              "병원 업종 단가로 지불자와 제공 서비스 범위가 병원 CPI와 다름"),
    "ppi_health_insurance_carriers": ("health_insurance", "PCU524114524114", "건강·의료보험사 생산자물가",
                                      "보험료 계열; 보험사 유보수익을 간접 반영하는 건강보험 CPI와 다름"),
    "ppi_commercial_bakeries": ("bakery_products", "PCU311812311812", "상업 제빵업 생산자물가",
                                "제빵업체 출하가격으로 소비자용 제빵 제품의 소매가격과 구분"),
    "ppi_hotels_motels": ("hotels_motels", "PCU721110721110", "호텔·모텔 업종 생산자물가",
                         "카지노 호텔 제외 호텔·모텔 업종 단가로 CPI 표본과 다름"),
    "ppi_vehicle_parts": ("motor_vehicle_parts", "PCU33633363", "자동차 부품 제조업 생산자물가",
                          "제조업체가 받는 가격으로 소비자용 부품·장비 가격과 다름"),
}
CSV_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=" + ",".join(v[1] for v in SERIES.values())


def parse_csv(payload):
    reader = DictReader(StringIO(payload))
    ids = [v[1] for v in SERIES.values()]
    if reader.fieldnames != ["observation_date", *ids]:
        raise ValueError("unexpected FRED PPI columns")
    levels = {sid: {} for sid in ids}
    months = set()
    for row in reader:
        if None in row or any(value is None for value in row.values()):
            raise ValueError("malformed FRED PPI row")
        raw = row["observation_date"]
        day = date.fromisoformat(raw)
        if day.day != 1 or raw != day.isoformat() or raw[:7] in months:
            raise ValueError("ambiguous monthly FRED PPI period")
        month = raw[:7]
        months.add(month)
        for sid in ids:
            if row[sid] in ("", "."):
                continue
            point = float(row[sid])
            if not isfinite(point) or point <= 0:
                raise ValueError("invalid FRED PPI index")
            levels[sid][month] = point
    if not months:
        raise ValueError("empty FRED PPI response")
    return levels


def observation(levels, ref, today):
    cutoff = min(ref, today.isoformat()[:7])
    month = max((m for m in levels if m <= cutoff), default=None)
    if month is None:
        return {"status": "not_available", "reference_period": None}
    if month < shift(ref, -1):
        return {"status": "stale", "reference_period": month}

    def change(offset):
        base = levels.get(shift(month, -offset))
        return round((levels[month] / base - 1) * 100, 4) if base else None

    return {"status": "observed", "reference_period": month, "index": levels[month],
            "mom_pct": change(1), "yoy_pct": change(12), "adjustment": "NSA",
            "unit": "BLS PPI index, NSA", "interpretation": "producer_price_context_not_cpi_forecast"}
