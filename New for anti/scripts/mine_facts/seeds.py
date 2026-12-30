"""Figures a person or session read in search results, kept only once the original page confirms them.

seeds.json rows name the mine, the page and the figures. No model is involved: the page is opened, and the
mine's name, the number and the date must stand on it. What fails is recorded as unverified, without a figure.

    python seeds.py
"""
import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
import zlib

import search
import store

SEEDS = Path(__file__).resolve().parent / "seeds.json"


def confirm(f, seed, today, fetch=search.pages):
    """(accepted rows, reasons)"""
    kinds = [k for k in store.KINDS if seed.get(k)]
    try:
        url, sheets = fetch(seed["url"])
    except Exception as e:  # noqa: BLE001 -- the site refused or the file broke
        return {}, {k: "원문을 열지 못함" for k in kinds}
    words = seed.get("words") or search.tokens(f["name"], [o["name"] for o in f.get("owners") or []])
    named = [p for p in sheets if search.names_mine(p, words)]
    source = dict(title=seed["title"], publisher=seed["publisher"], url=url if search.usable_url(url) else seed["url"], date=seed["date"])
    if not named:
        return {}, {k: "원문에 이 광산 이름이 없음" for k in kinds}
    dates = [search.fold(d) for d in ([seed["date_text"]] if isinstance(seed.get("date_text"), str) else seed.get("date_text") or [])]
    if dates and not any(d in search.fold(p) for p in sheets for d in dates):
        return {}, {k: "원문에서 기준일을 찾지 못함" for k in kinds}
    good, why = {}, {}
    if "owners" in kinds:
        # The owner's name has to be in the document that names the mine, and a share on a page that does.
        whole = search.fold(" ".join(sheets))
        if not all(search.fold(n) in whole for n, _ in seed["owners"]):
            why["owners"] = "원문에 회사 이름이 없음"
        elif not all(s is None or any(re.search(rf"(?<![\d.]){re.escape(f'{s:g}')}(?:\.0+)?\s*(?:%|per ?cent)", search.fold(p)) for p in named) for _, s in seed["owners"]):
            why["owners"] = "원문에서 지분을 찾지 못함"
        else:
            good.update(owners=seed["owners"], owners_as_of=seed.get("owners_as_of") or seed["date"], owners_source=source)
            good.update({"owners_note": seed["owners_note"]} if seed.get("owners_note") else {})
    for k in [k for k in kinds if k != "owners"]:
        for m in seed[k]:
            page = next((p for p in named if search.prints(p, m["value"])), named[0])
            row, bad = search.accept(dict(same_mine=True, **{k: [m]}), f, [k], page, source, today, groups=True)
            good.setdefault(k, []).extend(row.get(k, []))
            why.update(bad)
        if len(good[k]) != len(seed[k]):  # half a table would mislead
            del good[k]
    return good, {k: v for k, v in why.items() if k not in good}


def documents(urls, fetch=search.pages):
    """url -> its pages, or what went wrong. Each document is opened once, a few at a time."""
    def one(url):
        try:
            return fetch(url)
        except Exception as e:  # noqa: BLE001 -- told apart again in confirm()
            print("  not opened", url, type(e).__name__, str(e)[:80])
            return e
    urls = list(dict.fromkeys(urls))
    with ThreadPoolExecutor(4) as pool:
        return dict(zip(urls, pool.map(one, urls)))


def main():
    today = date.today()
    sites = {f["id"]: f for f in store.facilities()}
    facts = store.found()
    todo = []
    for seed in store.read(SEEDS, []):
        old = facts.get(seed["id"], {})
        kinds = [k for k in store.KINDS if seed.get(k)]
        mark = f"{zlib.crc32(json.dumps(seed, sort_keys=True).encode()):08x}"  # an entry that was corrected is tried again
        if old.get("seed") != mark or store.due(old, kinds, today):
            todo.append((seed, kinds, mark))
    pages = documents(s["url"] for s, _, _ in todo)

    def opened(url):
        if isinstance(pages[url], Exception):
            raise pages[url]
        return pages[url]
    for seed, kinds, mark in todo:
        f = sites[seed["id"]]
        old = facts.get(f["id"], {})
        good, why = confirm(f, seed, today, opened)
        checked = {k: dict(state="found", date=today.isoformat()) if k in good or old.get(k) else dict(state="unverified", date=today.isoformat(), reason=why.get(k, "원문에서 확인되지 않음")) for k in kinds}
        facts[f["id"]] = {**old, **good, "seed": mark, "checked": {**(old.get("checked") or {}), **checked}}
        print(" ", f["id"], f["name"], {k: (c["state"], c.get("reason", "")) for k, c in checked.items()})
    print(store.save(facts, {i: f["country_iso3"] for i, f in sites.items()})["totals"])


if __name__ == "__main__":
    main()
