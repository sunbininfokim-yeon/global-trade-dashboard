"""Rice by kind: export prices by grade, world exports by form, Korea's imports.

Usage: python3 scripts/rice/build.py          # fetch (Actions), write
       python3 scripts/rice/build.py apply    # rebuild from the cached files

The world balance card (grain_balance) treats rice as one number. Traders
do not: Thai 5% white, 25% and A.1 broken, Vietnamese 5%, paddy and brown
rice are separate markets with their own buyers. This builds the rice
view's second card from three free sources:

  prices   World Bank Pink Sheet monthly (USD/t, f.o.b. Bangkok / Viet Nam):
           Thai 5%, Thai 25%, Thai A.1 super (broken), Vietnamese 5%.
  forms    UN Comtrade (public preview, annual): each big exporter's own
           report of exports to the world by HS 6-digit form --
           100610 paddy, 100620 husked (brown), 100630 milled, 100640 broken.
  korea    UN Comtrade: Korea's imports by the same forms and by supplier.
  quality  FAO GIEWS FPMA international export quotations (monthly, USD/t):
           every rice series FAO tracks -- Thai Hom Mali, Pakistani basmati,
           parboiled, glutinous, A.1 broken, 100% B, 5%/25% white from
           Thailand, Viet Nam, India, Pakistan, the US and Uruguay -- grouped
           by quality tier.

Writes
  scripts/rice/cache.json         Comtrade answers (committed; preview is rate-limited)
  scripts/rice/prices.csv         monthly USD/t (committed)
  scripts/rice/fpma.csv           FAO FPMA monthly USD/t (committed)
  public/data/rice_v1.json
"""

import io
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timezone

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.normpath(os.path.join(HERE, "..", "..", "public", "data"))
OUT = os.path.join(DATA, "rice_v1.json")
CACHE = os.path.join(HERE, "cache.json")
PRICES = os.path.join(HERE, "prices.csv")
FPMA_CSV = os.path.join(HERE, "fpma.csv")
FPMA = "https://fpma.fao.org/giews/v4/price_module/api/v1/"

PAGE = "https://www.worldbank.org/en/research/commodity-markets"
FALLBACK = ("https://thedocs.worldbank.org/en/doc/74e8be41ceb20fa0da750cda2f6b9e4e-"
            "0050012026/related/CMO-Historical-Data-Monthly.xlsx")
UA = {"User-Agent": "Mozilla/5.0 (compatible; rice-kinds/1.0)"}
COMTRADE = "https://comtradeapi.un.org/public/v1/preview/C/A/HS"
PAUSE_S = 6

# Pink Sheet column (leading words, case-insensitive) -> key, label.
GRADES = {
    "thai5": ("Rice, Thai 5", "태국 백미 5% (일반 인디카)"),
    "thai25": ("Rice, Thai 25", "태국 백미 25%"),
    "thai_a1": ("Rice, Thai A.1", "태국 A.1 쇄미 (싸라기)"),
    "viet5": ("Rice, Viet", "베트남 백미 5%"),
}
FORMS = {
    "100610": "벼 (도정 전)",
    "100620": "현미",
    "100630": "백미 (도정미)",
    "100640": "쇄미 (싸라기)",
}
# Exporters asked for their own reports (Comtrade reporter codes).
EXPORTERS = {
    699: "인도", 764: "태국", 704: "베트남", 586: "파키스탄", 842: "미국",
    156: "중국", 104: "미얀마", 116: "캄보디아", 858: "우루과이", 76: "브라질",
    380: "이탈리아", 600: "파라과이", 328: "가이아나", 32: "아르헨티나",
    36: "호주", 392: "일본", 418: "라오스", 50: "방글라데시",
}
PARTNER_KO = {**EXPORTERS, 410: "한국", 0: "세계"}
KOREA = 410
MIN_SHARE = 1.0


def log(msg):
    print(f"[rice] {msg}", flush=True)


def _get(url, timeout=120, headers=UA):
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


# ---------------------------------------------------------------- prices
def workbook_url():
    try:
        html = _get(PAGE, 60).decode("utf-8", "replace")
        m = re.search(r'https://thedocs\.worldbank\.org/[^"\']*CMO-Historical-Data-Monthly\.xlsx', html)
        if m:
            return m.group(0)
    except Exception as exc:  # noqa: BLE001
        log(f"commodity-markets page unavailable ({exc}); using the last known URL")
    return FALLBACK


def fetch_prices():
    url = workbook_url()
    log(f"workbook {url}")
    raw = pd.read_excel(io.BytesIO(_get(url)), sheet_name="Monthly Prices", header=None)
    head = None
    for i in range(min(15, len(raw))):
        if any(str(v).strip().lower().startswith("rice") for v in raw.iloc[i].tolist()):
            head = i
            break
    if head is None:
        raise RuntimeError("no Rice column in Monthly Prices")
    names = [str(v).strip() for v in raw.iloc[head].tolist()]
    cols = {}
    for key, (word, _) in GRADES.items():
        hit = [j for j, n in enumerate(names) if n.lower().startswith(word.lower())]
        if hit:
            cols[key] = hit[0]
        else:
            log(f"{key}: no column starting with {word!r}")
    rows = []
    for i in range(head + 1, len(raw)):
        m = re.fullmatch(r"(\d{4})M(\d{2})", str(raw.iat[i, 0]).strip())
        if not m:
            continue
        rec = {"month": f"{m.group(1)}-{m.group(2)}"}
        for key, j in cols.items():
            rec[key] = pd.to_numeric(raw.iat[i, j], errors="coerce")
        rows.append(rec)
    df = pd.DataFrame(rows).dropna(how="all", subset=list(cols))
    log(f"{len(df)} months {df.month.min()}..{df.month.max()}; "
        + ", ".join(f"{k}={names[j]!r}" for k, j in cols.items()))
    return df


def price_summary(df, key):
    if key not in df:
        return None
    s = df[["month", key]].dropna().set_index("month")[key]
    if len(s) < 25:
        return None
    last = float(s.iloc[-1])

    def chg(back):
        base = float(s.iloc[-1 - back]) if len(s) > back else None
        return round((last / base - 1) * 100, 1) if base else None

    five = s.iloc[-61:-1]
    return {"label_ko": GRADES[key][1], "month": s.index[-1], "usd_t": round(last, 1),
            "mom_pct": chg(1), "yoy_pct": chg(12),
            "avg_5y_usd_t": round(float(five.mean()), 1),
            "vs_5y_pct": round((last / float(five.mean()) - 1) * 100, 1),
            "series": [{"month": m, "usd_t": round(float(v), 1)} for m, v in s.iloc[-36:].items()]}


def spreads(df):
    """Grade gaps traders watch: broken vs whole (feed/brewing demand),
    Thai vs Vietnamese 5% (who undercuts whom)."""
    out = {}
    for key, a, b, label in (("broken_discount", "thai_a1", "thai5", "쇄미가 백미 5%보다 싼 폭"),
                             ("thai_vs_viet", "thai5", "viet5", "태국 5%가 베트남 5%보다 비싼 폭")):
        if a in df and b in df:
            s = df[["month", a, b]].dropna()
            if len(s) >= 13:
                gap = s[a] - s[b] if key == "thai_vs_viet" else s[b] - s[a]
                out[key] = {"label_ko": label, "month": s.month.iloc[-1],
                            "usd_t": round(float(gap.iloc[-1]), 1),
                            "avg_5y_usd_t": round(float(gap.iloc[-61:-1].mean()), 1)}
    return out


# ---------------------------------------------------------------- quality (FAO FPMA)
# (tier key, tier label, order) and, per FAO series, (tier, Korean label).
# Matched on FAO's commodity name and market; a series FAO adds later is
# kept under "기타" rather than dropped.
TIERS = [("fragrant", "향미 (고급)"), ("premium", "일반 백미 상품 (싸라기 5% 이하)"),
         ("medium", "일반 백미 중품 (싸라기 25%)"), ("parboiled", "찐쌀 (파보일드)"),
         ("glutinous", "찹쌀"), ("broken", "싸라기 (쇄미)"), ("other", "기타")]
SERIES_KO = [
    ("fragrant 100%", "thailand", "fragrant", "태국 홈말리 향미"),
    ("basmati", "pakistan", "fragrant", "파키스탄 바스마티 (슈퍼커넬)"),
    ("basmati", "india", "fragrant", "인도 바스마티"),
    # "25% broken" first: it contains "5% broken".
    ("25% broken", "thailand", "medium", "태국 백미 25%"),
    ("25% broken", "viet", "medium", "베트남 백미 25%"),
    ("25% broken", "india", "medium", "인도 백미 25%"),
    ("25% broken", "pakistan", "medium", "파키스탄 백미 25%"),
    ("100% b", "thailand", "premium", "태국 백미 100% B"),
    ("5% broken", "thailand", "premium", "태국 백미 5%"),
    ("5% broken", "viet", "premium", "베트남 백미 5%"),
    ("5% broken", "india", "premium", "인도 백미 5%"),
    ("5% broken", "pakistan", "premium", "파키스탄 백미 5%"),
    ("5% broken", "uruguay", "premium", "우루과이 장립 5%"),
    ("no. 2, 4% long grain", "united states", "premium", "미국 장립 No.2 4%"),
    ("parboiled", "thailand", "parboiled", "태국 찐쌀 100%"),
    ("parboiled", "india", "parboiled", "인도 찐쌀"),
    ("glutinous", "thailand", "glutinous", "태국 찹쌀 10%"),
    ("a1 super", "thailand", "broken", "태국 A.1 슈퍼 싸라기"),
]


def _series_meta(name, market):
    n, m = name.lower(), market.lower()
    for word, place, tier, ko in SERIES_KO:
        if word in n and place in m:
            return tier, ko
    return "other", f"{market} {name}"


def fetch_fpma():
    """Long table month, key, tier, label_ko, usd_t for every FAO rice series."""
    body = json.loads(_get(FPMA + "FpmaSerieInternational/", 90))
    rows = []
    for s in body.get("results") or []:
        name = s.get("commodity_name") or ""
        if not name.lower().startswith("rice"):
            continue
        tier, ko = _series_meta(name, s.get("market_name") or "")
        try:
            pts = json.loads(_get(FPMA + f"FpmaSeriePrice/{s['uuid']}/", 90)).get("datapoints") or []
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            log(f"fpma {name} / {s.get('market_name')}: {exc}")
            continue
        for p in pts:
            if p.get("periodicity") != "monthly" or p.get("price_value_dollar") is None:
                continue
            rows.append({"month": str(p["date"])[:7], "key": s["uuid"], "tier": tier, "label_ko": ko,
                         "name": name, "market": s.get("market_name"),
                         "usd_t": round(float(p["price_value_dollar"]), 1)})
        time.sleep(1)
    df = pd.DataFrame(rows).drop_duplicates(["key", "month"]).sort_values(["key", "month"])
    log(f"fpma: {df.key.nunique()} rice series, last {df.month.max()}")
    return df


def quality_block(df, ref_label="태국 백미 5%"):
    """Latest price per series, grouped by tier, with the premium over Thai 5%."""
    if df is None or df.empty:
        return None
    # Re-derive the tier and label from FAO's own names, so a mapping fix
    # applies to the cached table too.
    df = df.copy()
    meta = df.apply(lambda r: _series_meta(str(r["name"]), str(r["market"])), axis=1)
    df["tier"], df["label_ko"] = [m[0] for m in meta], [m[1] for m in meta]
    out, last_all = [], df.month.max()
    ref = None
    r = df[df.label_ko == ref_label].set_index("month").usd_t
    if len(r):
        ref = float(r.iloc[-1])
    for tier, tier_ko in TIERS:
        items = []
        for key, g in df[df.tier == tier].groupby("key"):
            s = g.set_index("month").usd_t.sort_index()
            if s.empty or s.index[-1] < f"{int(last_all[:4]) - 1}{last_all[4:]}":
                continue           # stopped more than a year ago
            last = float(s.iloc[-1])

            def chg(back):
                return round((last / float(s.iloc[-1 - back]) - 1) * 100, 1) if len(s) > back else None

            five = s.iloc[-61:-1]
            items.append({"label_ko": g.label_ko.iloc[0], "source_name": f"{g.market.iloc[0]} · {g.name.iloc[0]}",
                          "month": s.index[-1], "usd_t": round(last), "mom_pct": chg(1), "yoy_pct": chg(12),
                          "vs_5y_pct": round((last / float(five.mean()) - 1) * 100, 1) if len(five) >= 24 else None,
                          "vs_thai5_usd": round(last - ref) if ref else None,
                          "series": [{"month": m, "usd_t": round(float(v))} for m, v in s.iloc[-24:].items()]})
        if items:
            out.append({"tier": tier, "label_ko": tier_ko, "items": sorted(items, key=lambda x: -x["usd_t"])})
    return {"month": last_all, "tiers": out,
            "source_ko": "FAO GIEWS 식량가격 모니터 (FPMA) 국제 수출가, 월평균 USD/t 본선인도",
            "note_ko": "자포니카(단립·중립)는 FAO 국제 시세가 없어 빠졌습니다."}


# ---------------------------------------------------------------- Comtrade
def comtrade(period, reporter, flow, partner=None):
    params = dict(reporterCode=str(reporter), period=str(period), cmdCode=",".join(FORMS),
                  flowCode=flow, partner2Code="0", customsCode="C00", motCode="0")
    if partner is not None:
        params["partnerCode"] = str(partner)
    url = COMTRADE + "?" + urllib.parse.urlencode(params)
    for attempt in range(4):
        try:
            body = json.loads(_get(url, 60, {"Accept": "application/json",
                                              "User-Agent": "global-trade-dashboard"}))
            time.sleep(PAUSE_S)
            return body.get("data") or []
        except urllib.error.HTTPError as e:
            if e.code != 429 or attempt == 3:
                raise
            time.sleep(20 * (attempt + 1))
    return []


def fetch_forms(cache, today=None):
    """{reporter: {"year": Y, "kt": {hs6: kt}}} -- each exporter's newest year."""
    today = today or date.today()
    out = dict(cache.get("forms") or {})
    for code in EXPORTERS:
        have = out.get(str(code))
        for year in range(today.year - 1, today.year - 4, -1):
            if have and have["year"] >= year:
                break
            try:
                rows = comtrade(year, code, "X", partner=0)
            except (urllib.error.URLError, TimeoutError, ValueError) as exc:
                log(f"forms {code} {year}: {exc}")
                continue
            kt = {}
            for r in rows:
                if r.get("cmdCode") in FORMS and (r.get("netWgt") or 0) > 0:
                    kt[r["cmdCode"]] = round(kt.get(r["cmdCode"], 0) + r["netWgt"] / 1e6, 1)
            if kt:
                out[str(code)] = {"year": year, "kt": kt}
                log(f"forms {EXPORTERS[code]} {year}: " + ", ".join(f"{k} {v:,.0f}kt" for k, v in kt.items()))
                break
    return out


def fetch_korea(cache, today=None):
    """{"year": Y, "rows": {hs6: {partner: t}}} for Korea's newest year."""
    today = today or date.today()
    have = cache.get("korea")
    for year in range(today.year - 1, today.year - 4, -1):
        if have and have["year"] >= year:
            return have
        try:
            rows = comtrade(year, KOREA, "M")
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            log(f"korea {year}: {exc}")
            continue
        per = {}
        for r in rows:
            p = int(r.get("partnerCode") or 0)
            kg = r.get("netWgt") or 0
            if r.get("cmdCode") in FORMS and p != 0 and kg:
                per.setdefault(r["cmdCode"], {})
                per[r["cmdCode"]][str(p)] = round(per[r["cmdCode"]].get(str(p), 0) + kg / 1000)
        if per:
            log(f"korea {year}: " + ", ".join(f"{k} {sum(v.values()):,.0f}t" for k, v in per.items()))
            return {"year": year, "rows": per}
    return have


def forms_block(forms):
    if not forms:
        return None
    total = {hs: sum(v["kt"].get(hs, 0) for v in forms.values()) for hs in FORMS}
    years = sorted({v["year"] for v in forms.values()})
    out = []
    for hs, label in FORMS.items():
        if not total[hs]:
            continue
        ex = sorted(((int(c), v["kt"].get(hs, 0), v["year"]) for c, v in forms.items() if v["kt"].get(hs)),
                    key=lambda x: -x[1])
        out.append({"hs": hs, "label_ko": label, "kt": round(total[hs]),
                    "share_of_trade_pct": round(total[hs] / sum(total.values()) * 100, 1),
                    "exporters": [{"code": c, "name_ko": EXPORTERS.get(c, str(c)), "kt": round(k),
                                   "share_pct": round(k / total[hs] * 100, 1), "year": y}
                                  for c, k, y in ex[:5]]})
    return {"years": years, "forms": out,
            "note_ko": "주요 수출국 18곳이 스스로 신고한 수출량(톤) 합계. 나라마다 최신 신고 연도가 다를 수 있습니다."}


def korea_block(k):
    if not k:
        return None
    rows = k["rows"]
    total = sum(sum(v.values()) for v in rows.values()) or 1
    forms = []
    for hs, label in FORMS.items():
        r = rows.get(hs)
        t = sum((r or {}).values())
        if not t:
            continue
        ps = sorted(r.items(), key=lambda x: -x[1])
        forms.append({"hs": hs, "label_ko": label, "t": t, "share_pct": round(t / total * 100, 1),
                      "partners": [{"code": int(p), "name_ko": PARTNER_KO.get(int(p), p),
                                    "t": v, "share_pct": round(v / t * 100, 1)}
                                   for p, v in ps if v / t * 100 >= MIN_SHARE][:6]})
    by_partner = {}
    for r in rows.values():
        for p, v in r.items():
            by_partner[p] = by_partner.get(p, 0) + v
    partners = [{"code": int(p), "name_ko": PARTNER_KO.get(int(p), p), "t": v,
                 "share_pct": round(v / total * 100, 1)}
                for p, v in sorted(by_partner.items(), key=lambda x: -x[1]) if v / total * 100 >= MIN_SHARE]
    return {"year": k["year"], "total_t": total, "forms": forms, "partners": partners[:8],
            "source_ko": f"UN Comtrade 한국 수입 {k['year']}년 (HS 1006, 순중량)"}


# ---------------------------------------------------------------- main
def main(argv):
    offline = argv[:1] == ["apply"]
    cache = {}
    if os.path.exists(CACHE):
        with open(CACHE, encoding="utf-8") as f:
            cache = json.load(f)
    if offline:
        df = pd.read_csv(PRICES) if os.path.exists(PRICES) else pd.DataFrame()
    else:
        try:
            df = fetch_prices()
            df.to_csv(PRICES, index=False)
        except Exception as exc:  # noqa: BLE001
            log(f"Pink Sheet unavailable ({exc}); using {PRICES}")
            df = pd.read_csv(PRICES) if os.path.exists(PRICES) else pd.DataFrame()
        try:
            fpma = fetch_fpma()
            if not fpma.empty:
                fpma.to_csv(FPMA_CSV, index=False)
        except Exception as exc:  # noqa: BLE001
            log(f"FAO FPMA unavailable ({exc}); using {FPMA_CSV}")
        cache["forms"] = fetch_forms(cache)
        cache["korea"] = fetch_korea(cache)
        cache["fetched"] = date.today().isoformat()
        with open(CACHE, "w", encoding="utf-8") as f:
            json.dump(cache, f, indent=1, ensure_ascii=False, sort_keys=True)
            f.write("\n")
    prices = {k: s for k in GRADES if (s := price_summary(df, k)) if not df.empty}
    fq = pd.read_csv(FPMA_CSV) if os.path.exists(FPMA_CSV) else None
    payload = {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "prices": prices,
        "spreads": spreads(df) if not df.empty else {},
        "price_source_ko": "세계은행 Pink Sheet 월간 (USD/t, 방콕·베트남 본선인도)",
        "quality": quality_block(fq),
        "forms": forms_block(cache.get("forms")),
        "korea": korea_block(cache.get("korea")),
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1, ensure_ascii=False)
        f.write("\n")
    log(f"-> {OUT}: {len(prices)} grades, "
        f"{len((payload['forms'] or {}).get('forms', []))} forms, korea {(payload['korea'] or {}).get('year')}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
