#!/usr/bin/env python3
"""GDELT 기사 목록(GAL)에서 미국 정치 논객 기사 제목과 링크를 모은다.

GDELT 공개 파일은 상업 여부와 관계없이 쓸 수 있고 출처·링크 표시가 조건이다. 본문, 설명, 사진은 저장하지 않는다.
파일은 1분 단위이며 기사가 없는 분은 404 다. DOC API 는 GitHub 러너에서 429 로 막혀 쓰지 않는다.
"""

import argparse
import gzip
import html
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
CONFIG = ROOT / "config/usa_influencer_news.json"
SCHEMA = "usa_influencer_news_v1"
OUTPUT = ROOT.parents[1] / f"public/data/{SCHEMA}.json"
FILES = "https://storage.googleapis.com/data.gdeltproject.org/gdeltv3/gal/{:%Y%m%d%H%M}00.gal.json.gz"
WINDOW_DAYS = 30
MAX_BACKFILL = timedelta(days=7)
LAG = timedelta(minutes=30)
OVERLAP = timedelta(hours=1)
MAX_ITEMS = 600
WORKERS = 24


def words(names):
    return re.compile(r"(?<![\w-])(?:" + "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True)) + r")(?![\w-])", re.I)


class Matcher:
    """온전한 이름은 그대로, 성만 있는 제목은 미국 정치 맥락이 함께 있을 때만 받는다."""

    def __init__(self, config):
        self.voices = [(camp, name, words([name]), words(short) if short else None)
                       for camp, rows in config["camps"].items() for name, short in rows.items()]
        self.context = words(config["context"])
        tokens = {t for _, rows in config["camps"].items() for name, short in rows.items() for t in [name, *short]}
        self.tokens = [t.lower().encode() for t in tokens]
        self.publishers = config["publishers"]

    def quick(self, line):
        """JSON 을 풀기 전에 이름이 없는 줄을 거른다. 하루 30만 줄이라 정규식보다 단순 검색이 훨씬 빠르다."""
        line = line.lower()
        return any(token in line for token in self.tokens)

    def publisher(self, domain):
        parts = domain.lower().split(".")
        return next((self.publishers[".".join(parts[i:])] for i in range(len(parts) - 1)
                     if ".".join(parts[i:]) in self.publishers), None)

    def match(self, title):
        context = bool(self.context.search(title))
        return [(camp, name) for camp, name, full, short in self.voices
                if full.search(title) or (short and context and short.search(title))]


def article(row, matcher, now):
    url, title = str(row.get("url") or ""), " ".join(html.unescape(str(row.get("title") or "")).split())
    parts = urlsplit(url)
    if row.get("lang") != "en" or parts.scheme not in {"http", "https"} or not parts.hostname or not title:
        return None
    publisher = matcher.publisher(parts.hostname)
    hits = matcher.match(title) if publisher else []
    if not hits:
        return None
    try:
        published = datetime.fromisoformat(str(row.get("date")).replace("Z", "+00:00")).astimezone(timezone.utc)
    except ValueError:
        return None
    if not now - timedelta(days=WINDOW_DAYS) <= published <= now + timedelta(hours=1):
        return None
    title = re.sub(rf"\s+[-–—|]\s+{re.escape(publisher)}$", "", title, flags=re.I)
    title = title if len(title) <= 220 else title[:219].rstrip() + "…"
    return {"id": sha256(f"{publisher}|{title.casefold()}".encode()).hexdigest()[:16], "title": title, "url": url,
            "publisher": publisher, "published_at": published.replace(microsecond=0).isoformat(),
            "camps": sorted({camp for camp, _ in hits}), "voices": [name for _, name in hits]}


def fetch(minute, attempts=3):
    """파일 내용. 없는 분은 None, 받지 못한 분은 예외."""
    for attempt in range(attempts):
        try:
            request = Request(FILES.format(minute), headers={"User-Agent": "GlobalTradeDashboard/1.0"})
            with urlopen(request, timeout=30) as response:
                data = response.read()
            return gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data
        except HTTPError as error:
            if error.code == 404:
                return None
            if attempt == attempts - 1:
                raise
        except OSError:
            if attempt == attempts - 1:
                raise
        time.sleep(2 ** attempt)


def scan(minute, matcher, now, reader):
    try:
        data = reader(minute)
        if data is None:
            return minute, "missing", 0, []
        lines = [line for line in data.splitlines() if line.strip()]
        rows = [article(json.loads(line), matcher, now) for line in lines if matcher.quick(line)]
        return minute, "ok", len(lines), [row for row in rows if row]
    except Exception as error:  # 한 분이 깨져도 나머지는 살리고, 그 분부터 다음 실행에서 다시 읽는다.
        return minute, f"failed: {type(error).__name__}", 0, []


def refresh(config, previous, now, *, reader=fetch, days=None):
    matcher = Matcher(config)
    end = (now - LAG).replace(second=0, microsecond=0)
    start = end - (timedelta(days=days) if days else MAX_BACKFILL)
    if previous.get("through") and not days:
        start = max(start, datetime.fromisoformat(previous["through"]) - OVERLAP)
    minutes = [start + timedelta(minutes=i) for i in range(int((end - start).total_seconds() // 60) + 1)]
    with ThreadPoolExecutor(WORKERS) as pool:
        results = list(pool.map(lambda m: scan(m, matcher, now, reader), minutes))
    failed = [minute for minute, state, _, _ in results if state.startswith("failed")]
    read = sum(state == "ok" for _, state, _, _ in results)
    if not read:
        raise RuntimeError(f"GDELT 파일을 하나도 읽지 못했습니다 ({len(minutes)}분, 실패 {len(failed)})")
    through = (min(failed) if failed else end)
    if previous.get("through"):
        through = max(through, datetime.fromisoformat(previous["through"])) if not failed else through

    cutoff = (now - timedelta(days=WINDOW_DAYS)).isoformat()
    items = {}
    # 설정에서 빠진 매체·인물은 이전 결과에서도 내린다.
    kept = [row for row in previous.get("items", [])
            if row["publisher"] in config["publishers"].values() and matcher.match(row["title"])]
    for row in [*kept, *(row for *_, rows in results for row in rows)]:
        old = items.get(row["id"])
        if row["published_at"] >= cutoff and (not old or row["published_at"] < old["published_at"]):
            items[row["id"]] = row
    ordered = sorted(items.values(), key=lambda r: (r["published_at"], r["id"]), reverse=True)[:MAX_ITEMS]
    return {"schema": SCHEMA, "fetched_at": now.replace(microsecond=0).isoformat(), "through": through.isoformat(),
            "source": config["source"], "window_days": WINDOW_DAYS,
            "stats": {"minutes": len(minutes), "files": read, "failed": len(failed),
                      "articles_scanned": sum(count for _, _, count, _ in results), "items": len(ordered)},
            "items": ordered}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days", type=float, help="처음부터 다시 읽을 기간")
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    previous = json.loads(args.output.read_text(encoding="utf-8")) if args.output.exists() else {}
    payload = refresh(config, previous, datetime.now(timezone.utc), days=args.days)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(payload["stats"]))
    for camp in config["camps"]:
        rows = [row for row in payload["items"] if camp in row["camps"]]
        print(f"{camp}: {len(rows)}")
        for row in rows[:25]:
            print("  ", row["published_at"][:16], row["publisher"], "|", row["title"][:110], "|", ", ".join(row["voices"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
