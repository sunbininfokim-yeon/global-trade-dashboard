"""미국(SEC 10-K) 산업별 핵심 지표: companyfacts 의 주석 태그로 만든다 (키·유료 자료 없음).

한국 사업보고서 표를 읽는 industry_kpi.py 의 미국판. 같은 출력 모양(core·profile·지표별 dict)이라 화면 카드를 같이 쓴다.
companyfacts 에는 부문·지역처럼 축(dimension)이 붙은 값과 문장이 없다: 기종·매장·품목별 구성은 여기서 만들 수 없고, 없는 태그는 비워 둔다.
"""
from __future__ import annotations

from .sec_rows import _value, financial_kind_for_sic, fiscal_year_ends

VERSION = 1

# (id, 이름, SIC 범위들, 앞에 둘 지표 순서, 이름 바꿔 달기)
PROFILES = [
    ("us_semiconductor", "반도체", ((3674, 3674), (3559, 3559)), ("inventory", "purchase_commitments", "rd", "customer_advances", "backlog", "lease_commitments"), {}),
    ("us_software", "소프트웨어·인터넷·클라우드", ((7370, 7379),), ("backlog", "backlog_years", "customer_advances", "rd", "purchase_commitments", "lease_commitments"),
     {"lease_commitments": "리스 약정 (데이터센터·사무실)"}),
    ("us_aero", "항공우주·방산", ((3720, 3729), (3760, 3769), (3812, 3812), (3730, 3731)), ("backlog", "backlog_years", "customer_advances", "loss_provision", "inventory", "warranty", "rd"), {}),
    ("us_pharma", "제약·바이오", ((2833, 2836), (8731, 8731)), ("rd", "inventory", "advertising", "purchase_commitments", "backlog"), {}),
    ("us_auto", "자동차", ((3711, 3716),), ("inventory", "warranty", "customer_advances", "backlog", "rd", "purchase_commitments", "lease_commitments"), {}),
    ("us_hardware", "전자기기·통신장비", ((3570, 3579), (3660, 3679)), ("inventory", "purchase_commitments", "customer_advances", "backlog", "rd", "warranty", "lease_commitments"), {}),
    ("us_machinery", "기계·전기장비", ((3400, 3569), (3580, 3659), (3690, 3699), (3820, 3873)), ("backlog", "backlog_years", "inventory", "customer_advances", "warranty", "rd", "purchase_commitments"), {}),
    ("us_construction", "건설·엔지니어링", ((1500, 1799), (8711, 8711)), ("backlog", "backlog_years", "customer_advances", "loss_provision", "inventory", "warranty"), {}),
    ("us_mining", "광업·금속", ((1000, 1099), (1200, 1299), (1400, 1499), (3310, 3399)), ("inventory", "retirement", "purchase_commitments", "lease_commitments", "rd"), {}),
    ("us_energy", "석유·가스·정유", ((1300, 1389), (2911, 2911), (4610, 4619), (4922, 4924)), ("inventory", "retirement", "purchase_commitments", "lease_commitments", "rd"), {}),
    ("us_utility", "전력·가스", ((4900, 4991),), ("purchase_commitments", "retirement", "inventory", "lease_commitments"), {"inventory": "연료·저장품 재고"}),
    ("us_airline", "항공", ((4512, 4522),), ("purchase_commitments", "lease_commitments", "customer_advances", "inventory"),
     {"purchase_commitments": "구매 약정 (항공기 등)", "lease_commitments": "리스 약정 (항공기·공항)", "customer_advances": "선수금 (미사용 항공권 등)"}),
    ("us_shipping", "해운", ((4400, 4499),), ("purchase_commitments", "lease_commitments", "backlog", "inventory"), {"lease_commitments": "리스 약정 (용선 등)"}),
    ("us_retail", "소매·유통", ((5000, 5999),), ("inventory", "lease_commitments", "advertising", "customer_advances", "purchase_commitments"), {"lease_commitments": "리스 약정 (매장·창고)"}),
    ("us_consumer", "음식료·소비재", ((2000, 2399), (2840, 2844)), ("inventory", "advertising", "purchase_commitments", "lease_commitments", "rd"), {}),
    ("us_media", "미디어·콘텐츠", ((4830, 4899), (7800, 7999), (2700, 2799)), ("purchase_commitments", "advertising", "customer_advances", "rd", "lease_commitments"),
     {"purchase_commitments": "구매 약정 (콘텐츠 등)"}),
]
_GENERAL = ("us_general", "일반", (), ("backlog", "inventory", "rd", "customer_advances", "purchase_commitments", "lease_commitments"), {})

INVENTORY = ["InventoryNet", "InventoryNetOfAllowancesCustomerAdvancesAndProgressBillings", "InventoryGross"]
MIX = [("원재료·부품", ["InventoryRawMaterialsNetOfReserves", "InventoryRawMaterialsAndPurchasedPartsNetOfReserves", "InventoryRawMaterials",
                     "InventoryRawMaterialsAndSuppliesNetOfReserves"]),
       ("재공품", ["InventoryWorkInProcessNetOfReserves", "InventoryWorkInProcess"]),
       ("완제품", ["InventoryFinishedGoodsNetOfReserves", "InventoryFinishedGoods"]),
       ("소모품", ["InventorySuppliesNetOfReserves"]), ("부품", ["InventoryPartsAndComponentsNetOfReserves"])]
COGS = ["CostOfRevenue", "CostOfGoodsAndServicesSold", "CostOfGoodsSold"]
REVENUE = ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet"]
PURCHASE = [("UnrecordedUnconditionalPurchaseObligationBalanceSheetAmount", "UnrecordedUnconditionalPurchaseObligationBalanceOnFirstAnniversary"),
            ("PurchaseObligation", "PurchaseObligationDueInNextTwelveMonths")]
RD = ["ResearchAndDevelopmentExpense", "ResearchAndDevelopmentExpenseExcludingAcquiredInProcessCost"]


def profile(sic) -> tuple:
    try:
        n = int(sic)
    except (TypeError, ValueError):
        return _GENERAL
    return next((p for p in PROFILES if any(lo <= n <= hi for lo, hi in p[2])), _GENERAL)


def _series(facts, concepts, ends, flow) -> dict[str, float]:
    """{연도: 값}. 연도마다 앞선 태그부터 찾는다 (회사가 중간에 태그를 바꾼다)."""
    return {e[:4]: v for e in ends if (v := _value(facts, concepts, e, flow)[0]) is not None}


def _pick_rd(facts, ends) -> dict[str, float]:
    # 두 태그를 함께 쓰면 작은 쪽은 일부 항목이다 (Johnson & Johnson: 147억 달러 vs 1억 달러)
    two = [_series(facts, [c], ends, True) for c in RD]
    return {y: max(s[y] for s in two if y in s) for y in sorted({y for s in two for y in s})}


def sec_industry(facts: dict, sic, fiscal_year_end: str, years: int = 3) -> dict | None:
    if financial_kind_for_sic(sic) or 6000 <= int(sic or 0) <= 6799:
        return None  # 은행·보험·증권은 financial_kpis 가 따로 다룬다
    ends = [e for e in fiscal_year_ends(facts) if e <= fiscal_year_end][-years:]
    if not ends or ends[-1] != fiscal_year_end:
        return None
    y = fiscal_year_end[:4]
    pid, name, _, order, labels = profile(sic)
    val = lambda concepts, flow=False: _value(facts, concepts, fiscal_year_end, flow)[0]  # noqa: E731
    revs = {e[:4]: max((v for c in REVENUE if (v := _value(facts, [c], e, True)[0]) is not None), default=None) for e in ends}
    revenue = revs.get(y)
    out: dict = {"version": VERSION, "fiscal_year": int(y), "revenue": revenue, "currency": "USD"}

    def item(key, concepts, flow=False, **extra):
        s = _series(facts, concepts, ends, flow)
        if s.get(y):
            out[key] = {"value": s[y], "currency": "USD", "series": s,
                        **({"to_sales": round(s[y] / revenue, 4)} if revenue else {}), **{k: v for k, v in extra.items() if v is not None}}

    rpo = _series(facts, ["RevenueRemainingPerformanceObligation"], ends, False)
    if rpo.get(y):
        out["backlog"] = {"value": rpo[y], "currency": "USD", "series": rpo, "segments": [], "basis": "10-K 주석의 잔여 수행의무(RPO)",
                          "note": "계약이 확정된 금액만이라 회사가 따로 발표하는 수주잔고와 다를 수 있다"}
        if revenue:
            out["backlog_years"] = round(rpo[y] / revenue, 2)

    inv = _series(facts, INVENTORY, ends, False)
    if inv.get(y):
        mix = {n: v for n, c in MIX if (v := val(c))}
        gap = inv[y] - sum(mix.values())
        if mix and gap < -0.03 * inv[y]:
            mix = {}  # 평가 전 금액이거나 겹치는 태그: 합이 총액을 넘으면 구성을 보이지 않는다
        elif mix and gap > 0.03 * inv[y]:
            mix["태그 없는 나머지"] = gap
        assets = _series(facts, ["Assets"], ends, False)
        cogs = {e[:4]: _value(facts, COGS, e, True)[0] for e in ends}
        out["inventory"] = {"total": inv, "currency": "USD", "mix": mix, "days_basis": "기말 재고 ÷ 매출원가 × 365",
                            "share_of_assets": {k: round(v / assets[k], 4) for k, v in inv.items() if assets.get(k)},
                            "days": {k: round(v / cogs[k] * 365, 1) for k, v in inv.items() if cogs.get(k)}}
    rd = _pick_rd(facts, ends)
    if rd.get(y):
        out["rd"] = {"values": rd, "currency": "USD", "ratio": {k: round(v / revs[k], 4) for k, v in rd.items() if revs.get(k)}}

    item("customer_advances", ["ContractWithCustomerLiability"])
    if "customer_advances" not in out:
        a, b = val(["ContractWithCustomerLiabilityCurrent", "DeferredRevenueCurrent"]), val(["ContractWithCustomerLiabilityNoncurrent", "DeferredRevenueNoncurrent"])
        if a:
            item("customer_advances", ["ContractWithCustomerLiabilityCurrent", "DeferredRevenueCurrent"])
            out["customer_advances"].update({"value": a + b, "to_sales": round((a + b) / revenue, 4) if revenue else None, "series": {y: a + b}} if b else {"note": "유동(1년 안) 몫"})
    # 총액과 1년 안의 몫은 같은 태그 묶음에서만 짝짓는다 (Netflix 는 두 묶음을 다 쓰고 금액이 다르다: 만기표가 있는 쪽을 쓴다).
    # ContractualObligation 은 부채·리스까지 더한 총계라 쓰지 않는다 (Amazon)
    fams = [(t, val([n])) for t, n in PURCHASE if val([t])]
    if fams:
        total, near = max(fams, key=lambda f: f[1] is not None)
        item("purchase_commitments", [total], within_1y=near)
    item("warranty", ["ProductWarrantyAccrual", "StandardProductWarrantyAccrual"])
    item("retirement", ["AssetRetirementObligation"])
    item("advertising", ["AdvertisingExpense", "MarketingAndAdvertisingExpense"], True)
    item("loss_accrual", ["ProvisionForLossOnContracts"])
    if "loss_accrual" in out:
        l = out.pop("loss_accrual")
        prev = [l["series"][k] for k in sorted(l["series"]) if k < y]
        out["loss_provision"] = {"end": l["value"], "begin": prev[-1] if prev else None, "currency": "USD"}
    lease = val(["LesseeOperatingLeaseLiabilityPaymentsDue"])
    if lease:
        out["lease_commitments"] = {"items": [{"asset": "운용리스", "value": lease, "currency": "USD",
                                               "within_1y": val(["LesseeOperatingLeaseLiabilityPaymentsDueNextTwelveMonths"])}]}
        fin = val(["FinanceLeaseLiabilityPaymentsDue"])
        if fin:
            out["lease_commitments"]["items"].append({"asset": "금융리스", "value": fin, "currency": "USD"})
        later = val(["LesseeOperatingLeaseLeaseNotYetCommencedAmount", "UnrecordedUnconditionalPurchaseObligationLeases"])
        if later:
            out["lease_commitments"]["items"].append({"asset": "아직 시작 안 한 리스", "value": later, "currency": "USD"})
    core = [k for k in order if k in out]
    if not core:
        return None
    out["profile"] = {"id": pid, "name": name, "labels": labels, "from": f"SIC {sic}"}
    out["core"] = core
    return out
