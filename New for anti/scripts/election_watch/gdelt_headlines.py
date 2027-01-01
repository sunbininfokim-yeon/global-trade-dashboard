"""GDELT 공개 기사 목록에서 검색식에 맞는 기사를 찾아 RSS 로 돌려준다.

Google News RSS 는 개인용 피드 리더 밖의 사용을 금지한다. 기존 수집기의 검색식(따옴표 구, OR, 괄호, site:,
intitle:, when:Nd)을 그대로 쓰되 답은 재배포가 허용된 GDELT Article List 에서 만든다. 요약문은 찾는 데만 쓰고 내보내지 않는다.
"""

import html
import json
import re
import unicodedata
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from urllib.parse import parse_qs, urlsplit
from xml.etree import ElementTree as ET

from refresh_us_influencer_news import fetch

SEARCH = "https://www.gdeltproject.org/#search?"
LAG = timedelta(minutes=30)
OVERLAP = timedelta(hours=1)
CHUNK = 60
WORKERS = 4
HOST = re.compile(rb'"url"\s*:\s*"https?:\\?/\\?/([^/"\\?#:]+)')
TOKEN = re.compile(r'\(|\)|(intitle:|site:|when:)?(?:["“]([^"”]+)["”]|([^\s()"“”]+))')


def fold(text):
    """대소문자·악센트·문장부호 차이를 없애고 낱말 경계를 공백으로 만든다."""
    text = unicodedata.normalize("NFKD", text.casefold().replace("’", "'"))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return " " + " ".join(re.sub(r"[^\w]+", " ", text).split()) + " "


def compile_query(query):
    """검색식을 (기사, 지금) -> bool 함수로 바꾼다. 나란히 쓴 말은 AND 이고 OR 가 더 약하다."""
    tokens = [match for match in TOKEN.finditer(query)]
    position = 0

    def peek():
        return tokens[position].group(0) if position < len(tokens) else None

    def either():
        nonlocal position
        choices = [every()]
        while peek() == "OR":
            position += 1
            choices.append(every())
        return choices[0] if len(choices) == 1 else lambda row, now: any(test(row, now) for test in choices)

    def every():
        tests = []
        while peek() not in (None, ")", "OR"):
            tests.append(term())
        if not tests:
            raise ValueError(f"Empty search term: {query}")
        return tests[0] if len(tests) == 1 else lambda row, now: all(test(row, now) for test in tests)

    def term():
        nonlocal position
        token = tokens[position]
        position += 1
        if token.group(0) == "(":
            inner = either()
            if peek() != ")":
                raise ValueError(f"Unbalanced search: {query}")
            position += 1
            return inner
        prefix, value = token.group(1), token.group(2) or token.group(3)
        if prefix == "site:":
            return lambda row, now: row["domain"] == value or row["domain"].endswith("." + value)
        if prefix == "when:":
            days = int(value.removesuffix("d"))
            return lambda row, now: row["published"] >= now - timedelta(days=days)
        needle = fold(value)
        if not needle.strip():
            raise ValueError(f"Empty search term: {query}")
        field = "title_key" if prefix == "intitle:" else "text_key"
        # 일본어·중국어는 띄어쓰기가 없어 낱말 경계를 요구하지 않는다.
        if re.search(r"[\u3040-\u30ff\u4e00-\u9fff]", value):
            needle = needle.strip()
        return lambda row, now: needle in row[field]

    result = either()
    if position != len(tokens):
        raise ValueError(f"Unbalanced search: {query}")
    return result


def canonical(host, domains):
    parts = host.lower().split(".")
    return next((".".join(parts[i:]) for i in range(len(parts) - 1) if ".".join(parts[i:]) in domains), None)


def parse(line, domains):
    raw = json.loads(line)
    url = str(raw.get("url") or "").replace("http://", "https://", 1)
    title = " ".join(html.unescape(str(raw.get("title") or "")).split())
    parts = urlsplit(url)
    domain = canonical(parts.hostname or "", domains)
    if parts.scheme != "https" or not domain or not title:
        return None
    try:
        published = datetime.fromisoformat(str(raw.get("date")).replace("Z", "+00:00"))
    except ValueError:
        return None
    published = published.replace(tzinfo=published.tzinfo or timezone.utc)
    return {"url": url, "title": title, "text": f"{title} {html.unescape(str(raw.get('desc') or ''))}",
            "domain": domain, "published": published, "lang": str(raw.get("lang") or "")}


def scan(job):
    minutes, domains, oldest, newest = job
    rows, read, failed = [], 0, []
    def download(minute):
        try:
            return minute, fetch(minute), None
        except Exception as error:  # 받지 못한 분은 다음 실행이 다시 읽는다.
            return minute, None, error

    with ThreadPoolExecutor(8) as pool:
        files = list(pool.map(download, minutes))
    for minute, data, error in files:
        if error:
            failed.append(minute)
        if data is None:
            continue
        try:
            read += 1
            for line in data.splitlines():
                # 전 세계 기사 가운데 등록 매체 줄만 JSON 으로 푼다.
                host = HOST.search(line)
                if host and canonical(host[1].decode("ascii", "ignore"), domains):
                    row = parse(line, domains)
                    if row and oldest <= row["published"] <= newest:
                        rows.append(row)
        except Exception:
            failed.append(minute)
    return rows, read, failed


def search_reader(domains, previous, now, fallback, window_days=30):
    """(reader, 다음 시작점). GDELT 가 멈추면 기사 검색만 실패로 두고 공식 발표 수집은 계속한다."""
    through = previous.get("search_through")
    try:
        headlines = Headlines.load(domains, now, through, window_days)
        return headlines.reader(fallback), headlines.through
    except RuntimeError as error:
        message = str(error)

    def without_search(url):
        if url.startswith(SEARCH):
            raise OSError(message)
        return fallback(url)
    return without_search, through


class Headlines:
    """등록 매체 기사 묶음. reader(url) 로 부르면 GDELT 검색 주소는 RSS 로 답하고 나머지는 원래 reader 에 넘긴다."""

    def __init__(self, rows, now, through=None):
        unique = {}
        for row in rows:
            key = (row["domain"], row["title"].casefold())
            if key not in unique or row["published"] < unique[key]["published"]:
                unique[key] = {**row, "title_key": fold(row["title"]), "text_key": fold(row.get("text") or row["title"])}
        self.rows = sorted(unique.values(), key=lambda row: row["published"], reverse=True)
        self.now = now
        self.through = through

    @classmethod
    def load(cls, domains, now, previous_through=None, window_days=30):
        end = (now - LAG).replace(second=0, microsecond=0)
        start = end - timedelta(days=window_days)
        if previous_through:
            start = max(start, datetime.fromisoformat(previous_through) - OVERLAP)
        minutes = [start + timedelta(minutes=i) for i in range(int((end - start).total_seconds() // 60) + 1)]
        jobs = [(minutes[i:i + CHUNK], frozenset(domains), now - timedelta(days=window_days), now + timedelta(hours=1))
                for i in range(0, len(minutes), CHUNK)]
        with ProcessPoolExecutor(WORKERS) as pool:
            results = list(pool.map(scan, jobs))
        if not sum(read for _, read, _ in results):
            raise RuntimeError("GDELT 기사 목록을 하나도 읽지 못했습니다. 이전 자료를 유지합니다.")
        failed = [minute for *_, bad in results for minute in bad]
        found = cls([row for rows, *_ in results for row in rows], now, min(failed, default=end).isoformat())
        print(f"GDELT: {len(minutes)}분, 등록 매체 기사 {len(found.rows)}건, 실패 {len(failed)}")
        return found

    def search(self, query, lang=None):
        test = compile_query(query)
        return [row for row in self.rows if (not lang or row["lang"] == lang) and test(row, self.now)]

    def rss(self, query, lang=None):
        root = ET.Element("rss")
        channel = ET.SubElement(root, "channel")
        for row in self.search(query, lang):
            item = ET.SubElement(channel, "item")
            ET.SubElement(item, "title").text = row["title"]
            ET.SubElement(item, "link").text = row["url"]
            ET.SubElement(item, "pubDate").text = format_datetime(row["published"])
            ET.SubElement(item, "source", url=f"https://{row['domain']}")
        return ET.tostring(root)

    def reader(self, fallback):
        def read(url):
            if not url.startswith(SEARCH):
                return fallback(url)
            params = parse_qs(urlsplit(url).fragment.partition("?")[2])
            return self.rss(params["q"][0], params.get("lang", [None])[0])
        return read
