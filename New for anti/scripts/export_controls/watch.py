"""Watch China's export-control notices and flag what the catalogue does not cover.

The catalogue (public/data/export_controls/) is curated by hand from the
originals; nothing here edits it. This collector reads the list pages named in
watch_sources.json -- MOFCOM's notice lists and its export-control bureau,
optionally the tariff commission and customs -- on an Actions runner, one
request at a time with a pause between them (Indonesia's ESDM blocked bursts;
MOFCOM resets the first connection from a non-browser client), and compares
each export-control headline with the catalogue:

* a notice whose page the catalogue already cites, or whose number
  (2026年第58号) the catalogue already names, is ``known``;
* a new notice that names a catalogue row's notice number, or that suspends,
  extends, resumes or cancels a measure on a commodity a China row covers, is
  an ``update`` candidate for those rows;
* any other export-control notice is a ``new`` candidate.

Each candidate carries a ``pending_update`` draft a person can paste into the
row after reading the original (README: 「보조 · 원문 확인 전」). The headline is
the government's own, but the body has not been read, so the draft is never
the row's text.

Output: public/data/export_controls/watch.json (the monitor shows it) and
surveys/watch/latest.md (the PR body). When every MOFCOM page fails the status
is ``mofcom_unreachable`` -- shown on screen as 「상무부 접속 불가」, not as
"no new notices".

    cd "New for anti/scripts"
    python3 -m export_controls.watch               # fetch, compare, write
    python3 -m export_controls.watch --html-dir D  # parse saved pages (tests, offline)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import ssl
import sys
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from html import unescape
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple
from urllib.parse import urljoin, urlsplit

from .catalogue import DIRECTORY as CATALOGUE_DIR
from .catalogue import load as load_catalogue

HERE = Path(__file__).resolve().parent
SOURCES = HERE / "watch_sources.json"
OUT_JSON = CATALOGUE_DIR / "watch.json"
OUT_DIR = HERE / "surveys" / "watch"
SCHEMA = "export-controls-watch-v1"

BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Upgrade-Insecure-Requests": "1",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
    "Sec-Fetch-User": "?1",
}
TIMEOUT = 25.0

# Headline words. A list page also carries trade-fair news, party-branch
# notes and statistics; only these count as export-control notices.
CONTROL_RE = re.compile(
    r"出口管制|管控名单|两用物项|不可靠实体|反制|出口许可|管制措施|管理目录|出口禁令|"
    r"稀土|镓|锗|锑|石墨|超硬|钨|碲|铋|钼|铟|锂电池|战略矿产|关键矿产|export control", re.I)
# A change to a measure already in force.
CHANGE_RE = re.compile(r"暂停|停止实施|暂不实施|延期|延长|恢复|取消|废止|调整|suspen|extend|resum|lift", re.I)
NUMBER_RE = re.compile(r"(20\d\d)\s*年\s*第\s*(\d{1,3})\s*号")
# The catalogue cites notices as 「2026년 58호」 or 「공고 70/2025」.
KO_NUMBER_RES = (re.compile(r"(20\d\d)\s*년\s*(\d{1,3})\s*호"), re.compile(r"공고\s*(\d{1,3})\s*/\s*(20\d\d)"))
DATE_RE = re.compile(r"(20\d\d)[-./年]\s*(\d{1,2})[-./月]\s*(\d{1,2})")
# Dialogue meetings, trainings and conferences carry control words but change nothing.
NOISE_RE = re.compile(r"举行|召开|对话机制|交流活动|工作组|培训|宣讲|座谈|会见|会谈|发证机构")
# 商务部令二〇二六年第4号 (a ministerial order, numbered in Chinese numerals).
ORDER_RE = re.compile(r"商务部令\s*([〇零一二三四五六七八九]{4})\s*年\s*第\s*(\d{1,3})\s*号")
_CN_DIGITS = {c: str(i) for i, c in enumerate("〇一二三四五六七八九")}
_CN_DIGITS["零"] = "0"
TARGET_US_RE = re.compile(r"美国|对美|United States|U\.S\.", re.I)

# Headline word -> the catalogue's commodity slug.
COMMODITY_WORDS: Tuple[Tuple[str, str], ...] = (
    ("稀土", "rare_earths"), ("镓", "gallium"), ("锗", "germanium"), ("锑", "antimony"),
    ("石墨", "graphite"), ("超硬", "superhard"), ("钨", "tungsten"), ("碲", "tellurium"),
    ("铋", "bismuth"), ("钼", "molybdenum"), ("铟", "indium"), ("银", "silver"),
    ("锂电池", "lithium"), ("锂", "lithium"),
)

_ANCHOR_RE = re.compile(r"<a\b([^>]*)>(.*?)</a>", re.I | re.S)
_HREF_RE = re.compile(r"href\s*=\s*[\"']([^\"'#]+)[\"']", re.I)
_TITLE_ATTR_RE = re.compile(r"title\s*=\s*[\"']([^\"']+)[\"']", re.I)


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", text or ""))).strip()


def _decode(body: bytes) -> str:
    if body.startswith(b"\xef\xbb\xbf"):
        body = body[3:]
    head = body[:2000].lower()
    m = re.search(rb"charset=[\"']?([a-z0-9_-]+)", head)
    encs = [m.group(1).decode()] if m else []
    for enc in encs + ["utf-8", "gb18030"]:
        try:
            return body.decode(enc)
        except (LookupError, UnicodeDecodeError):
            continue
    return body.decode("utf-8", errors="replace")


# --- Fetch ------------------------------------------------------------------------

Fetcher = Callable[[str], Dict[str, Any]]


def fetch(url: str, tries: int = 3) -> Dict[str, Any]:
    """GET with the full browser header set, retrying a reset connection.

    MOFCOM resets the first connection now and then and urllib's handshake
    sometimes fails; curl_cffi (Chrome's TLS fingerprint) is the last try when
    it is installed. Never raises: the result says what happened.
    """
    last: Dict[str, Any] = {}
    for attempt in range(tries):
        req = urllib.request.Request(url, headers=BROWSER_HEADERS)
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT, context=ssl.create_default_context()) as resp:
                return {"status": resp.status, "body": resp.read(6_000_000), "final": resp.geturl()}
        except urllib.error.HTTPError as exc:
            last = {"status": exc.code, "body": b"", "error": f"HTTP {exc.code}"}
            if exc.code < 500:
                return last
        except Exception as exc:  # noqa: BLE001 -- reported, not raised
            last = {"status": None, "body": b"", "error": f"{type(exc).__name__}: {exc}"[:160]}
        time.sleep(4 * (attempt + 1))
    try:
        from curl_cffi import requests as creq  # type: ignore
        r = creq.get(url, impersonate="chrome", timeout=TIMEOUT, allow_redirects=True)
        if r.status_code < 400:
            return {"status": r.status_code, "body": r.content, "final": str(r.url), "via": "curl_cffi"}
        last = {"status": r.status_code, "body": b"", "error": f"HTTP {r.status_code} (curl_cffi)"}
    except ImportError:
        pass
    except Exception as exc:  # noqa: BLE001
        last = {"status": None, "body": b"", "error": f"{type(exc).__name__}: {exc}"[:160]}
    return last


# --- Parse ------------------------------------------------------------------------

def parse_list(html: str, source: Dict[str, Any], page_url: str) -> List[Dict[str, Any]]:
    """Headlines on a list page: url, title, date (when the page prints one)."""
    href_re = re.compile(source["item_href_re"])
    out: List[Dict[str, Any]] = []
    seen = set()
    for m in _ANCHOR_RE.finditer(html):
        attrs, inner = m.group(1), m.group(2)
        h = _HREF_RE.search(attrs)
        if not h:
            continue
        url = urljoin(page_url, unescape(h.group(1)).strip())
        if not href_re.search(url) or url in seen:
            continue
        t = _TITLE_ATTR_RE.search(attrs)
        title = _clean(t.group(1)) if t else ""
        text = _clean(inner)
        if len(text) > len(title):
            title = text
        if len(title) < int(source.get("min_title_chars", 6)):
            continue
        seen.add(url)
        # The date sits next to the link (<span>2026-11-30</span>) or in the URL's year.
        tail = _clean(html[m.end(): m.end() + 300])
        head = _clean(html[max(0, m.start() - 200): m.start()])
        d = DATE_RE.search(title) or DATE_RE.search(tail[:60]) or DATE_RE.search(head[-60:])
        day = None
        if d:
            try:
                day = date(int(d.group(1)), int(d.group(2)), int(d.group(3))).isoformat()
            except ValueError:
                day = None
        if not day and source.get("date_from_url_re"):
            u = re.search(source["date_from_url_re"], url)
            if u:
                try:
                    day = date(int(u.group(1)), int(u.group(2)), int(u.group(3))).isoformat()
                except ValueError:
                    day = None
        out.append({"url": url, "title": title[:300], "date": day, "source_id": source["id"],
                    "title_re": source.get("title_re")})
        if len(out) >= int(source.get("max_items", 40)):
            break
    return out


def numbers_in(text: str) -> List[str]:
    """Notice numbers as YYYY-N ("2026年第58号" -> "2026-58"); ministerial
    orders as order-YYYY-N ("商务部令二〇二六年第4号" -> "order-2026-4")."""
    out = {f"{y}-{int(n)}" for y, n in NUMBER_RE.findall(text or "")}
    out |= {f"order-{''.join(_CN_DIGITS[c] for c in y)}-{int(n)}" for y, n in ORDER_RE.findall(text or "")}
    return sorted(out)


def own_number(title: str) -> Optional[str]:
    """The notice's own number: the first one, when the headline opens with it
    (商务部公告2026年第58号 ...), not one it cites further on (公布继续调整实施
    商务部公告2024年第46号的决定 has no own number)."""
    def opens(m):
        head = (title or "")[: m.start()]
        return len(head) <= 30 and not re.search(r"公布|关于|实施|调整|暂停|决定|继续", head)
    m = NUMBER_RE.search(title or "")
    if m and opens(m):
        return f"{m.group(1)}-{int(m.group(2))}"
    m = ORDER_RE.search(title or "")
    if m and opens(m):
        return f"order-{''.join(_CN_DIGITS[c] for c in m.group(1))}-{int(m.group(2))}"
    return None


def commodities_in(text: str) -> List[str]:
    found: List[str] = []
    for word, slug in COMMODITY_WORDS:
        if word in (text or "") and slug not in found:
            found.append(slug)
    return found


def classify(item: Dict[str, Any]) -> Dict[str, Any]:
    title = item["title"]
    # A source can name its own headline words (the tariff commission's
    # notices are about retaliatory duties, not export controls).
    words = re.compile(item["title_re"]) if item.get("title_re") else CONTROL_RE
    return {
        **{k: v for k, v in item.items() if k != "title_re"},
        "control": bool(words.search(title)) and not NOISE_RE.search(title),
        "change": bool(CHANGE_RE.search(title)),
        "numbers": numbers_in(title),
        "own_number": own_number(title),
        "commodities": commodities_in(title),
        "targets_us": bool(TARGET_US_RE.search(title)),
    }


# --- Compare with the catalogue -----------------------------------------------------

def _norm_url(url: str) -> str:
    parts = urlsplit(url or "")
    return f"{parts.netloc.lower().removeprefix('www.')}{parts.path}".rstrip("/")


def _ko_numbers(text: str) -> List[str]:
    out = []
    for rx in KO_NUMBER_RES:
        for a, b in rx.findall(text or ""):
            y, n = (a, b) if len(a) == 4 else (b, a)
            out.append(f"{y}-{int(n)}")
    for y, n in re.findall(r"(?:상무부령|令)\s*(20\d\d)\s*년\s*(\d{1,3})\s*호", text or ""):
        out.append(f"order-{y}-{int(n)}")
    return out


def catalogue_index(doc: Dict[str, Any], country: str = "CHN", us_china: Optional[Dict[str, Any]] = None,
                    acknowledged: Iterable[Dict[str, Any]] = ()) -> Dict[str, Any]:
    """What the catalogue already cites: URLs, notice numbers, rows by commodity.

    The 미국 vs 중국 card's originals (us_china.json) and the URLs a person
    marked as read in watch_sources.json (`acknowledged`, the same notice
    posted under another section) count as cited too; they point at no row.
    """
    urls: Dict[str, List[str]] = {}
    numbers: Dict[str, List[str]] = {}
    by_commodity: Dict[str, List[str]] = {}
    for entry in list((us_china or {}).get("events") or []) + list((us_china or {}).get("truces") or []):
        rows = entry.get("catalogue_row_ids") or []
        texts = [entry.get("title_ko", "")]
        for src in entry.get("sources") or []:
            urls.setdefault(_norm_url(src.get("url", "")), []).extend(rows)
            texts.append(src.get("label", ""))
        for n in _ko_numbers(" ".join(texts)):
            numbers.setdefault(n, []).extend(rows)
    for ack in acknowledged:
        urls.setdefault(_norm_url(ack.get("url", "")), []).extend(ack.get("row_ids") or [])
    for row in doc.get("controls") or []:
        rid = row.get("id")
        texts = [row.get("measure_ko", ""), row.get("source", "")]
        links = [row.get("url")]
        for s in row.get("sources") or []:
            links.append(s.get("url"))
            texts.append(s.get("label", ""))
        pend = row.get("pending_update") or {}
        if pend:
            texts.append(pend.get("note_ko", ""))
            links.extend(s.get("url") for s in pend.get("sources") or [])
        for link in filter(None, links):
            urls.setdefault(_norm_url(link), []).append(rid)
        if row.get("iso") != country:
            continue
        for n in _ko_numbers(" ".join(texts)):
            numbers.setdefault(n, []).append(rid)
        for slug in row.get("commodities") or []:
            by_commodity.setdefault(slug, []).append(rid)
    dedup = lambda d: {k: sorted(set(v)) for k, v in d.items()}  # noqa: E731
    return {"urls": dedup(urls), "numbers": dedup(numbers), "by_commodity": dedup(by_commodity)}


def compare(item: Dict[str, Any], index: Dict[str, Any]) -> Dict[str, Any]:
    """known / update / new / other, and the catalogue rows it touches."""
    cited = index["urls"].get(_norm_url(item["url"]))
    if cited is not None:
        return {"status": "known", "row_ids": cited}
    if item.get("own_number") and item["own_number"] in index["numbers"]:
        # The notice itself is cited, under another section's URL.
        return {"status": "known", "row_ids": index["numbers"][item["own_number"]]}
    cited_number = any(n in index["numbers"] for n in item["numbers"])
    if not item["control"] and not cited_number:
        return {"status": "other", "row_ids": []}
    rows: List[str] = []
    for n in item["numbers"]:
        rows += index["numbers"].get(n, [])
    named_rows = sorted(set(rows))
    commodity_rows = sorted({r for slug in item["commodities"] for r in index["by_commodity"].get(slug, [])})
    if named_rows and not item["change"] and all(n in index["numbers"] for n in item["numbers"]):
        # The headline is one of the notices the catalogue already names, on
        # another page (MOFCOM posts a notice under two or three sections).
        return {"status": "known", "row_ids": named_rows}
    if named_rows or (item["change"] and commodity_rows):
        return {"status": "update", "row_ids": named_rows or commodity_rows}
    return {"status": "new", "row_ids": commodity_rows}


def pending_draft(item: Dict[str, Any], today: str) -> Dict[str, Any]:
    """The pending_update a person pastes into the row after reading the original."""
    label = item["title"][:120]
    return {
        "date": item.get("date") or today,
        "note_ko": f"상무부 목록에 새 공고 제목이 보인다: 「{item['title'][:160]}」. 본문을 읽기 전에는 행 본문을 바꾸지 않는다.",
        "sources": [{"label": label, "url": item["url"]}],
        "checked_at": today,
    }


# --- Run --------------------------------------------------------------------------

def load_sources(path: Path = SOURCES) -> Dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def collect(config: Dict[str, Any], fetcher: Fetcher = fetch, sleep: Callable[[float], None] = time.sleep,
            html_dir: Optional[Path] = None, today: Optional[date] = None) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Read every enabled list page, one at a time. Returns (status rows, items)."""
    statuses: List[Dict[str, Any]] = []
    items: List[Dict[str, Any]] = []
    delay = float(config.get("delay_seconds", 6))
    first = True
    today = today or date.today()
    for src in config["sources"]:
        row = {"id": src["id"], "label_ko": src.get("label_ko", src["id"]), "site": src.get("site", "mofcom")}
        if not src.get("enabled", True):
            statuses.append({**row, "url": src["url"], "status": "disabled", "note_ko": src.get("probe_ko", "")})
            continue
        if src.get("months") and today.month not in src["months"]:
            continue
        src = {**src, "url": src["url"].format(year=today.year, prev_year=today.year - 1)}
        if html_dir is not None:
            path = Path(html_dir) / f"{src['id']}.html"
            res = {"status": 200, "body": path.read_bytes()} if path.exists() else {"status": None, "body": b"", "error": "no saved page"}
        else:
            if not first:
                sleep(delay)
            first = False
            res = fetcher(src["url"])
        row.update(url=src["url"], http=res.get("status"))
        body = res.get("body") or b""
        if res.get("status") and res["status"] < 400 and body:
            found = parse_list(_decode(body), src, res.get("final") or src["url"])
            row["status"] = "ok" if found else "no_items"
            row["items"] = len(found)
            items.extend(found)
        else:
            row["status"] = "unreachable"
            row["error"] = res.get("error") or f"HTTP {res.get('status')}"
        statuses.append(row)
    return statuses, items


def overall_status(statuses: List[Dict[str, Any]]) -> str:
    live = [s for s in statuses if s["status"] != "disabled"]
    mofcom = [s for s in live if s.get("site") == "mofcom"]
    if mofcom and all(s["status"] == "unreachable" for s in mofcom):
        return "mofcom_unreachable"
    if mofcom and not any(s["status"] == "ok" for s in mofcom):
        return "mofcom_no_items"
    if any(s["status"] != "ok" for s in live):
        return "partial"
    return "ok"


STATUS_KO = {
    "ok": "정상 수집",
    "partial": "일부 목록 접속 불가",
    "mofcom_unreachable": "상무부 접속 불가",
    "mofcom_no_items": "상무부 목록 구조 변경 의심 (항목 0건)",
}


def deadlines(doc: Dict[str, Any], today: date, window: int = 30) -> List[Dict[str, Any]]:
    """Rows whose review_valid_until (or until) is past or within `window` days."""
    out = []
    for row in doc.get("controls") or []:
        if row.get("level") == "lifted":
            continue
        for field in ("review_valid_until", "until"):
            raw = row.get(field)
            try:
                day = date.fromisoformat(raw) if raw else None
            except ValueError:
                day = None
            if not day:
                continue
            left = (day - today).days
            if left <= window:
                verified = row.get("verified_at") or ""
                stale = left < 0 and verified <= raw
                out.append({"id": row["id"], "country_ko": row.get("country_ko"), "field": field,
                            "date": raw, "days_left": left, "stale": stale})
    return sorted(out, key=lambda x: x["days_left"])


def build(config: Dict[str, Any], doc: Dict[str, Any], statuses: List[Dict[str, Any]],
          items: List[Dict[str, Any]], previous: Optional[Dict[str, Any]], now: datetime,
          us_china: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    today = now.date().isoformat()
    index = catalogue_index(doc, us_china=us_china, acknowledged=config.get("acknowledged") or [])
    baseline = config.get("baseline_on") or ""
    prev_seen = {c["url"]: c for c in (previous or {}).get("candidates", [])}
    prev_first = (previous or {}).get("first_seen") or {}
    merged: Dict[str, Dict[str, Any]] = {}
    for raw in items:
        it = classify(raw)
        # The same notice under two sections (公告 list and the bureau's
        # 规章 page): one entry, keyed by its own number when it has one.
        key = it["own_number"] or it["url"]
        if key in merged:
            merged[key].setdefault("also_at", []).append(it["url"])
            continue
        merged[key] = it
    candidates, recent = [], []
    first_seen = dict(prev_first)
    for it in merged.values():
        verdict = compare(it, index)
        if verdict["status"] == "other":
            continue
        first_seen.setdefault(it["url"], today)
        entry = {
            "url": it["url"], "title": it["title"], "date": it["date"], "source_id": it["source_id"],
            "numbers": it["numbers"], "commodities": it["commodities"], "targets_us": it["targets_us"],
            "change": it["change"], "status": verdict["status"], "row_ids": verdict["row_ids"],
            "first_seen": first_seen[it["url"]],
        }
        if it.get("also_at"):
            entry["also_at"] = it["also_at"]
        # Before the watch began, only notices that touch a watched commodity
        # or target the US are candidates; the rest of that year's backlog
        # (entity lists for Japan or the EU, robots, drones) is listed as seen.
        if (verdict["status"] == "new" and baseline and (it.get("date") or first_seen[it["url"]]) < baseline
                and not it["commodities"] and not it["targets_us"]):
            entry["status"] = "baseline"
        recent.append(entry)
        if entry["status"] in ("new", "update"):
            prev = prev_seen.get(it["url"])
            entry_c = {**entry, "pending_update_draft": (prev or {}).get("pending_update_draft") or pending_draft(it, today)}
            candidates.append(entry_c)
    # A notice ages out of the candidate list after `keep_days` (the headline is
    # still in the recent list while a page shows it).
    keep = int(config.get("keep_days", 120))
    cutoff = (now.date() - timedelta(days=keep)).isoformat()
    for url, prev in prev_seen.items():
        if url not in {c["url"] for c in candidates} and prev.get("first_seen", today) >= cutoff:
            candidates.append({**prev, "still_listed": False})
    sort_key = lambda x: (x.get("date") or x.get("first_seen") or "", x["url"])  # noqa: E731
    candidates.sort(key=sort_key, reverse=True)
    recent.sort(key=sort_key, reverse=True)
    status = overall_status(statuses)
    first_seen = {u: d for u, d in first_seen.items() if d >= cutoff}
    body = {
        "schema_version": SCHEMA,
        "status": status,
        "status_ko": STATUS_KO[status],
        "sources": statuses,
        "candidates": candidates,
        "recent": recent[: int(config.get("recent_max", 40))],
        "deadlines": deadlines(doc, now.date()),
        "first_seen": dict(sorted(first_seen.items())),
        "note_ko": ("상무부 목록 페이지의 제목만 읽는다. 후보는 카탈로그 본문이 아니며, "
                    "원문을 읽은 뒤 사람이 행의 pending_update 나 본문으로 옮긴다."),
    }
    body["digest"] = digest(body)
    # checked_at changes on every run; the file is rewritten only when the
    # digest (what was found) changes, so a quiet day makes no commit.
    body["checked_at"] = now.replace(microsecond=0).isoformat()
    return body


def digest(body: Dict[str, Any]) -> str:
    core = {k: body[k] for k in ("status", "candidates")}
    # days_left ticks every day; only a new row or a row turning stale counts.
    core["deadlines"] = [{k: d[k] for k in ("id", "field", "date", "stale")} for d in body["deadlines"]]
    core["sources"] = [{k: s.get(k) for k in ("id", "status")} for s in body["sources"]]
    return hashlib.sha256(json.dumps(core, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:16]


def markdown(body: Dict[str, Any]) -> str:
    lines = [f"# 중국 수출통제 공고 감시 · {body['checked_at'][:10]}", "",
             f"상태: **{body['status_ko']}**", "",
             "카탈로그는 고치지 않았다. 아래 후보는 상무부 목록의 제목만 본 것이고, 원문을 읽은 뒤 "
             "해당 행의 `pending_update`(「보조 · 원문 확인 전」) 또는 본문으로 옮긴다.", "",
             "## 목록 페이지", "", "| 페이지 | 상태 | HTTP | 항목 |", "|---|---|---|---|"]
    for s in body["sources"]:
        lines.append(f"| [{s['label_ko']}]({s['url']}) | {s['status']}{(' · ' + s['error']) if s.get('error') else ''}"
                     f"{(' · ' + s['note_ko']) if s['status'] == 'disabled' and s.get('note_ko') else ''} "
                     f"| {s.get('http') or '-'} | {s.get('items', 0)} |")
    lines += ["", f"## 후보 {len(body['candidates'])}건", ""]
    if not body["candidates"]:
        lines.append("없음 (카탈로그가 인용하지 않은 수출통제 공고 제목이 없다).")
    for c in body["candidates"]:
        kind = "갱신 후보" if c["status"] == "update" else "신규 후보"
        rows = ", ".join(f"`{r}`" for r in c["row_ids"]) or "-"
        lines.append(f"- **{kind}** {c.get('date') or '날짜 미표시'} [{c['title']}]({c['url']}) · 관련 행 {rows}"
                     f"{' · 대미' if c.get('targets_us') else ''}{' · 목록에서 내려감' if c.get('still_listed') is False else ''}")
    lines += ["", "## 재확인 기한 (30일 이내·경과)", ""]
    if not body["deadlines"]:
        lines.append("없음.")
    for d in body["deadlines"]:
        tag = "오래됨 · 기한 지나도록 재확인 없음" if d["stale"] else ("기한 경과" if d["days_left"] < 0 else f"D-{d['days_left']}")
        lines.append(f"- `{d['id']}` {d['country_ko']} · {d['field']} {d['date']} · {tag}")
    return "\n".join(lines) + "\n"


def main(argv: Optional[Iterable[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--sources", default=str(SOURCES))
    ap.add_argument("--html-dir", help="parse saved pages <id>.html instead of fetching")
    ap.add_argument("--out", default=str(OUT_JSON))
    ap.add_argument("--md-dir", default=str(OUT_DIR))
    ap.add_argument("--dry-run", action="store_true", help="print, write nothing")
    args = ap.parse_args(list(argv) if argv is not None else None)

    config = load_sources(Path(args.sources))
    doc = load_catalogue()
    out = Path(args.out)
    previous = json.loads(out.read_text(encoding="utf-8")) if out.exists() else None
    statuses, items = collect(config, html_dir=Path(args.html_dir) if args.html_dir else None)
    uscn_path = CATALOGUE_DIR / "us_china.json"
    us_china = json.loads(uscn_path.read_text(encoding="utf-8")) if uscn_path.exists() else None
    body = build(config, doc, statuses, items, previous, datetime.now(timezone.utc), us_china)
    md = markdown(body)
    print(md)
    changed = not previous or previous.get("digest") != body["digest"]
    print(f"changed={str(changed).lower()} status={body['status']} candidates={len(body['candidates'])}")
    if args.dry_run:
        # The runner's log is where a try-out's full result can be read.
        print("WATCH_JSON_BEGIN")
        print(json.dumps(body, ensure_ascii=False))
        print("WATCH_JSON_END")
        return 0
    if changed:
        out.write_text(json.dumps(body, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        md_dir = Path(args.md_dir)
        md_dir.mkdir(parents=True, exist_ok=True)
        (md_dir / "latest.md").write_text(md, encoding="utf-8")
    import os
    gh_out = os.environ.get("GITHUB_OUTPUT")
    if gh_out:
        with open(gh_out, "a", encoding="utf-8") as fh:
            fh.write(f"changed={str(changed).lower()}\nstatus={body['status']}\ncandidates={len(body['candidates'])}\n")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as fh:
            fh.write(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
