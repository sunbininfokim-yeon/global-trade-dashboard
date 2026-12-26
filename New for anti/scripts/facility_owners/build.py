"""Owners of mines and smelters whose facility source gives none.

Two kinds of row, never mixed:
  report  the company's own report, opened by a person or session when the
          updates/<region>.json file was made. Taken from there by facility id.
  search  seen in open web search results only; the page itself was not opened.
          The page shows 원문 미확인.

A share is written only when the source says it. "100%" next to an output
figure means "whole mine", not "wholly owned", so it is never read as a share.

    python build.py        # writes public/data/facility_owners_v1.json
"""
import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "public/data"
OUT = DATA / "facility_owners_v1.json"
HERE = Path(__file__).resolve().parent


def facilities():
    return {f["id"]: f for p in (DATA / "resource_monitor/countries").glob("*.json") for f in json.loads(p.read_text(encoding="utf-8"))}


def updates():
    out = {}
    for p in sorted((DATA / "resource_monitor/updates").glob("*.json")):
        if p.name != "index.json":
            for f in json.loads(p.read_text(encoding="utf-8"))["facilities"]:
                out[f["id"]] = f
    return out


def report_source(u, publisher):
    """The newest source of that publisher among everything the update cites."""
    seen = [x.get("source") or u["source"] for x in [*u["production"], *(u.get("reserves") or []), u]]
    mine = [s for s in seen if s["publisher"].startswith(publisher)]
    if not mine:
        raise ValueError((u["id"], publisher))
    s = max(mine, key=lambda s: str(s.get("date") or ""))
    return dict(title=s["title"], publisher=s["publisher"], url=s["url"], date=s.get("date"))


def build():
    known, ups, rows = facilities(), updates(), json.loads((HERE / "owners.json").read_text(encoding="utf-8"))
    out = {}
    for r in rows["report"]:
        fid = "icmm:ICMM" + r["id"]
        u = ups[fid]
        out[fid] = dict(owners=r["owners"], operator=r.get("operator"), as_of=r.get("as_of") or u["status_as_of"], basis="report", note=r.get("note"), source=report_source(u, r["publisher"]))
    for r in rows["search"]:
        for i in r["ids"]:
            fid = "icmm:ICMM" + i
            if fid in out:
                raise ValueError(("twice", fid))
            out[fid] = dict(owners=r["owners"], operator=r.get("operator"), as_of=r["as_of"], basis="search", note=r.get("note"), source=r["source"])
    for fid, x in out.items():
        f = known[fid]
        if f.get("owners"):
            raise ValueError(("has owners already", fid))
        if sum(s or 0 for _, s in x["owners"]) > 100.01 or not x["owners"] and not x["operator"]:
            raise ValueError(("shares", fid))
    return dict(schema_version="facility_owners_v1", facilities={k: {a: b for a, b in out[k].items() if b is not None} for k in sorted(out)})


if __name__ == "__main__":
    doc = build()
    OUT.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(len(doc["facilities"]), {b: sum(x["basis"] == b for x in doc["facilities"].values()) for b in ("report", "search")})
