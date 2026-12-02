"""빈 카드 채우기: 엔진의 엄격 카드와 공시계정 대체 카드가 모두 비었을 때의 계산값.

The PE/CR engine leaves a card empty when its strict definition needs a
hand-reviewed note input (원금 상환 스케줄, 유지보수 설비투자, CFADS ...) and it
has no reported-basis twin. Most of those have a standard analyst
approximation from the filed statements. This module computes it, says
exactly which approximation it is (`definition`) and lists the parts, so the
screen can show the number with an "엔진 계산" badge instead of a blank.

It never overrides a card that has a value -- strict or reported.
"""
from __future__ import annotations

from .investor_metrics import _num, _pick
from .liquidity import CASH, INVENTORY, PAYABLES, RECEIVABLES, net_debt_wide, short_term_debt

INTEREST_EXPENSE = (["dart_InterestExpenseFinanceExpense", "ifrs-full_InterestExpense"], ["이자비용", "이자비용(금융원가)"])
INTEREST_PAID = (["ifrs-full_InterestPaidClassifiedAsOperatingActivities", "ifrs-full_InterestPaidClassifiedAsFinancingActivities",
                  "ifrs-full_InterestPaid"], ["이자의 지급", "이자지급", "이자의지급", "이자 지급"])
TAX_PAID = (["ifrs-full_IncomeTaxesPaidRefundClassifiedAsOperatingActivities", "ifrs-full_IncomeTaxesPaidRefund"],
            ["법인세의 납부", "법인세납부", "법인세의 지급", "법인세 납부"])
PRETAX = (["ifrs-full_ProfitLossBeforeTax"], ["법인세비용차감전순이익", "법인세비용차감전순이익(손실)"])
REVENUE = (["ifrs-full_Revenue"], ["매출액", "영업수익", "수익(매출액)"])
EQUITY = (["ifrs-full_Equity"], ["자본총계"])
PARENT_EQUITY = (["ifrs-full_EquityAttributableToOwnersOfParent"], ["지배기업 소유주지분", "지배기업소유주지분"])


def _v(rows, sj, spec, field="thstrm_amount"):
    for s in ((sj,) if sj != "IS" else ("IS", "CIS")):
        row, _ = _pick(rows, s, *spec)
        if row:
            v = _num(row.get(field))
            if v is not None:
                return v, row.get("account_nm")
    return None, None


def _val(card):
    v = (card or {}).get("value")
    return v if isinstance(v, (int, float)) else None


def _fill(value, definition, parts):
    if value is None:
        return None
    return {"value": value, "basis": "computed", "definition": definition,
            "parts": [{"label": l, "value": v} for l, v in parts if v is not None]}


def card_fill(cards: dict, fy_rows: list, *, liquidity: dict | None = None, market_cap: float | None = None,
              ebitda: float | None = None) -> dict:
    cards = cards or {}
    rows = fy_rows or []
    has = lambda k, alt=None: _val(cards.get(k)) is not None or (alt and _val(cards.get(alt)) is not None)  # noqa: E731
    out = {}
    rev, _ = _v(rows, "IS", REVENUE)
    op = _val(cards.get("operating_income"))
    if ebitda is None:
        ebitda = _val(cards.get("ebitda")) if _val(cards.get("ebitda")) is not None else _val(cards.get("ebitda_cf"))
    da = ebitda - op if ebitda is not None and op is not None else None

    # EBIT = 세전이익 + 이자비용 (이자수익 미차감 -- 별도 표시가 드물다); 없으면 영업이익
    if not has("ebit"):
        pre, _ = _v(rows, "IS", PRETAX)
        ie, ie_nm = _v(rows, "IS", INTEREST_EXPENSE)
        if pre is not None and ie is not None:
            out["ebit"] = _fill(pre + abs(ie), "세전이익 + 이자비용 (손익계산서)", [("법인세비용차감전순이익", pre), (f"+ {ie_nm}", abs(ie))])
        elif op is not None:
            out["ebit"] = _fill(op, "이자비용이 손익계산서에 따로 없어 영업이익으로 대체", [("영업이익", op)])

    # 이자보상배율 = 영업이익 ÷ 이자비용 (손익계산서), 없으면 ÷ 이자 지급액 (현금흐름표)
    if not has("interest_coverage", "interest_coverage_cash") and op is not None:
        ie, ie_nm = _v(rows, "IS", INTEREST_EXPENSE)
        src = "손익계산서 이자비용"
        if not ie:
            ie, ie_nm = _v(rows, "CF", INTEREST_PAID)
            src = "현금흐름표 이자 지급액"
        if ie:
            out["interest_coverage"] = _fill(op / abs(ie), f"영업이익 ÷ {src}", [("영업이익", op), (f"÷ {ie_nm}", abs(ie))])

    liq = liquidity or {}
    fy = liq.get("fy") or (short_term_debt(rows) and {**short_term_debt(rows)})
    if fy and not has("debt_due_within_1y"):
        out["debt_due_within_1y"] = _fill(fy["total"], "재무상태표 이자부 유동부채(단기차입금·유동성장기차입금·유동성사채·CP·유동리스) — 약정 원금 스케줄 대신",
                                          [(p.get("account") or p["label"], p["value"]) for p in fy["parts"]])
    cash, cash_nm = _v(rows, "BS", CASH)
    if fy and not has("liquidity_coverage_1y") and fy.get("total"):
        liquid = (fy.get("cash") if fy.get("cash") is not None else cash)
        dep = fy.get("short_term_deposits") or 0
        if liquid is not None:
            out["liquidity_coverage_1y"] = _fill((liquid + dep) / fy["total"], "(현금 + 단기금융상품) ÷ 1년 내 만기 이자부 부채",
                                                 [("현금및현금성자산", liquid), ("+ 단기금융상품", dep or None), ("÷ 1년 내 만기 차입", fy["total"])])
    if fy and not has("financing_principal_due_1y_share") and fy.get("share_of_debt") is not None:
        out["financing_principal_due_1y_share"] = _fill(fy["share_of_debt"], "1년 내 만기 이자부 부채 ÷ 총 이자부 부채 (재무상태표)",
                                                        [("1년 내 만기", fy["total"])])

    # DSCR ≈ (영업현금흐름 + 이자 지급액) ÷ (이자 지급액 + 1년 내 만기 원금)
    if not has("dscr") and fy and fy.get("total"):
        cfo = _val(cards.get("cfo"))
        ip, _ = _v(rows, "CF", INTEREST_PAID)
        if cfo is not None and ip is not None:
            ip = abs(ip)
            out["dscr"] = _fill((cfo + ip) / (ip + fy["total"]),
                                "(영업현금흐름 + 이자 지급액) ÷ (이자 지급액 + 1년 내 만기 이자부 부채). 만기 부채를 전액 상환한다고 본 보수적 값",
                                [("영업활동현금흐름", cfo), ("+ 이자 지급액", ip), ("÷ 1년 내 만기 차입", fy["total"])])

    # 순차입금 (계정명까지 찾은 차입금 − 현금) and its ratios
    nd = None
    if not has("net_debt", "net_debt_reported"):
        w = liq.get("net_debt_wide") or net_debt_wide(rows)
        if w:
            nd = w["value"]
            out["net_debt"] = _fill(nd, w["basis"], [(p.get("account") or p["label"], p["value"]) for p in w["parts"]]
                                    + [("− 현금및현금성자산", w["cash"])])
    else:
        nd = _val(cards.get("net_debt")) if _val(cards.get("net_debt")) is not None else _val(cards.get("net_debt_reported"))
    if not has("net_debt_to_ebitda", "net_debt_reported_to_ebitda") and nd is not None and ebitda and ebitda > 0:
        out["net_debt_to_ebitda"] = _fill(nd / ebitda, "순차입금 ÷ EBITDA", [("순차입금", nd), ("÷ EBITDA", ebitda)])

    # EV = 시가총액 + 순차입금 + 비지배지분
    ev = _val(cards.get("ev")) if _val(cards.get("ev")) is not None else _val(cards.get("ev_reported"))
    if ev is None and market_cap is not None and nd is not None:
        eq, _ = _v(rows, "BS", EQUITY)
        peq, _ = _v(rows, "BS", PARENT_EQUITY)
        nci = eq - peq if eq is not None and peq is not None else 0
        ev = market_cap + nd + nci
        out["ev"] = _fill(ev, "시가총액 + 순차입금(계정명 포함) + 비지배지분", [("시가총액", market_cap), ("+ 순차입금", nd), ("+ 비지배지분", nci or None)])
    if ev is not None:
        if not has("ev_to_ebitda", "ev_reported_to_ebitda") and ebitda and ebitda > 0:
            out["ev_to_ebitda"] = _fill(ev / ebitda, "EV ÷ EBITDA", [("EV", ev), ("÷ EBITDA", ebitda)])
        if not has("ev_to_sales", "ev_reported_to_sales") and rev:
            out["ev_to_sales"] = _fill(ev / rev, "EV ÷ 매출", [("EV", ev), ("÷ 매출", rev)])
        ebit = _val(cards.get("ebit")) if _val(cards.get("ebit")) is not None else (out.get("ebit") or {}).get("value")
        if not has("ev_to_ebit") and ebit and ebit > 0:
            out["ev_to_ebit"] = _fill(ev / ebit, "EV ÷ EBIT", [("EV", ev), ("÷ EBIT", ebit)])

    # 영업운전자본 = 매출채권 + 재고 − 매입채무 (기타채권·채무 포함 계정이면 그렇게 표시)
    ar, ar_nm = _v(rows, "BS", RECEIVABLES)
    inv, _ = _v(rows, "BS", INVENTORY)
    ap, ap_nm = _v(rows, "BS", PAYABLES)
    if ar is not None and ap is not None:
        nwc = ar + (inv or 0) - ap
        if not has("operating_nwc"):
            out["operating_nwc"] = _fill(nwc, f"{ar_nm} + 재고자산 − {ap_nm}", [(ar_nm, ar), ("+ 재고자산", inv), (f"− {ap_nm}", ap)])
        ar0, _ = _v(rows, "BS", RECEIVABLES, "frmtrm_amount")
        inv0, _ = _v(rows, "BS", INVENTORY, "frmtrm_amount")
        ap0, _ = _v(rows, "BS", PAYABLES, "frmtrm_amount")
        if not has("operating_nwc_change") and ar0 is not None and ap0 is not None:
            prev = ar0 + (inv0 or 0) - ap0
            out["operating_nwc_change"] = _fill(nwc - prev, "당기말 영업운전자본 − 전기말", [("당기말", nwc), ("− 전기말", prev)])
    if not has("ccc_days") and liq.get("ccc_wide"):
        c = liq["ccc_wide"]
        out["ccc_days"] = {"value": c["value"], "basis": "computed", "definition": c["basis"],
                           "parts": [{"label": f"매출채권 회전일수 ({c.get('receivables_account') or ''})", "days": c["dso"]},
                                     {"label": "재고 회전일수", "days": c["dio"]},
                                     {"label": f"− 매입채무 회전일수 ({c.get('payables_account') or ''})", "days": c["dpo"]}]}

    # EBITDA = 영업이익 + 현금흐름표 감가상각비·무형자산상각비
    if not has("ebitda", "ebitda_cf") and op is not None:
        dep, dep_nm = _v(rows, "CF", (["ifrs-full_AdjustmentsForDepreciationExpense", "dart_DepreciationExpenses"],
                                     ["감가상각비", "유형자산감가상각비"]))
        amo, _ = _v(rows, "CF", (["ifrs-full_AdjustmentsForAmortisationExpense", "dart_AmortisationExpenses"], ["무형자산상각비"]))
        if dep is not None:
            e = op + abs(dep) + abs(amo or 0)
            out["ebitda"] = _fill(e, "영업이익 + 감가상각비 + 무형자산상각비 (현금흐름표 조정항목)",
                                  [("영업이익", op), (f"+ {dep_nm}", abs(dep)), ("+ 무형자산상각비", abs(amo) if amo else None)])
            if rev and not has("ebitda_margin", "ebitda_cf_margin"):
                out["ebitda_margin"] = _fill(e / rev, "EBITDA ÷ 매출", [("EBITDA", e), ("÷ 매출", rev)])
            da = da if da is not None else e - op

    # 유지보수 설비투자 ≈ 감가상각비 (자산을 현 수준으로 유지하는 데 드는 투자의 표준 근사)
    if not has("maintenance_capex") and da is not None and da > 0:
        out["maintenance_capex"] = _fill(da, "감가상각비로 근사 (설비를 지금 수준으로 유지하는 투자 ≈ 상각비)", [("감가·상각비", da)])
        cfo = _val(cards.get("cfo"))
        if not has("owner_earnings_proxy") and cfo is not None:
            out["owner_earnings_proxy"] = _fill(cfo - da, "영업현금흐름 − 유지보수 설비투자(≈ 감가상각비)", [("영업활동현금흐름", cfo), ("− 감가·상각비", da)])
    return {k: v for k, v in out.items() if v}
