#!/usr/bin/env python3
"""Fetch KOGAS' public gas-grid map (data.go.kr, licence: no restriction).

Plain GETs of the catalogue record and the download link it names. Prints the
files base64-encoded for a session that cannot reach the host; commits nothing.
"""
import base64
import hashlib
import json
import re
import urllib.request

UA = {"User-Agent": "global-trade-dashboard/1.0 (open data download)"}


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.headers, r.read(12_000_000)


for i in (3047530, 15118322):
    try:
        _, body = get(f"https://www.data.go.kr/catalog/{i}/fileData.json")
        rec = json.loads(body)
        print("RECORD", i, json.dumps(rec, ensure_ascii=False)[:1800], flush=True)
        urls = sorted(set(re.findall(r'https?://[^"\\ ]*(?:fileDownload|download)[^"\\ ]*', json.dumps(rec))))
        for n, u in enumerate(urls[:2]):
            h, f = get(u)
            print("FILE", i, n, u, h.get("Content-Type"), h.get("Content-Disposition"), len(f), hashlib.sha256(f).hexdigest())
            if f[:15].lstrip().lower().startswith((b"<!doctype", b"<html")):
                print("HTML", f[:300])
                continue
            print(f"BEGIN {i} {n}")
            t = base64.b64encode(f).decode()
            for k in range(0, len(t), 4000):
                print("B64", t[k:k + 4000])
            print("END", flush=True)
    except Exception as e:  # noqa: BLE001
        print("ERR", i, type(e).__name__, e)
