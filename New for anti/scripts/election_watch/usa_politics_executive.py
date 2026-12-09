"""Institution filters and public Federal Register input for the US executive."""

from datetime import date
import json
import re
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from xml.etree import ElementTree as ET
from politics_office_terms import has_current_title

CONFIG_DIR = Path(__file__).resolve().parent / "config"
FEDERAL_REGISTER = "https://www.federalregister.gov"
FR_LIMIT = 8
FR_TYPES = {
    "Rule": "federal_rule",
    "Proposed Rule": "federal_proposed_rule",
    "Notice": "federal_notice",
    "Presidential Document": "federal_presidential_document",
}


def load_catalog():
    return json.loads((CONFIG_DIR / "usa_politics_executive_institutions.json").read_text(encoding="utf-8"))


def executive_matcher(catalog):
    rules = {
        key: re.compile(r"(?<!\w)(?:" + "|".join(re.escape(term) for term in row["terms"]) + r")(?!\w)", re.I)
        for key, row in catalog.items() if row.get("terms")
    }

    def match(title, scopes=(), body=""):
        text = f"{title} {body}"
        matches = [*scopes, *(key for key, rule in rules.items() if has_current_title(rule, text))]
        if any(key in catalog and catalog[key].get("group") != "independent" for key in matches):
            matches.append("white_house")
        return list(dict.fromkeys(matches))

    return match


def verified_releases():
    return json.loads((CONFIG_DIR / "usa_politics_verified_releases.json").read_text(encoding="utf-8"))


def register_sources(catalog):
    for institution, agency in catalog.items():
        slug = agency.get("federal_register")
        if slug:
            yield {
                "id": f"federal-register-{institution}",
                "group": "agencies",
                "label": f"연방관보 · {agency['label']}",
                "format": "federal_register",
                "kind": "federal_notice",
                "institutions": [institution],
                "fr_slug": slug,
                "url": f"{FEDERAL_REGISTER}/agencies/{slug}",
                "limit": FR_LIMIT,
            }


def federal_register_entries(source, since, until, reader):
    parameters = [
        ("per_page", FR_LIMIT), ("order", "newest"),
        ("conditions[agencies][]", source["fr_slug"]),
        ("conditions[publication_date][gte]", since.isoformat()),
        ("conditions[publication_date][lte]", until.isoformat()),
        *(("fields[]", field) for field in
          ("title", "html_url", "publication_date", "abstract", "type", "document_number")),
    ]
    query = f"{FEDERAL_REGISTER}/api/v1/documents.json?{urlencode(parameters)}"
    payload = json.loads(reader(query))
    if not isinstance(payload, dict):
        raise ValueError("Unrecognized Federal Register results")
    results = payload.get("results", [] if payload.get("count") == 0 else None)
    if not isinstance(results, list):
        raise ValueError("Unrecognized Federal Register results")

    entries = []
    for row in results:
        if not isinstance(row, dict) or row.get("type") not in FR_TYPES:
            continue
        url = urlsplit(row.get("html_url") or "")
        title = row.get("title")
        published = row.get("publication_date") or ""
        try:
            published_day = date.fromisoformat(published)
        except (ValueError, TypeError):
            continue
        if (url.netloc != "www.federalregister.gov" or url.scheme != "https"
                or not url.path.startswith("/documents/") or not title or not since <= published_day <= until):
            continue
        entry = ET.Element("item")
        for key, value in {
            "title": title, "link": url.geturl(), "pubDate": published, "documentDate": published,
            "description": row.get("abstract") or "", "category": FR_TYPES[row["type"]],
        }.items():
            ET.SubElement(entry, key).text = value
        entries.append(entry)
    if results and not entries:
        raise ValueError("No Federal Register rows recognized")
    return entries
