#!/usr/bin/env python3
"""미국 행정부 보드: 장관급이 X에 쓴 글을 다룬 기사. 같은 글·같은 주제는 한두 건만 싣는다.

  python3 x_news.py                 # collect and publish
  python3 x_news.py --publish-only  # rebuild the page from state/
  python3 x_news.py --inspect       # also print every story and what was turned down

Apart from voices.py because Google News allows some 25 searches per machine. The roster comes from voices.py.
"""
from __future__ import annotations

import argparse
import faulthandler
import os
import sys
import time
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone

from build import OUT, STATE, dump, load
from us_exec import korean, voices, x_news
from voices import chunks

DAYS = 90  # older stories leave the page
FIRST = 30  # days the first search looks back
READ = (int(os.environ.get("READ_ARTICLES", "340")), 540)  # how many, seconds
EACH = 25  # stories one person may take


def tasks(people: list, checked: dict, today: date) -> list:
    """Secretaries one to a search, the others with an X account four to a search; the longest unchecked first."""
    heads = [[p] for p in people if p["rank"] == "secretary"]
    rest = sorted((p for p in people if p["rank"] in ("deputy", "bureau") and p.get("x")), key=lambda p: checked.get(p["id"], ""))
    rows = []
    for group in heads + chunks(rest, 4):
        last = [checked.get(p["id"]) for p in group]
        days = min(FIRST, max((today - date.fromisoformat(x[:10])).days + 2 if x else FIRST for x in last))
        rows.append((min(x or "" for x in last), group, x_news.query([p["name"] for p in group], f"when:{days}d")))
    return [(group, query) for _, group, query in sorted(rows, key=lambda r: r[0])]


def collect(people: list, state: dict, now: datetime) -> dict:
    articles, note, done = state["articles"], {}, 0
    queue = tasks(people, state["checked"], now.date())
    for group, query in queue:
        try:
            rows = voices.search(query)
        except voices.Refused as exc:
            note["search_error"] = str(exc)
            break
        except Exception as exc:  # noqa: BLE001 -- one search less
            note["search_error"] = f"{type(exc).__name__}: {str(exc)[:80]}"
            continue
        done += 1
        for person in group:
            state["checked"][person["id"]] = now.isoformat()
            for row in x_news.reports(rows, person):
                articles.setdefault(row["id"], row)
    note["searches"] = {"done": done, "left": len(queue) - done}

    by_id = {p["id"]: p for p in people}
    unread = sorted((r for r in articles.values() if "read" not in r and r.get("tries", 0) < 2 and r["person"] in by_id), key=lambda r: r["date"], reverse=True)
    turn: Counter = Counter()
    order = []
    for row in unread:
        turn[row["person"]] += 1
        order.append((turn[row["person"]], row))
    chosen = [r for _, r in sorted(order, key=lambda t: t[0])][: READ[0]]
    pages = x_news.read([r["link"] for r in chosen], READ[1])
    for row in chosen:
        url, markup = pages.get(row["link"], ("", ""))
        found = x_news.evidence(markup, by_id[row["person"]], row["date"]) if markup else {"read": False, "said": None, "posts": []}
        row["tries"] = row.get("tries", 0) + 1
        if url.startswith("https://"):
            row["url"] = url.split("?utm_")[0]
        if found["read"] or found["said"] or found["posts"]:
            row.update(read=True, said=found["said"], posts=found["posts"])
    note["articles"] = {"new": len(unread), "opened": len(chosen), "read": sum("read" in r for r in chosen)}

    # the wording of the linked posts, from X itself
    for row in articles.values():
        for number in row.get("posts") or []:
            if "ok" not in row and row["person"] in by_id and number not in state["posts"]:
                try:
                    state["posts"][number] = voices.verify(number, by_id[row["person"]]["x"])
                except Exception as exc:  # noqa: BLE001 -- next run
                    note["oembed_error"] = f"{type(exc).__name__}: {str(exc)[:80]}"
    texts = {k: v["text"] for k, v in state["posts"].items() if v}

    # the article says so, links the post, or (when it cannot be read) its headline says so
    def candidate(row: dict) -> bool:
        return bool(row.get("url")) and bool(row.get("said") or row.get("posts") or (row.get("tries", 0) >= 2 or "read" in row) and x_news.IN_TITLE.search(row["title"]))

    people_rows = defaultdict(list)
    for row in articles.values():
        if row["person"] in by_id:
            people_rows[row["person"]].append(row)
    asked = 0
    for person, rows in people_rows.items():
        new = [r for r in rows if "ok" not in r and candidate(r)]
        if new:
            asked += len(new)
            x_news.group(new, [r for r in rows if "ok" in r], by_id[person], texts, korean.ask)
    groups = defaultdict(list)
    for row in articles.values():
        if row.get("ok") and row["person"] in by_id:
            groups[row["story"]].append(row)
    x_news.headlines(groups, {p["id"]: f"{p['name']}, {p['office_en']}" for p in people}, texts, korean.ask)
    note["judged"] = {"asked": asked, "kept": sum(bool(r.get("ok")) for r in articles.values())}
    cutoff = (now.date() - timedelta(DAYS)).isoformat()
    state["articles"] = {k: v for k, v in articles.items() if v["date"] >= cutoff}
    used = {n for r in state["articles"].values() for n in r.get("posts") or []}
    state["posts"] = {k: v for k, v in state["posts"].items() if k in used}
    return note


def stories(people: list, state: dict) -> list:
    by_id, groups = {p["id"]: p for p in people}, defaultdict(list)
    for row in state["articles"].values():
        if row.get("ok") and row["person"] in by_id:
            groups[row["story"]].append(row)
    result = []
    for story, rows in x_news.join(groups, by_id).items():
        person = by_id[rows[0]["person"]]
        shown = x_news.pick(rows, person)
        if not shown:
            continue
        numbers = Counter(r["post"] for r in rows if r.get("post") and state["posts"].get(r["post"]))
        post = state["posts"][shown[0]["post"] if shown[0].get("post") in numbers else numbers.most_common(1)[0][0]] if numbers else None
        result.append({"id": story, "person": person, "date": min(r["date"] for r in rows), "last": max(r["date"] for r in rows),
                       "outlets": len({r["outlet"].lower() for r in rows}), "post": post, "articles": shown, "all": rows})
    return sorted(result, key=lambda s: (s["date"], s["id"]), reverse=True)


def publish(people: list, state: dict, ko: dict, note: dict, now: str) -> list:
    rows, taken, titles = stories(people, state), Counter(), set()
    page = []
    for s in rows:
        p = s["person"]
        head = s["articles"][0]["title"].lower()
        if head in titles:  # one report naming two secretaries
            continue
        titles.add(head)
        taken[p["id"]] += 1
        if taken[p["id"]] > EACH:
            continue
        korean_of = lambda key: {"ko": ko[key]} if key in ko else {}  # noqa: E731
        post = s["post"] and {**{k: s["post"][k] for k in ("handle", "text", "at", "url")}, **korean_of(s["post"]["id"])}
        page.append({"id": s["id"], "person": p["id"], "name": p["name"], "office": p["office"], "dept": p["dept"], "date": s["date"], "last": s["last"], "outlets": s["outlets"], "post": post,
                     "articles": [{**{k: a[k] for k in ("title", "outlet", "date", "url")}, **korean_of(a["id"])} for a in s["articles"]]})
    dump(OUT / "x_news_v1.json", {"schema_version": "us-executive-x-news-v1", "generated_at": now, "days": DAYS, "status": note, "stories": page})
    return rows


def translate(people: list, state: dict) -> dict:
    memory, wanted = load(STATE / "x_news_ko.json", {}), []
    for s in stories(people, state):
        wanted += [(a["id"], a["title"]) for a in s["articles"]] + ([(s["post"]["id"], s["post"]["text"])] if s["post"] else [])
    queue = [{"key": k, "text": t} for k, t in dict(wanted).items() if k not in memory]
    result = korean.whole(queue)
    live = {k for k, _ in wanted}
    memory = {k: v for k, v in sorted({**memory, **result["done"]}.items()) if k in live}
    dump(STATE / "x_news_ko.json", memory)
    print(f"translate: {len(result['done'])}/{len(queue)} error={result['error']}", flush=True)
    return memory


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--publish-only", action="store_true")
    parser.add_argument("--inspect", action="store_true")
    args = parser.parse_args()
    faulthandler.dump_traceback_later(1320, exit=True)
    now = datetime.now(timezone.utc).replace(microsecond=0)
    people = load(STATE / "voices.json", {}).get("people") or []
    state = {"articles": {}, "posts": {}, "checked": {}, "note": {}, **load(STATE / "x_news.json", {})}
    if state.get("rules") != x_news.RULES:
        for row in state["articles"].values():
            for field in ("ok", "tells", "wrote", "story", "post"):
                row.pop(field, None)
        state["rules"] = x_news.RULES
    failed = not people
    if not args.publish_only and people:
        started = time.monotonic()
        state.update(note=collect(people, state, now), collected_at=now.isoformat())
        dump(STATE / "x_news.json", state)
        failed = not state["note"]["searches"]["done"]
        print(f"collect took {time.monotonic() - started:.0f}s {state['note']}", flush=True)
    ko = load(STATE / "x_news_ko.json", {}) if args.publish_only else translate(people, state)
    rows = publish(people, state, ko, state["note"], state.get("collected_at") or now.isoformat())
    print(f"stories {len(rows)}, reports {sum(len(s['all']) for s in rows)}")
    if args.inspect:
        for s in rows:
            print("STORY", s["date"], s["person"]["name"], "| outlets", s["outlets"], "| post", (s["post"] or {}).get("text", "-")[:120].replace("\n", " "))
            for r in sorted(s["all"], key=x_news.score):
                print("   ", "SHOW" if r in s["articles"] else "more", r.get("tells", "?"), r["date"], r["outlet"], "|", r["title"][:140])
        used = {r["id"] for s in rows for r in s["all"]}
        for r in sorted(state["articles"].values(), key=lambda r: r["date"], reverse=True):
            if r["id"] not in used:
                print("DROP", r["date"], r["person"], "|", r["outlet"], "|", r["title"][:110], "|", r.get("tells") or "judged" if "ok" in r else "no mention" if r.get("read") else "unread", "|", (r.get("said") or "")[:140])
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
