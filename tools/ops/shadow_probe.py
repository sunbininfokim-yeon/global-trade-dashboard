"""One-off probe: what do the shadow-fleet sources actually return? (run in GitHub Actions)

The session that writes the collector cannot reach these hosts, so this saves
small samples -- headers, first rows, field names, first page of PDF text --
under generated/shadow_probe/ for the collector to be written against.
Nothing here is published to the dashboard.
"""

from __future__ import annotations

import csv
import io
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "New for anti" / "scripts" / "shipping_capacity" / "generated" / "shadow_probe"
UA = {"User-Agent": "Chokemonitor/1.0 public-reference-collector"}


def get(url: str, limit: int | None = None, timeout: int = 90) -> tuple[int, dict, bytes]:
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read(limit) if limit else r.read()
            return r.status, dict(r.headers), body
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers or {}), e.read(4000)
    except Exception as e:  # noqa: BLE001 -- a probe records every failure
        return 0, {}, repr(e).encode()


def save(name: str, data) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / name
    if isinstance(data, (bytes, bytearray)):
        path.write_bytes(data)
    else:
        path.write_text(data if isinstance(data, str) else json.dumps(data, ensure_ascii=False, indent=1))
    print("saved", path.name, path.stat().st_size, file=sys.stderr)


def probe_crea(report: dict) -> None:
    base = "https://api.russiafossiltracker.com"
    for path in ["/", "/openapi.json", "/docs", "/v0/counter?format=json&aggregate_by=commodity_group,destination_country&date_from=2025-11-01&date_to=2025-11-30",
                 "/v0/counter_last?format=json", "/v1/counter?format=json&date_from=2025-11-01&date_to=2025-11-07",
                 "/v0/voyage?format=json&date_from=2025-11-01&date_to=2025-11-03&commodity=crude_oil&limit=20",
                 "/v1/voyage?format=json&date_from=2025-11-01&date_to=2025-11-03&commodity=crude_oil&limit=20"]:
        status, headers, body = get(base + path, limit=400_000)
        key = "crea" + path.split("?")[0].replace("/", "_")
        report[key] = {"status": status, "type": headers.get("Content-Type"), "bytes": len(body)}
        save(key + (".json" if "json" in (headers.get("Content-Type") or "") else ".txt"), body[:200_000])


def probe_kse(report: dict) -> None:
    for site in ["https://sanctions.kse.ua", "https://institute.kse.ua", "https://kse.ua"]:
        for q in ["Shadow Fleet Tracker", "Russian Oil Tracker", "ROT"]:
            url = f"{site}/wp-json/wp/v2/media?search={urllib.parse.quote(q)}&per_page=20&orderby=date&order=desc&_fields=id,date,source_url,title,mime_type"
            status, headers, body = get(url, limit=300_000)
            key = f"kse_{site.split('//')[1].split('.')[0]}_{q.replace(' ', '_')}"
            report[key] = {"status": status, "bytes": len(body)}
            save(key + ".json", body)
    # the newest shadow fleet tracker PDF found in search results, for the text layout
    for url in ["https://sanctions.kse.ua/wp-content/uploads/2026/07/KSE_Russian_Shadow_Fleet_Tracker_JUN26.pdf",
                "https://sanctions.kse.ua/wp-content/uploads/2026/09/ROT_August-2026.pdf"]:
        status, headers, body = get(url, timeout=180)
        name = url.rsplit("/", 1)[1]
        report["pdf_" + name] = {"status": status, "bytes": len(body)}
        if status == 200 and body[:4] == b"%PDF":
            try:
                from pypdf import PdfReader
                reader = PdfReader(io.BytesIO(body))
                text = "\n\n=== PAGE ===\n\n".join((p.extract_text() or "") for p in reader.pages[:12])
                save(name + ".txt", text[:120_000])
                report["pdf_" + name]["pages"] = len(reader.pages)
            except Exception as e:  # noqa: BLE001
                report["pdf_" + name]["error"] = repr(e)


def probe_opensanctions(report: dict) -> None:
    for url in ["https://data.opensanctions.org/datasets/latest/sanctions/index.json",
                "https://data.opensanctions.org/datasets/latest/maritime/index.json"]:
        status, headers, body = get(url, limit=300_000)
        key = "os_" + url.split("/latest/")[1].replace("/", "_")
        report[key] = {"status": status, "bytes": len(body)}
        save(key, body)
    url = "https://data.opensanctions.org/datasets/latest/sanctions/targets.simple.csv"
    status, headers, body = get(url, timeout=300)
    report["os_targets_simple"] = {"status": status, "bytes": len(body)}
    if status == 200:
        text = body.decode("utf-8", "replace")
        rows = list(csv.DictReader(io.StringIO(text)))
        vessels = [r for r in rows if r.get("schema") == "Vessel"]
        report["os_targets_simple"].update(rows=len(rows), vessels=len(vessels), columns=list(rows[0].keys()) if rows else [])
        save("os_vessels_sample.json", vessels[:40])
        # quick counts by dataset token
        counts: dict[str, int] = {}
        for v in vessels:
            for d in (v.get("dataset") or v.get("datasets") or "").split(";"):
                counts[d.strip()] = counts.get(d.strip(), 0) + 1
        report["os_vessel_datasets"] = dict(sorted(counts.items(), key=lambda kv: -kv[1])[:40])


def main() -> int:
    report: dict = {}
    for fn in (probe_crea, probe_kse, probe_opensanctions):
        try:
            fn(report)
        except Exception as e:  # noqa: BLE001
            report[fn.__name__] = {"error": repr(e)}
    save("report.json", report)
    print(json.dumps(report, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    import urllib.parse  # noqa: F401
    raise SystemExit(main())
