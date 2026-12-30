"""Split the facility files of very large countries into a list file and detail parts.

The map and the list read countries/<ISO3>.json. For a country in SPLIT that file leaves out owners, source,
detail and every value the list does not show; facility_details/<ISO3>/<part>.json holds them by facility ID and
the page reads one part when a facility opens. join() undoes split(), so the pipeline, the
validator and the tests always work with whole records.
"""
import json

# Number of parts per country. The page finds a part with the same hash, so a change needs a full rewrite.
SPLIT = {"CHN": 16, "USA": 16}
FOLDER = "facility_details"
HEAVY = ("owners", "metrics", "source", "detail")
ORDER = ("id", "name", "facility_type", "commodities", "country_iso3", "shared_with", "location", "status",
         "status_raw", "operator", *HEAVY, "phase_statuses", "geo_check", "related_iso3")
LIST_LIMIT = 3_000_000
PART_LIMIT = 600_000


def part(uid, count):
    """FNV-1a over the ASCII ID. resource-monitor.js facilityPart() must stay the same."""
    value = 0x811C9DC5
    for byte in uid.encode("ascii"):
        value = (value ^ byte) * 0x01000193 & 0xFFFFFFFF
    return value % count


def list_metrics(site):
    """The values latestMetric() in resource-monitor.js can pick: the newest output of each commodity."""
    best = {}
    for n, m in enumerate(site["metrics"]):
        if m["kind"] != "production":
            continue
        head = m["basis"].split("/")[0].strip().lower()
        key = m.get("commodity") or (head if head in ("oil", "gas") else None)
        if key not in best or (m["year"] or 0) > (site["metrics"][best[key]]["year"] or 0):
            best[key] = n
    return [site["metrics"][n] for n in sorted(best.values())]


def slim(site):
    metrics = list_metrics(site)
    row = {k: site[k] for k in ORDER if k in site and k not in HEAVY}
    return {**row, "metrics": metrics} if metrics else row


def split(files):
    """Published files for a set of generated files with whole records."""
    result = {}
    for name, rows in files.items():
        iso = name[10:-5]
        if not name.startswith("countries/") or iso not in SPLIT:
            result[name] = rows
            continue
        parts = {n: {} for n in range(SPLIT[iso])}
        for site in rows:
            if not site.keys() <= set(ORDER):
                raise ValueError(("Unknown facility field", site["id"], sorted(site.keys() - set(ORDER))))
            parts[part(site["id"], SPLIT[iso])][site["id"]] = {k: site[k] for k in HEAVY if k in site}
        result[name] = [slim(site) for site in rows]
        for n, sites in parts.items():
            result[f"{FOLDER}/{iso}/{n:02}.json"] = sites
    return result


def join(files):
    """Whole records from published files. Stops when a list file and its parts do not belong together."""
    result = {k: v for k, v in files.items() if not k.startswith(FOLDER + "/")}
    used = set()
    for iso, count in SPLIT.items():
        name = f"countries/{iso}.json"
        if name not in files:
            continue
        names = [f"{FOLDER}/{iso}/{n:02}.json" for n in range(count)]
        used.update(names)
        if not files.keys() >= set(names):
            raise ValueError(("Missing facility detail part", iso))
        rows, left = [], {n: dict(files[p]) for n, p in enumerate(names)}
        for row in files[name]:
            heavy = left[part(row["id"], count)].pop(row["id"], None)
            if heavy is None:
                raise ValueError(("Facility without detail", row["id"]))
            whole = {**row, **heavy}
            site = {k: whole[k] for k in ORDER if k in whole}
            if whole.keys() != site.keys() or slim(site) != row:
                raise ValueError(("List value differs from detail", row["id"]))
            rows.append(site)
        if any(left.values()):
            raise ValueError(("Detail without facility", iso))
        result[name] = rows
    extra = {k for k in files if k.startswith(FOLDER + "/")} - used
    if extra:
        raise ValueError(("Unexpected facility detail part", sorted(extra)[:3]))
    return result


def load(root):
    """Every JSON file below root, with whole facility records."""
    return join({p.relative_to(root).as_posix(): json.loads(p.read_bytes()) for p in sorted(root.rglob("*.json"))})


def load_shards(root):
    """Whole facility records by ISO3."""
    paths = [*(root / "countries").glob("*.json"), *(root / FOLDER).rglob("*.json")]
    files = join({p.relative_to(root).as_posix(): json.loads(p.read_bytes()) for p in sorted(paths)})
    return {name[10:-5]: rows for name, rows in files.items()}
