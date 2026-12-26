#!/usr/bin/env python3
"""Large caps -> their listed Korean suppliers: same-day link and next-day lag.

Who supplies whom comes only from annual reports: a company that names a
large cap as a major customer (or is named by it as a supplier), as parsed by
the KFA supply-chain builder into kfa_pecr/supply_v1.json. No hand-made list.
  leader    top LEADER_RANK by market cap, not a holding or financial company,
            with at least MIN_GROUP suppliers
  supplier  listed, below MAX_CAP_SHARE of the leader's market cap, not a
            holding or financial company
  group     suppliers of one leader sharing an industry code (KSIC)

Questions, on daily prices since START:
  same day  does the group move with the leader beyond KOSPI and KOSDAQ?
  lag       does the leader's move of day t show up in the group's next open,
            next session, or 1/2/3/5/10 days later, beyond both indices and
            the group's own move of day t? Newey-West t, then Benjamini-
            Hochberg over every group and lag of the run.
  forecast  quarterly walk-forward: does adding the leader's move lower the
            Brier score for the next open / close direction?
A next-day probability is published only for a group and head that pass the
lag test with a positive sign AND the walk-forward test. Otherwise the file
says there is no confirmed lag. Research only; not a trading signal.

Limits: relations are the latest reports applied to past prices; suppliers
that hide the customer's name are missing; daily bars cannot show lags of
minutes or hours.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import tempfile
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

import numpy as np
import pandas as pd
from scipy.stats import norm

import xmarket as x
from build_kospi200_price_panel import fetch_naver_chart

ROOT = Path(__file__).resolve().parent
PUBLIC = ROOT / "../../public/data"
SCHEMA = "leader-suppliers-v1"
START, WF_START = "2018-01-01", "2020"
LEADER_RANK, MIN_GROUP, MAX_CAP_SHARE = 60, 3, 0.10
MIN_DAYS, ALPHA = 400, 0.05
MAX_MOVE = 0.36   # daily limit is 30%; larger log moves are unadjusted capital changes
LAGS = [("open1", "다음 날 시가"), ("body1", "다음 날 장중"), ("d1", "1일 뒤"), ("d2", "2일 뒤"),
        ("d3", "3일 뒤"), ("d5", "5일 뒤"), ("d10", "10일 뒤")]
HEADS = {"opening": "open1", "closing": "d1"}
EXCLUDED = ("64", "65", "66", "715")   # finance, insurance, head offices / holdings
# Official KSIC (10th) names, shortened; longest matching prefix wins.
KSIC = {
    "20": "화학제품", "201": "기초화학", "204": "기타 화학(소재)", "21": "의약품", "22": "고무·플라스틱",
    "23": "비금속광물(유리·시멘트)", "24": "철강·비철금속", "25": "금속가공", "26": "전자제품", "261": "반도체",
    "262": "전자부품", "263": "컴퓨터·주변장치", "264": "통신·방송장비", "265": "영상·음향기기", "27": "의료·정밀기기",
    "28": "전기장비", "281": "전동기·변압기", "282": "배터리", "283": "전선·케이블", "284": "조명", "285": "가전",
    "29": "일반기계", "291": "일반 산업기계", "292": "특수기계", "2927": "반도체·디스플레이 장비", "30": "자동차부품",
    "31": "조선·항공·철도", "10": "식료품", "11": "음료", "13": "섬유", "14": "의복", "17": "종이·포장", "18": "인쇄",
    "19": "석유정제", "32": "가구", "33": "기타 제조", "35": "전기·가스", "38": "폐기물·재활용", "41": "종합건설",
    "42": "설비·전문공사", "46": "도매·상사", "47": "소매", "49": "육상운송", "50": "해운", "52": "물류·창고",
    "58": "소프트웨어", "59": "콘텐츠", "61": "통신", "62": "IT 서비스", "63": "정보서비스", "70": "연구개발",
    "72": "엔지니어링", "73": "기타 전문서비스", "74": "시설관리", "75": "사업지원",
}


def group_of(code: str) -> tuple[str, str]:
    for size in range(len(code or ""), 1, -1):
        if code[:size] in KSIC:
            return code[:size], KSIC[code[:size]]
    return "etc", "기타"


def excluded(code: str) -> bool:
    return not code or code.startswith(EXCLUDED)


def relations(doc: dict, listed: dict) -> tuple[dict, dict]:
    """({leader: {supplier: evidence}}, leader ranks) from the disclosure file."""
    companies = [c for c in doc["companies"].values() if c.get("stock")]
    industry = {c["stock"]: str(c.get("induty") or "") for c in companies}
    rank = {code: i + 1 for i, code in enumerate(sorted(listed, key=lambda c: -listed[c]["cap"]))}
    links: dict = defaultdict(dict)

    def add(leader, supplier, source, by):
        if leader == supplier or rank.get(leader, 10 ** 6) > LEADER_RANK or supplier not in listed:
            return
        if excluded(industry.get(leader, "")) or excluded(industry.get(supplier, "")):
            return
        if listed[supplier]["cap"] >= MAX_CAP_SHARE * listed[leader]["cap"]:
            return
        links[leader].setdefault(supplier, {"receipt": source["receipt"], "date": source["date"], "by": by,
                                            "industry": industry[supplier]})

    for c in companies:
        for customer in c.get("customers") or []:
            add(customer.get("stock_code"), c["stock"], c, "supplier")
    for c in companies:
        for supplier in c.get("suppliers") or []:
            add(c["stock"], supplier.get("stock_code"), c, "leader")
    return {k: v for k, v in links.items() if len(v) >= MIN_GROUP}, rank


def fetch_listed() -> dict:
    out = {}
    for market in ("KOSPI", "KOSDAQ"):
        for page in range(1, 40):
            url = f"https://m.stock.naver.com/api/stocks/marketValue/{market}?page={page}&pageSize=100"
            with urlopen(Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=20) as r:
                rows = json.loads(r.read())["stocks"]
            if not rows:
                break
            for s in rows:
                if s["stockEndType"] == "stock":
                    out[s["itemCode"]] = {"name": s["stockName"], "market": market,
                                          "cap": float(s["marketValue"].replace(",", ""))}
    if len(out) < 2000:
        raise ValueError(f"market-cap list looks truncated: {len(out)} stocks")
    return out


def fetch_prices(codes, end: str) -> dict:
    def one(code):
        for attempt in range(3):
            try:
                return code, fetch_naver_chart(code, START.replace("-", ""), end)
            except Exception as exc:  # network: retried, then reported by the caller
                error = exc
                time.sleep(1 + attempt)
        print(f"price fetch failed {code}: {error}", file=sys.stderr)
        return code, {}
    with ThreadPoolExecutor(8) as pool:
        return dict(pool.map(one, codes))


def moves(bars: dict, sessions, index: bool = False) -> pd.DataFrame:
    """Log moves per session: next-open gap, open-to-close, close-to-close."""
    rows = {d: (b["open"], b["close"]) for d, b in bars.items()
            if b["open"] > 0 and b["close"] > 0 and (index or b["volume"] > 0)}
    q = pd.DataFrame.from_dict(rows, orient="index", columns=["open", "close"], dtype=float)
    q.index = pd.to_datetime(q.index)
    lq = np.log(q.reindex(sessions))
    out = pd.DataFrame({"gap": lq.open - lq.close.shift(), "body": lq.close - lq.open, "cc": lq.close.diff()})
    return out.where(out.cc.abs() < MAX_MOVE)


def slope(y: pd.Series, controls: list[pd.Series], lags: int = 5):
    """(n, coefficient, Newey-West t) of the first regressor."""
    d = pd.concat([y, *controls], axis=1).dropna().to_numpy()
    if len(d) < MIN_DAYS:
        return None
    a = np.c_[np.ones(len(d)), d[:, 1:]]
    inv = np.linalg.pinv(a.T @ a)
    beta = inv @ (a.T @ d[:, 0])
    u = a * (d[:, 0] - a @ beta)[:, None]
    s = u.T @ u
    for k in range(1, lags + 1):
        g = u[k:].T @ u[:-k]
        s += (1 - k / (lags + 1)) * (g + g.T)
    se = math.sqrt((inv @ s @ inv)[1, 1])
    return len(d), float(beta[1]), float(beta[1] / se)


def bh(pvalues: list[float], alpha: float = ALPHA) -> float:
    """Largest p-value accepted by Benjamini-Hochberg (0 when none is)."""
    p = np.sort(np.asarray(pvalues, float))
    ok = p <= alpha * np.arange(1, len(p) + 1) / len(p)
    return float(p[ok].max()) if ok.any() else 0.0


def ahead(m: pd.DataFrame, lag: str) -> pd.Series:
    if lag == "open1":
        return m.gap.shift(-1)
    if lag == "body1":
        return m.body.shift(-1)
    return m.cc.shift(-int(lag[1:]))


def link_stats(m: pd.DataFrame, lead: pd.Series, k: pd.Series, q: pd.Series, lags) -> dict:
    same = slope(m.cc, [lead, k, q])
    if same is None:
        return {}
    pair = pd.concat([m.cc, lead], axis=1).dropna()
    out = {"n": same[0], "same": {"beta": round(same[1], 3), "t": round(same[2], 2),
                                  "corr": round(float(pair.corr().iloc[0, 1]), 3)}, "lags": {}}
    for lag, _ in lags:
        s = slope(ahead(m, lag), [lead, k, q, m.cc])
        if s:
            out["lags"][lag] = {"beta": round(s[1], 4), "t": round(s[2], 2), "p": float(2 * norm.sf(abs(s[2])))}
    return out


BASE = ["own", "kospi", "kosdaq"]


def walk_forward(m: pd.DataFrame, lead: pd.Series, k: pd.Series, q: pd.Series) -> dict:
    """Out-of-sample next-day direction with and without the leader's move."""
    f = pd.DataFrame({"own": m.cc, "kospi": k, "kosdaq": q, "lead": lead})
    out = {}
    for head, lag in HEADS.items():
        rows = f.assign(y=x.up_label(ahead(m, lag))).dropna()
        parts = []
        for past, test in x.quarters(rows, WF_START):
            if past.y.nunique() < 2:
                continue
            parts.append(pd.DataFrame({
                "y": test.y, "base": x.p_up(x.fit_clf(past, "y", BASE), test, BASE),
                "lead": x.p_up(x.fit_clf(past, "y", BASE + ["lead"]), test, BASE + ["lead"])}))
        if not parts:
            continue
        s = pd.concat(parts)
        gain, _, p = x.nw(((s.base - s.y) ** 2 - (s.lead - s.y) ** 2).to_numpy())
        out[head] = {"n": len(s), "start": str(s.index.min().date()), "up_rate": round(float(s.y.mean()), 4),
                     "hit_base": round(float(((s.base >= .5) == s.y).mean()), 4),
                     "hit": round(float(((s.lead >= .5) == s.y).mean()), 4),
                     "gain": round(gain, 6), "p": float(p)}
    return out


def next_up(m, lead, k, q, head) -> float | None:
    f = pd.DataFrame({"own": m.cc, "kospi": k, "kosdaq": q, "lead": lead})
    cols, today = BASE + ["lead"], f.iloc[[-1]]
    if today.isna().any().any():
        return None
    rows = f.assign(y=x.up_label(ahead(m, HEADS[head]))).dropna()
    return round(float(x.p_up(x.fit_clf(rows, "y", cols), today, cols)[0]), 4)


def pct(v) -> float | None:
    return round(float(np.expm1(v)) * 100, 2) if pd.notna(v) else None


def build(doc: dict, listed: dict, bars: dict, links: dict, rank: dict) -> dict:
    # The last session is one both indices have closed.
    sessions = pd.to_datetime(sorted(set(bars["KOSPI"]) & set(bars["KOSDAQ"])))
    if len(sessions) < MIN_DAYS:
        raise ValueError("index history is too short")
    m = {c: moves(b, sessions, index=c in ("KOSPI", "KOSDAQ")) for c, b in bars.items() if b}
    k, q = m["KOSPI"].cc, m["KOSDAQ"].cc
    leaders, groups = [], []
    for code in sorted(links, key=lambda c: (-len(links[c]), rank[c])):
        if code not in m:
            continue
        lead = m[code].cc
        members = {s: e for s, e in links[code].items() if s in m}
        by: dict = defaultdict(list)
        for s, e in members.items():
            by[group_of(e["industry"])].append(s)
        # Industries with a single supplier share one bucket; each stock keeps its own label.
        single = [g for g, codes in by.items() if len(codes) == 1]
        rest = [by.pop(g)[0] for g in single]
        entry = {"code": code, "name": listed[code]["name"], "rank": rank[code], "move_pct": pct(lead.iloc[-1]),
                 "suppliers": len(members), "kosdaq": sum(listed[s]["market"] == "KOSDAQ" for s in members), "groups": []}
        parts = [(("all", "전체 납품사"), list(members))] + sorted(by.items(), key=lambda g: (-len(g[1]), g[0]))
        if rest:
            parts.append((("rest", "그 외 업종"), rest))
        for (gid, label), codes in parts:
            basket = pd.concat([m[s] for s in codes]).groupby(level=0).mean()
            g = {"id": gid, "label": label, "count": len(codes), "move_pct": pct(basket.cc.iloc[-1])}
            if len(codes) >= MIN_GROUP and gid != "rest":
                g.update(link_stats(basket, lead, k, q, LAGS))
                if g.get("lags"):
                    g["walk_forward"] = walk_forward(basket, lead, k, q)
                    groups.append((g, basket, lead))
            if gid != "all":
                g["members"] = []
                for s in sorted(codes, key=lambda c: -listed[c]["cap"]):
                    e = members[s]
                    st = link_stats(m[s], lead, k, q, LAGS[:1] + LAGS[2:3])
                    g["members"].append({
                        "code": s, "name": listed[s]["name"], "label": group_of(e["industry"])[1], "market": listed[s]["market"],
                        "cap_eok": round(listed[s]["cap"]), "move_pct": pct(m[s].cc.iloc[-1]),
                        "same": st.get("same"), "next_t": ((st.get("lags") or {}).get("d1") or {}).get("t"),
                        "source": f"https://dart.fss.or.kr/dsaf001/main.do?rcpNo={e['receipt']}",
                        "source_date": e["date"], "by": e["by"]})
            entry["groups"].append(g)
        leaders.append(entry)

    lag_cut = bh([v["p"] for g, _, _ in groups for v in g["lags"].values()])
    wf_cut = bh([v["p"] for g, _, _ in groups for v in g["walk_forward"].values()])
    same_cut = bh([2 * norm.sf(abs(g["same"]["t"])) for g, _, _ in groups])
    passed = 0
    for g, basket, lead in groups:
        for v in g["lags"].values():
            v["confirmed"] = bool(v["p"] <= lag_cut)
            v["p"] = round(v["p"], 4)
        for v in g["walk_forward"].values():
            v["confirmed"] = bool(v["p"] <= wf_cut and v["gain"] > 0)
            v["p"] = round(v["p"], 4)
        g["same"]["confirmed"] = bool(2 * norm.sf(abs(g["same"]["t"])) <= same_cut and g["same"]["beta"] > 0)
        g["next"] = {}
        for head, lag in HEADS.items():
            ok = (g["lags"].get(lag, {}).get("confirmed") and g["lags"][lag]["beta"] > 0
                  and g["walk_forward"].get(head, {}).get("confirmed"))
            p = next_up(basket, lead, k, q, head) if ok else None
            if p is not None:
                g["next"][head] = p
                passed += 1
    tests = sum(len(g["lags"]) for g, _, _ in groups)
    return {
        "schema_version": SCHEMA, "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "as_of": str(sessions[-1].date()), "start": str(sessions[0].date()), "relations_as_of": doc.get("generated_at"),
        "index_move_pct": {"KOSPI": pct(k.iloc[-1]), "KOSDAQ": pct(q.iloc[-1])},
        "lags_ko": dict(LAGS),
        "summary": {"leaders": len(leaders), "suppliers": len({s for c in links for s in links[c] if s in m}),
                    "groups_tested": len(groups), "lag_tests": tests,
                    "lag_confirmed": sum(v["confirmed"] for g, _, _ in groups for v in g["lags"].values()),
                    "same_day_confirmed": sum(g["same"]["confirmed"] for g, _, _ in groups),
                    "forecasts_issued": passed},
        "leaders": leaders,
    }


def write(path: Path, doc: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as f:
        f.write(json.dumps(doc, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n")
    os.chmod(f.name, 0o644)
    os.replace(f.name, path)


def closed_end(now: pd.Timestamp) -> str:
    """Last calendar day whose KRX close (15:30 KST) is safely past."""
    kst = now.tz_convert("Asia/Seoul")
    return (kst if kst.strftime("%H:%M") >= "15:45" else kst - pd.Timedelta(days=1)).strftime("%Y%m%d")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--relations", type=Path, default=PUBLIC / "kfa_pecr/supply_v1.json")
    ap.add_argument("--out", type=Path, default=PUBLIC / "leader_suppliers_v1.json")
    args = ap.parse_args()
    doc = json.loads(args.relations.read_text(encoding="utf-8"))
    listed = fetch_listed()
    links, rank = relations(doc, listed)
    codes = sorted(set(links) | {s for v in links.values() for s in v})
    bars = fetch_prices(["KOSPI", "KOSDAQ", *codes], closed_end(pd.Timestamp.now(tz="UTC")))
    missing = [c for c in codes if not bars.get(c)]
    if not bars["KOSPI"] or not bars["KOSDAQ"] or len(missing) > 0.05 * len(codes):
        raise SystemExit(f"price history incomplete: {len(missing)} of {len(codes)} missing")
    out = build(doc, listed, bars, links, rank)
    out["prices_missing"] = missing
    write(args.out, out)
    print(json.dumps({"as_of": out["as_of"], **out["summary"], "missing": missing}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
