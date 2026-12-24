#!/usr/bin/env python3
"""Print format, licence and description of Korean public pipeline datasets.

Public catalogue pages only, plain GETs, nothing written. Runs on Actions
because Claude Code sessions cannot reach these hosts.
"""
import html
import re
import urllib.request

PAGES = [f"https://www.data.go.kr/data/{i}/fileData.do?format=md" for i in (3047530, 15118322, 15103658, 15042171, 15001493)] + [
    "https://www.motir.go.kr/kor/article/ATCL3f49a5a8c/172059/view", "https://www.kogas.or.kr/site/koGas/1060103010000", "https://www.dopco.co.kr/company/business-overview",
    "https://www.data.go.kr/tcs/dss/selectDataSetList.do?dType=FILE&keyword=%EC%86%A1%EC%9C%A0%EA%B4%80",
    "https://www.data.go.kr/tcs/dss/selectDataSetList.do?keyword=%EA%B0%80%EC%8A%A4%EB%B0%B0%EA%B4%80",
    "https://www.data.go.kr/tcs/dss/selectDataSetList.do?keyword=%EA%B3%B5%EA%B8%89%EA%B4%80%EB%A6%AC%EC%86%8C",
]
for url in PAGES:
    print("\n=====", url, flush=True)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "global-trade-dashboard/1.0 (feasibility probe)"})
        with urllib.request.urlopen(req, timeout=25) as r:
            t = r.read(1_500_000).decode("utf-8", "replace")
            print(r.status, len(t))
    except Exception as e:  # noqa: BLE001
        print("ERR", e)
        continue
    t = re.sub(r"(?is)<(script|style).*?</\1>", " ", t)
    t = html.unescape(re.sub(r"<[^>]+>", "\n", t))
    lines = [x for x in (re.sub(r"\s+", " ", x).strip() for x in t.split("\n")) if len(x) > 1]
    keys = re.compile(r"이용허락|확장자|매체유형|제공형태|수정일|갱신|설명|좌표|경도|위도|노선|배관|송유관|관리소|km|㎞|용량|직경|관경|저작|출처|공공누리|CSV|SHP|XLSX|PNG|JPG")
    seen = set()
    for i, x in enumerate(lines):
        if keys.search(x) and x not in seen:
            seen.add(x)
            nxt = lines[i + 1] if i + 1 < len(lines) and len(x) < 14 else ""
            print("  ", (x + (" => " + nxt if nxt else ""))[:420])
        if len(seen) > 70:
            break
