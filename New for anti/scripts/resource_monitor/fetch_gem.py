"""Fetch pinned public sources and ingest authorized GEM downloads outside the app."""
import argparse
import calendar
import hashlib
import json
import re
import sys
import subprocess
from pathlib import Path
from urllib.parse import unquote
from urllib.request import urlopen

from openpyxl import load_workbook
from check_usgs import check_catalog
import latin_primary
from extra_sources import watch_sources, anp_digest, marine_digest, ihfc_files

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[1] / "public/data/resource_monitor"
CACHE = Path.home() / ".cache/resource_monitor"
BUILD_SOURCES = json.loads((HERE / "sources.json").read_text())
BUILD_SOURCES.update(latin_primary.PINS)
BUILD_SOURCES.update(json.loads((HERE / "prospect_inputs.json").read_bytes()))
for ident, pin in json.loads((HERE / "refinery_inputs.json").read_text()).items():
    if not ident.isdigit():
        raise ValueError("Invalid Climate TRACE ID")
    endpoint = "https://api.climatetrace.org/v7/sources/" + ident
    BUILD_SOURCES["ct_owner_" + ident] = dict(
        dataset="Climate TRACE refinery ownership " + ident, release="2025", url=endpoint,
        license="CC BY 4.0", license_url="https://climatetrace.org/terms",
        citation="Climate TRACE, source " + ident + ", accessed " + pin["collected"],
        download=endpoint, public_file="ct-owner-" + ident + ".json", **pin)
GLEIF = json.loads((HERE / "gleif_inputs.json").read_text())
RUS_GLEIF = json.loads((HERE / "gleif_russia.json").read_text())
for lei, record in {**GLEIF, **RUS_GLEIF}.items():
    if not re.fullmatch("[A-Z0-9]{20}", lei) or record["endpoint"] not in {
            "ultimate-parent-relationship", "ultimate-parent-reporting-exception"}:
        raise ValueError(lei)
    for part in ("entity", "ultimate"):
        key = f"gleif_{lei}_{part}"
        url = "https://api.gleif.org/api/v1/lei-records/" + lei
        if part == "ultimate":
            url += "/" + record["endpoint"]
        BUILD_SOURCES[key] = dict(
            dataset="GLEIF " + lei + " " + part, release=record["collected"][:7],
            url=url, download=url, public_file=key + ".json", license="CC0-1.0",
            license_url="https://www.gleif.org/en/about/open-data",
            citation="GLEIF, " + lei + ", accessed " + record["collected"],
            collected=record["collected"], **record[part])
# The GitHub watch imports SOURCES. Keep external feeds out of the GEM build/cache.
SOURCES = dict(BUILD_SOURCES, **latin_primary.WATCH)
if (DATA.parent/"energy_production/national_v1.json").exists() and (DATA.parent/"wells/BRA/index.json").exists():
    SOURCES.update(watch_sources(DATA.parent))
    for key in ("latin_eez", "oceania_eez"):
        if key in SOURCES:
            BUILD_SOURCES[key] = dict(SOURCES[key], url=SOURCES[key]["download"],
                license_url="https://www.marineregions.org/disclaimer.php",
                citation="VLIZ Marine Regions, EEZ. Secondary review only.")
    if "oceania_eez" in BUILD_SOURCES:
        BUILD_SOURCES["oceania_eez"]["license"] = "CC BY 4.0"
LICENSE = "Distributed under a Creative Commons Attribution 4.0 International License."


def project_rows(content):
    # The page footer contains a rotating email token. Pin all rows of both tables.
    return [r for r in re.findall(r"<tr[^>]*>(.*?)</tr>", content.decode(), re.S)
            if "fs20243029-t01_th_" in r or "fs20243029-t03_th_" in r]


def verify(key, content):
    if key in latin_primary.WATCH:
        return latin_primary.check_catalog(key, content)
    if key == "salinas2026":
        latin_primary.unzip(content)
        return
    if key == "ogim_release":
        from argentina_wells import verify_release
        return verify_release(content)
    source = SOURCES[key]
    if "dmf" in source:
        expected = source["dmf"]
        package = json.loads(content)["result"]
        resource, = package["resources"]
        if (package["license_title"] != expected["license"] or resource["url"] != expected["url"]
                or resource["last_modified"] != expected["modified"] or resource["format"] != "CSV"
                or package["unit_of_multiplier"] + package["unit_of_measure"] != expected["unit"]):
            raise ValueError("Review DMF release, units, source URL or reuse terms")
        return
    if "data_sha256" in source:
        data = project_rows(content) if key == "africa_projects" else json.loads(content)["data"]
        canonical = json.dumps(data, sort_keys=True, separators=(",", ":")).encode()
        if hashlib.sha256(canonical).hexdigest() != source["data_sha256"]:
            raise ValueError(f"{key}: published records changed")
        return
    if "distribution_files" in source:
        if ihfc_files(content) != source["distribution_files"]:
            raise ValueError("IHFC distribution changed, review the new edition")
        return
    if "marine_sha256" in source:
        if marine_digest(content) != source["marine_sha256"]:
            raise ValueError("VLIZ maritime boundary data changed")
        return
    if "links" in source:
        sys.path.insert(0, str(HERE.parent/"wells"))
        try:
            from volumes import catalog_links
        finally:
            sys.path.pop(0)
        if catalog_links(content.decode("utf-8")) != source["links"]:
            raise ValueError("ANP quarterly or annual volume link changed. Review volumes.INPUTS")
        return
    if "content_sha256" in source:
        if anp_digest(content) != source["content_sha256"]:
            raise ValueError("ANP features changed. Review and rebuild wells/BRA")
        return
    if len(content) != source["bytes"] or hashlib.sha256(content).hexdigest() != source["sha256"]:
        raise ValueError(f"{key}: unexpected bytes or SHA256, review release before import")


def workbook(key, folder):
    path = folder / (key + ".xlsx")
    verify(key, path.read_bytes())
    book = load_workbook(path, data_only=True, read_only=True)
    intro = book["README" if key == "gcmt" else "About"]
    if SOURCES[key]["license"] != "CC BY 4.0" or not any(
        LICENSE in str(cell) for row in intro.iter_rows(max_row=8, values_only=True) for cell in row
    ):
        book.close()
        raise ValueError(f"{key}: license_pending")
    return book


def download(url):
    with urlopen(url, timeout=90) as r:
        return r.read()


def public_file(src):
    if src.get("format") == "ct_refinery_ownership":
        from latin_materials import download_ownership
        return download_ownership(src)
    # ICMM returns HTTP 403 to the default urllib client.
    # EUR-Lex sometimes returns an empty response with compressed transfer.
    is_notice = src.get("public_file") == "prospect-crete_oj.pdf"
    is_ga_map = src.get("public_file", "").startswith("prospect-ga_")
    flags = [] if is_notice or is_ga_map else ["--compressed"]
    data = subprocess.check_output(["curl", "--fail", "--silent", "--show-error", "--location",
                                    *flags, "--retry", "2", "--max-time", "300", "--proto",
                                    "=https", src["download"]])
    if is_notice and not data.startswith(b"%PDF-"):
        raise ValueError("EUR-Lex did not return the notice PDF")
    return data


def check_updates(public_cache=None):
    check_catalog(SOURCES, public_file)
    changed = []
    for key, src in BUILD_SOURCES.items():
        if src.get("review_mode") == "manual_edgar":
            print(key, "manual SEC filing review")
            continue
        if key in ("world", "gist_iron", "gist_steel"):
            continue
        if "public_file" in src:
            raw = public_file(src)
            verify(key, raw)
            if public_cache is not None:
                (public_cache / src["public_file"]).write_bytes(raw)
            print(key, "pinned public file verified")
            continue
        page = download(src["url"]).decode()
        citation = re.search(r"<subtitle>([^<]+)</subtitle>", page, re.I)
        label = citation[1] if citation else ""
        print(key, label or "citation missing")
        # Web citations sometimes order the publisher and tracker differently.
        year, num = src["release"].split("-")
        month = f"{calendar.month_name[int(num)]} {year}"
        if month not in label or ("(V1)" in src["citation"] and "(V1)" not in label):
            changed.append(key)
    if changed:
        raise SystemExit(f"Review release and license for {changed}")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", type=Path, default=CACHE)
    p.add_argument("--check-updates", action="store_true")
    p.add_argument("--check-usgs", action="store_true", help="Check the live NMIC release catalog only")
    p.add_argument("--public-only", action="store_true", help="Fetch public metal sources only")
    p.add_argument("--import-dir", type=Path)
    p.add_argument("--signed-urls-stdin", action="store_true",
                   help="Read a JSON object of temporary GEM download URLs from stdin.")
    args = p.parse_args()
    if args.check_usgs:
        return check_catalog(SOURCES, public_file)
    if args.check_updates:
        return check_updates()
    if HERE.parents[1] in args.cache.resolve().parents or args.cache.resolve() == HERE.parents[1]:
        p.error("Use a cache outside New for anti")
    args.cache.mkdir(parents=True, exist_ok=True)
    urls = json.load(sys.stdin) if args.signed_urls_stdin else {}
    for key, src in BUILD_SOURCES.items():
        if src.get("review_mode") == "manual_edgar":
            print(key, "manual SEC filing review")
            continue
        if "public_file" in src:
            content = public_file(src)
            verify(key, content)
            (args.cache / src["public_file"]).write_bytes(content)
            print(key, "verified", src["sha256"])
            continue
        if args.public_only:
            continue
        dest = args.cache / ("world.json" if key == "world" else key + ".xlsx")
        if key == "world":
            content = download(src["url"])
        elif key in urls:
            if urls[key].split("?", 1)[0] != src["download"]:
                p.error(f"{key}: URL does not match pinned download")
            try:
                content = download(urls[key])
            except Exception:
                raise SystemExit(f"{key}: download failed, check link expiry") from None
        elif args.import_dir:
            content = (args.import_dir / unquote(src["download"].split("/")[-1])).read_bytes()
        else:
            content = dest.read_bytes()
        verify(key, content)
        dest.write_bytes(content)
        if key != "world":
            workbook(key, args.cache).close()
        print(key, "verified", src["sha256"])


if __name__ == "__main__":
    main()
