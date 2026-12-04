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
  japonica FAO has no short/medium-grain quote, so three more:
           USDA AMS Weekly National Rice Summary (AMS_1655.pdf, California
           medium white US No.1, $/cwt f.o.b. mill), KOSIS 산지쌀값
           (101/DT_1EI10122, 정곡 20kg, needs KOSIS_API_KEY) and MAFF
           相対取引価格 (全銘柄平均, 玄米 yen/60kg); won and yen turned into
           dollars at FRED's monthly average rate.

Writes
  scripts/rice/cache.json         Comtrade answers (committed; preview is rate-limited)
  scripts/rice/prices.csv         monthly USD/t (committed)
  scripts/rice/fpma.csv           FAO FPMA monthly USD/t (committed)
  scripts/rice/japonica.csv       japonica monthly USD/t, same columns (committed;
                                  AMS is weekly-only, so history builds up here)
  public/data/rice_v1.json
"""

import csv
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
JAPONICA_CSV = os.path.join(HERE, "japonica.csv")
AMS_PDF = "https://www.ams.usda.gov/mnreports/ams_1655.pdf"
MAFF = "https://www.maff.go.jp/j/seisan/keikaku/soukatu/"
FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={}&fq=Monthly&fam=avg"
CWT_PER_T = 22.0462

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
# Korea's rice TRQ (저율관세할당, 의무수입): since tariffication in 2015 rice
# outside the quota pays 513%; 408,700 t (brown-rice basis) a year comes in at
# 5%. From 2020 (WTO verification settled Nov 2019) 382,121 t of it is split
# by country, the rest (26,579 t) is open to anyone.
TRQ_TOTAL_T, TRQ_IN_PCT, TRQ_OUT_PCT = 408_700, 5, 513
TRQ_COUNTRY = {156: 157_195, 842: 132_304, 704: 55_112, 764: 28_494, 36: 9_016}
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
TIERS = [("fragrant", "향미 (고급)", "향미"), ("japonica", "자포니카 (단립·중립)", "자포니카"),
         ("premium", "일반 백미 상품 (싸라기 5% 이하)", "상품"),
         ("medium", "일반 백미 중품 (싸라기 25%)", "중품"), ("parboiled", "찐쌀 (파보일드)", "찐쌀"),
         ("glutinous", "찹쌀", "찹쌀"), ("broken", "싸라기 (쇄미)", "싸라기"), ("other", "기타", "기타")]
TIER_NOTE = {"japonica": ("미국만 수출가(본선인도)이고, 한국은 산지 정곡 값, 일본은 현미 상대거래가(도매)라 "
                          "수출가와 바로 견줄 수는 없습니다. 원·엔은 그달 평균 환율로 바꿨습니다.")}
# Shown on top; the rest sit in each tier's fold.
HEADLINE = ["태국 백미 5%", "베트남 백미 5%", "인도 백미 25%", "태국 홈말리 향미",
            "미국 캘리포니아 중립", "한국 산지 쌀 (정곡)"]
SERIES_KO = [
    ("medium grain", "california", "japonica", "미국 캘리포니아 중립"),
    ("정곡", "korea", "japonica", "한국 산지 쌀 (정곡)"),
    ("全銘柄", "japan", "japonica", "일본 상대거래 (현미, 전 품종 평균)"),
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


def _upsert(rows):
    """Add rows (month, key, ...) to japonica.csv; a new value wins its month."""
    new = pd.DataFrame(rows)
    if os.path.exists(JAPONICA_CSV):
        new = pd.concat([pd.read_csv(JAPONICA_CSV), new])
    new = new.drop_duplicates(["key", "month"], keep="last").sort_values(["key", "month"])
    new.to_csv(JAPONICA_CSV, index=False)
    return new


def _fx(series_id):
    """month -> local currency per USD, FRED monthly average."""
    body = _get(FRED.format(series_id), 60).decode()
    fx = pd.read_csv(io.StringIO(body))
    fx.columns = ["date", "v"]
    fx["v"] = pd.to_numeric(fx.v, errors="coerce")
    fx = fx.dropna()
    return dict(zip(fx.date.str[:7], fx.v))


def _rate(fx, month):
    """That month's rate, or the latest before it (FRED lags a month)."""
    past = [m for m in fx if m <= month]
    return fx[max(past)] if past else None


def _row(month, key, name, market, usd_t):
    return {"month": month, "key": key, "tier": "japonica", "label_ko": "", "name": name,
            "market": market, "usd_t": round(float(usd_t), 1)}


def fetch_california():
    """This week's California medium white (US No.1), $/cwt range midpoint -> $/t."""
    import subprocess  # noqa: PLC0415
    import tempfile  # noqa: PLC0415
    with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
        f.write(_get(AMS_PDF, 90))
        f.flush()
        text = subprocess.run(["pdftotext", "-layout", f.name, "-"], capture_output=True,
                              text=True, check=True).stdout
    week = re.search(r"Week of (\w{3}) (\d{1,2}), (\d{4})", text)
    line = next((ln for ln in text.splitlines() if ln.strip().startswith("Medium White")), "")
    # Columns: ARKANSAS, CALIFORNIA, LOUISIANA, TEXAS (current) then a year ago;
    # California is the only one quoted as a range.
    rng = re.search(r"(\d+\.\d+)\s*-\s*(\d+\.\d+)", line)
    if not (week and rng):
        raise ValueError("AMS rice summary: no California medium white")
    month = datetime.strptime(f"{week[1]} {week[3]}", "%b %Y").strftime("%Y-%m")
    cwt = (float(rng[1]) + float(rng[2])) / 2
    log(f"AMS California medium white {rng[0]} $/cwt ({month})")
    return [_row(month, "ams_ca_medium", "Rice (milled, medium grain, US No.1)", "California (USDA AMS)",
                 cwt * CWT_PER_T)]


def fetch_korea_price():
    """KOSIS 산지쌀값: 정곡 20kg, mean of the 5th/15th/25th quotes -> USD/t."""
    sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "macro_monitor")))
    from macro_monitor import kosis  # noqa: PLC0415
    rows = kosis.data("101", "DT_1EI10122", prd_se="M", start="2017", end="2100")
    d = pd.DataFrame([{"month": f"{r['PRD_DE'][:4]}-{r['PRD_DE'][4:6]}",
                       "krw": float(str(r["DT"]).replace(",", ""))}
                      for r in rows if str(r.get("ITM_NM", "")).startswith("금회가격")])
    d = d.groupby("month").krw.mean()
    fx = _fx("DEXKOUS")
    out = []
    for m, krw in d.items():
        rate = _rate(fx, m)
        if rate:
            out.append(_row(m, "kosis_jeonggok", "Rice (정곡 일반계, 산지 20kg)", "Korea (KOSIS 산지쌀값)",
                            krw * 50 / rate))     # 20 kg -> t: x 50
    log(f"KOSIS 산지쌀값 {len(out)} months, last {d.index[-1]} {d.iloc[-1]:,.0f}원/20kg")
    return out


def _maff_csv(text):
    """(month, yen per 60 kg) from one 相対取引価格 CSV, or None."""
    lines = list(csv.reader(io.StringIO(text)))
    if not lines or len(lines[0]) < 3:
        return None
    m = re.match(r"(\d+)年(\d+)月_価格", lines[0][2])
    if not m:
        return None
    for ln in lines[1:]:
        if any("全銘柄" in c for c in ln[:2]):
            try:
                yen = float(ln[2].replace(",", ""))
            except ValueError:
                return None
            return f"{2018 + int(m[1])}-{int(m[2]):02d}", yen
    return None


def fetch_japan():
    """MAFF 相対取引価格, 全銘柄平均 (玄米 yen/60kg) for every month on the page."""
    page = _get(MAFF + "aitaikakaku.html", 60).decode("utf-8", "replace")
    links = list(dict.fromkeys(re.findall(r'href="\./([^"]+\.csv)"', page)))
    got = {}
    for link in links:
        try:
            raw = _get(MAFF + link, 60)
        except (urllib.error.URLError, TimeoutError) as exc:
            log(f"maff {link}: {exc}")
            continue
        for enc in ("utf-8-sig", "cp932"):
            try:
                hit = _maff_csv(raw.decode(enc))
                break
            except UnicodeDecodeError:
                hit = None
        # In Sep/Oct both crops are quoted; the page lists the newer crop first.
        if hit and hit[0] not in got:
            got[hit[0]] = hit[1]
        time.sleep(1)
    fx = _fx("DEXJPUS")
    out = [_row(m, "maff_all", "Rice (全銘柄平均, 玄米 60kg)", "Japan (MAFF 相対取引価格)",
                yen / 60 * 1000 / _rate(fx, m)) for m, yen in sorted(got.items()) if _rate(fx, m)]
    log(f"MAFF 相対取引価格 {len(out)} months" + (f", last {max(got)} {got[max(got)]:,.0f}円/60kg" if got else ""))
    return out


def fetch_japonica():
    for fn in (fetch_california, fetch_korea_price, fetch_japan):
        try:
            rows = fn()
            if rows:
                _upsert(rows)
        except Exception as exc:  # noqa: BLE001
            log(f"{fn.__name__} unavailable ({exc}); keeping {JAPONICA_CSV}")


def quality_block(df, ref_label="태국 백미 5%"):
    """Latest price per series, grouped by tier, with the premium over Thai 5%."""
    if df is None or df.empty:
        return None
    # Re-derive the tier and label from FAO's own names, so a mapping fix
    # applies to the cached table too.
    df = df.copy()
    meta = df.apply(lambda r: _series_meta(str(r["name"]), str(r["market"])), axis=1)
    df["tier"], df["label_ko"] = [m[0] for m in meta], [m[1] for m in meta]
    fao = df[df.tier != "japonica"]
    out, last_all = [], (fao if len(fao) else df).month.max()
    ref = None
    r = df[df.label_ko == ref_label].set_index("month").usd_t
    if len(r):
        ref = float(r.iloc[-1])
    for tier, tier_ko, short_ko in TIERS:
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
            out.append({"tier": tier, "label_ko": tier_ko, "short_ko": short_ko, "note_ko": TIER_NOTE.get(tier),
                        "items": sorted(items, key=lambda x: -x["usd_t"])})
    return {"month": last_all, "tiers": out, "headline": HEADLINE,
            "source_ko": ("FAO GIEWS 식량가격 모니터 (FPMA) 국제 수출가 월평균, 자포니카는 USDA AMS·"
                          "통계청 산지쌀값·일본 농림수산성 상대거래가")}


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
    trq = [{"code": c, "name_ko": PARTNER_KO.get(c, c), "quota_t": q,
            "share_pct": round(q / TRQ_TOTAL_T * 100, 1), "import_t": by_partner.get(str(c), by_partner.get(c, 0)),
            } for c, q in TRQ_COUNTRY.items()]
    for r in trq:
        r["fill_pct"] = round(r["import_t"] / r["quota_t"] * 100) if r["quota_t"] else None
    return {"year": k["year"], "total_t": total, "forms": forms, "partners": partners[:8],
            "source_ko": f"UN Comtrade 한국 수입 {k['year']}년 (HS 1006, 순중량)",
            "trq": {"total_t": TRQ_TOTAL_T, "in_pct": TRQ_IN_PCT, "out_pct": TRQ_OUT_PCT,
                    "global_t": TRQ_TOTAL_T - sum(TRQ_COUNTRY.values()), "countries": trq,
                    "fill_pct": round(total / TRQ_TOTAL_T * 100),
                    "note_ko": ("WTO 쌀 관세화(2015) 뒤 매년 40만 8,700t을 5% 관세로 들여와야 하고, 2020년부터 "
                                "5개국에 나라별 물량이 정해져 있습니다(나머지 2만 6,579t은 어느 나라든). 물량은 현미 기준이고 "
                                "수입 실적은 통관 연도 순중량이라 채운 비율은 어림값입니다. 쿼터 밖은 관세 513%.")}}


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
        fetch_japonica()
        cache["forms"] = fetch_forms(cache)
        cache["korea"] = fetch_korea(cache)
        cache["fetched"] = date.today().isoformat()
        with open(CACHE, "w", encoding="utf-8") as f:
            json.dump(cache, f, indent=1, ensure_ascii=False, sort_keys=True)
            f.write("\n")
    prices = {k: s for k in GRADES if (s := price_summary(df, k)) if not df.empty}
    fq = pd.concat([pd.read_csv(f) for f in (FPMA_CSV, JAPONICA_CSV) if os.path.exists(f)]) \
        if os.path.exists(FPMA_CSV) or os.path.exists(JAPONICA_CSV) else None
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
