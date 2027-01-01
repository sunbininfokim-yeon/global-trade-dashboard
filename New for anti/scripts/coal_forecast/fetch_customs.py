"""Coal customs history from UN Comtrade, slowly. Run once by .github/workflows/coal_customs_history.yml.

About 32 requests, one at a time, 10 seconds apart:
  A  coal by origin into Korea, Japan, China, India and Türkiye (HS 270112, 270119), 2010-01..2024-08
     (later months are already in shipping_capacity/generated/bulk_monthly_raw.csv.gz)
  B  total coal trade (HS 2701, partner World) of the main exporters and those buyers, 2010-01 onward
On 429 or 503 it rests 60 seconds and tries once more; refused again, it stops and keeps what it has.
"""
from __future__ import annotations

import csv
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

URL = "https://comtradeapi.un.org/data/v1/get/C/M/HS"
PAUSE, REST = 10.0, 60.0
BUYERS = "410,392,156,699,792"
TRADERS = BUYERS + ",36,360,710,170,842,124,643"
FIELDS = ["period", "hs", "reporter", "partner", "flow", "net_wgt_kg", "value_usd"]
MIN_KG, MIN_USD = 500_000, 200_000


class Refused(Exception):
    pass


def months(first: str, last: str) -> list[str]:
    a, b = (int(x[:4]) * 12 + int(x[4:]) - 1 for x in (first, last))
    return [f"{i // 12}{i % 12 + 1:02d}" for i in range(a, b + 1)]


def plan(last: str) -> list[dict[str, str]]:
    jobs = []
    for first, end, q in (("201001", "202408", {"cmdCode": "270112,270119", "flowCode": "M", "reporterCode": BUYERS}),
                          ("201001", last, {"cmdCode": "2701", "flowCode": "X,M", "reporterCode": TRADERS, "partnerCode": "0"})):
        m = months(first, end)
        jobs += [dict(q, period=",".join(m[i:i + 12])) for i in range(0, len(m), 12)]
    return jobs


def request(params: dict[str, str], key: str, opener=urllib.request.urlopen) -> list[dict]:
    q = dict(params, partner2Code="0", customsCode="C00", motCode="0", includeDesc="false")
    req = urllib.request.Request(URL + "?" + urllib.parse.urlencode(q), headers={
        "Ocp-Apim-Subscription-Key": key, "User-Agent": "global-trade-dashboard/1.0", "Accept": "application/json"})
    with opener(req, timeout=180) as r:
        body = json.load(r)
    if not isinstance(body, dict) or body.get("error") or not isinstance(body.get("data"), list) or body.get("mayBeTruncated"):
        raise RuntimeError("unusable Comtrade answer")
    return body["data"]


def ask(params, key, sleep=time.sleep, opener=urllib.request.urlopen):
    for attempt in (0, 1):
        try:
            return request(params, key, opener)
        except urllib.error.HTTPError as exc:
            if exc.code not in (429, 503):
                raise
            if attempt:
                raise Refused(f"http_{exc.code}") from None
            sleep(REST)


def number(x) -> float:
    try:
        return float(x or 0)
    except (TypeError, ValueError):
        return 0.0


def tidy(data: list[dict]) -> list[dict]:
    rows = []
    for r in data:
        kg = number(r.get("netWgt")) or (number(r.get("qty")) if r.get("qtyUnitCode") == 8 else 0.0)
        usd = number(r.get("primaryValue"))
        if kg >= MIN_KG or (not kg and usd >= MIN_USD):
            rows.append(dict(zip(FIELDS, (str(r.get("period")), str(r.get("cmdCode")), str(r.get("reporterCode")),
                                          str(r.get("partnerCode")), r.get("flowCode"), round(kg), round(usd)))))
    return rows


def collect(jobs, key, out: Path, sleep=time.sleep, opener=urllib.request.urlopen) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    rows, done, stopped = [], 0, None
    for i, job in enumerate(jobs):
        if i:
            sleep(PAUSE)
        try:
            data = ask(job, key, sleep, opener)
        except (Refused, RuntimeError, urllib.error.URLError, TimeoutError) as exc:
            stopped = str(exc) if isinstance(exc, (Refused, RuntimeError)) else type(exc).__name__
            break
        rows += tidy(data)
        done += 1
        print(f"{i + 1}/{len(jobs)} {job['cmdCode']} {job['period'][:6]}..: {len(data)} rows", file=sys.stderr, flush=True)
        with open(out / "coal_customs_history.csv", "w", newline="") as f:      # saved after every answer
            w = csv.DictWriter(f, FIELDS)
            w.writeheader()
            w.writerows(rows)
    meta = {"source": "UN Comtrade monthly HS", "requests_planned": len(jobs), "requests_answered": done,
            "rows": len(rows), "stopped": stopped, "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    (out / "meta.json").write_text(json.dumps(meta, indent=1))
    return meta


if __name__ == "__main__":
    key = os.environ.get("COMTRADE_API_KEY")
    if not key:
        sys.exit("COMTRADE_API_KEY missing")
    meta = collect(plan(sys.argv[2]), key, Path(sys.argv[1]))
    print(json.dumps(meta))
    sys.exit(1 if meta["stopped"] else 0)
