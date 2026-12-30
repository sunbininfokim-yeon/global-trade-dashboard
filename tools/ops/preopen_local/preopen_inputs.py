#!/usr/bin/env python3
"""Input gap fillers for preopen_local.py. Runs inside the frozen-runtime venv
with `New for anti/scripts/market_microstructure` as the working directory.

  krx  fill 15007 days missing from krx-month-paste out of this Mac's KRX
       collector (xlsx -> csv). Refused unless the same conversion reproduces
       the most recent days that both sides hold.
  us   build the US close pair when Yahoo has a hole. Refused unless Nasdaq /
       Cboe closes equal Yahoo's on nearby days and there is no dividend or
       split that would put the pair on two price bases.

Both print one JSON line saying what was filled; nothing is guessed.
"""
import csv
import io
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

NAMES = ["futures_buy", "futures_sell", "options_call_buy", "options_call_sell", "options_put_buy", "options_put_sell"]
CHECK_DAYS = 5
MIN_US_MATCHES = 3
ETFS = {"QQQ", "SPY", "SMH"}


def to_csv(rows, day):
    """One collector sheet (header + one day) as krx-month-paste CSV bytes."""
    rows = [list(r) for r in rows]
    if len(rows) != 2 or rows[1][0] != day.replace("-", "/"):
        raise ValueError(f"unexpected sheet for {day}: {len(rows)} rows, date {rows[1][0] if len(rows) > 1 else None}")
    if any(not isinstance(v, (int, float)) for v in rows[1][1:6]):
        raise ValueError(f"non-numeric value for {day}")
    if abs(sum(rows[1][1:5]) - rows[1][5]) > 3:
        raise ValueError(f"investor values do not add up to the total for {day}")
    rows[1][0] = day
    return b"\xef\xbb\xbf" + "\n".join(",".join(map(str, r)) for r in rows).encode() + b"\n"


def convert(folder, day):
    import openpyxl
    out = {}
    for name in NAMES:
        book = openpyxl.load_workbook(folder / day / f"{name}.xlsx", data_only=True)
        out[name] = to_csv(book.active.iter_rows(values_only=True), day)
    return out


def norm(data):
    return data.replace(b"\r\n", b"\n").strip()


def fill_krx(repo, local, source):
    from backfill_detailed_15007_history import missing_required_files
    from option_direction_model import calendar, window
    from research_direction_diagnostics import ReviewedCalendar

    repo, local = Path(repo), Path(local)
    have = lambda d: all((local / d / f"{n}.xlsx").is_file() for n in NAMES)
    days = window(ReviewedCalendar(calendar()), source, 60)
    gaps = [d for d in days if missing_required_files(repo / d)]
    todo = [d for d in gaps if have(d)]
    result = {"missing_in_repo": gaps, "filled": [], "checked": []}
    if not todo:
        return result
    both = [d for d in days if d not in gaps and have(d) and all((repo / d / f"{n}.csv").is_file() for n in NAMES)]
    for day in both[-CHECK_DAYS:]:
        for name, data in convert(local, day).items():
            if norm((repo / day / f"{name}.csv").read_bytes()) != norm(data):
                raise ValueError(f"collector and krx-month-paste differ on {day} {name}; gap not filled")
        result["checked"].append(day)
    if len(result["checked"]) < 3:
        raise ValueError("fewer than 3 common days to check the conversion; gap not filled")
    for day in todo:
        files = convert(local, day)
        (repo / day).mkdir(parents=True, exist_ok=True)
        for name, data in files.items():
            (repo / day / f"{name}.csv").write_bytes(data)
        result["filled"].append(day)
    return result


def get(url):
    request = Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
    with urlopen(request, timeout=20) as response:
        return response.read().decode()


def yahoo(symbol):
    chart = json.loads(get(f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol.replace('^', '%5E')}"
                           "?range=1mo&interval=1d&events=div,splits,capitalGains"))["chart"]["result"][0]
    tz = ZoneInfo("America/New_York")
    day = lambda t: datetime.fromtimestamp(t, tz).date().isoformat()
    closes = {day(t): c for t, c in zip(chart["timestamp"], chart["indicators"]["quote"][0]["close"]) if c is not None}
    events = [day(e["date"]) for group in (chart.get("events") or {}).values() for e in group.values()]
    return closes, events


def official(symbol, first, last):
    if symbol == "^VIX":
        text = get("https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv")
        return {datetime.strptime(r["DATE"], "%m/%d/%Y").date().isoformat(): float(r["CLOSE"])
                for r in csv.DictReader(io.StringIO(text))}
    kind = "etf" if symbol in ETFS else "stocks"
    rows = json.loads(get(f"https://api.nasdaq.com/api/quote/{symbol}/historical?assetclass={kind}"
                          f"&fromdate={first}&todate={last}&limit=30"))["data"]["tradesTable"]["rows"]
    return {datetime.strptime(r["date"], "%m/%d/%Y").date().isoformat(): float(r["close"].strip("$").replace(",", ""))
            for r in rows}


def us_pair(symbol, previous, day, closes, events, alt):
    """Unadjusted official closes for both sessions, or an error."""
    if any(e > previous for e in events):
        raise ValueError(f"{symbol}: dividend or split after {previous}; official closes are not comparable")
    common = sorted(set(closes) & set(alt))[-6:]
    wrong = [d for d in common if abs(closes[d] - alt[d]) > 0.011]
    if wrong or len(common) < MIN_US_MATCHES:
        raise ValueError(f"{symbol}: Yahoo and official closes agree on {len(common) - len(wrong)} of {len(common)} days")
    for d in (previous, day):
        if not alt.get(d, 0) > 0:
            raise ValueError(f"{symbol}: no official close for {d}")
    return [{"date": previous, "close": alt[previous]}, {"date": day, "close": alt[day]}]


def build_us(target):
    import exchange_calendars as xc
    from research_us_lag1_direction import SYMBOLS, previous_us_session

    cal = xc.get_calendar("XNYS", start="2018-01-01", end="2027-12-31")
    day, _, _ = previous_us_session(cal, target)
    previous = cal.previous_session(day).strftime("%Y-%m-%d")
    first = (datetime.fromisoformat(day) - timedelta(days=21)).date().isoformat()
    last = (datetime.fromisoformat(day) + timedelta(days=1)).date().isoformat()
    with ThreadPoolExecutor(14) as pool:
        y = dict(zip(SYMBOLS, pool.map(yahoo, SYMBOLS)))
        alt = dict(zip(SYMBOLS, pool.map(lambda s: official(s, first, last), SYMBOLS)))
    return {
        "source": "Nasdaq historical close (VIX: Cboe VIX_History); Yahoo daily bar was incomplete",
        "collected_at": datetime.now(timezone.utc).isoformat(), "provider_published_at": "unknown",
        "session_timezone": "America/New_York", "expected_US_source": day,
        "symbols": {s: us_pair(s, previous, day, y[s][0], y[s][1], alt[s]) for s in SYMBOLS},
        "window_policy": "unadjusted official closes; no ex-dividend or split after the first session; "
                         "matched Yahoo on nearby sessions",
    }


if __name__ == "__main__":
    sys.path.insert(0, os.getcwd())
    if sys.argv[1] == "krx":
        print(json.dumps(fill_krx(*sys.argv[2:5])))
    elif sys.argv[1] == "us":
        doc = build_us(sys.argv[2])
        Path(sys.argv[3]).write_text(json.dumps(doc, indent=1))
        print(json.dumps({"us_source": doc["expected_US_source"], "symbols": len(doc["symbols"])}))
    else:
        raise SystemExit("usage: krx REPO LOCAL SOURCE | us TARGET OUT")
