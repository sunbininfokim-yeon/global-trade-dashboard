"""Validate the export-control catalogue against the weekly survey contract.

A row the screen paints has to be checkable again next Monday: dates parse,
the commodity slug is one this survey watches, and `high` is not hanging off
a news homepage. The script prints one line per problem and exits 1.
"""

from __future__ import annotations

import json
import re
import sys
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

from .catalogue import DIRECTORY as CATALOGUE
from .catalogue import load as load_catalogue, load_trade_scope
from .universe import load as load_universe

LEVELS = {"prohibited", "restricted", "watch", "lifted"}
MEASURES = {"ban", "quota", "duty", "licensing", "state_trading", "levy", "min_price"}
CONFIDENCE = {"high", "medium", "low"}
MONTH = re.compile(r"^\d{4}-\d{2}$")
DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")
HS = re.compile(r"^\d{4}(\d{2}){0,3}$")  # 4, 6, 8 or 10 digits, no guesses pasted as text
ISO3 = re.compile(r"^[A-Z]{3}$")
ID = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
COMMODITY_ID = re.compile(r"^[a-z][a-z0-9]*(?:_[a-z0-9]+)*$")

# A news write-up can support medium. It cannot support high.
NEWS_HOSTS = {
    "bloomberg.com", "reuters.com", "nst.com.my", "infobae.com",
    "palmoilmagazine.com", "lexology.com", "globaltradealert.org",
    "huandacocoa.com", "fertilizerdaily.com", "metal.com",
    "caalley.com", "taxguru.in", "a2ztaxcorp.net", "ppt.ru", "klerk.ru",
}

# Official hosts that still publish the PDF over http.
HTTP_OK_HOSTS = {"static.government.ru", "government.ru", "english.mofcom.gov.cn"}


def _host(url):
    host = (urlsplit(url).hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    return host


def _parse_day(value):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def validate_document(doc, universe, today=None):
    today = today or date.today()
    errors = []
    keys = set(universe.get("commodity_keys") or [])
    if doc.get("schema_version") != "export-controls-v2":
        errors.append("schema_version must be export-controls-v2")
    # Categories are whatever modules the manifest lists; adding a group is a
    # new file plus a manifest line, not an edit here.
    categories = set(doc.get("categories") or {})
    if not categories:
        errors.append("manifest lists no category modules")
    module_of = doc.get("module_of") or {}
    if not MONTH.match(str(doc.get("as_of") or "")):
        errors.append("as_of must be YYYY-MM")
    if doc.get("status") not in {"curated_seed", "weekly_survey"}:
        errors.append("status must be curated_seed or weekly_survey")

    controls = doc.get("controls")
    if not isinstance(controls, list):
        return errors + ["controls must be a list"]

    seen = set()
    for c in controls:
        cid = c.get("id") or "?"
        prefix = cid

        def err(msg, _prefix=prefix):
            errors.append(f"{_prefix}: {msg}")

        if not ID.match(str(cid)):
            err("id must be lowercase slug")
        elif cid in seen:
            err("duplicate id")
        seen.add(cid)

        if not ISO3.match(str(c.get("iso") or "")):
            err("iso must be ISO3")
        if c.get("category") not in categories:
            err("category")
        elif module_of.get(cid, c.get("category")) != c.get("category"):
            err(f"category {c.get('category')} filed in {module_of[cid]}.json")
        if c.get("level") not in LEVELS:
            err("level")
        if c.get("measure_type") not in MEASURES:
            err("measure_type")
        if c.get("confidence") not in CONFIDENCE:
            err("confidence")
        if not MONTH.match(str(c.get("since") or "")):
            err("since must be YYYY-MM")
        for field in ("effective_from", "verified_at", "verified_as_of"):
            if not DAY.match(str(c.get(field) or "")):
                err(f"{field} must be YYYY-MM-DD")
        commodities = c.get("commodities") or []
        if not commodities:
            err("commodities empty")
        for slug in commodities:
            if slug not in keys:
                err(f"commodity {slug} is outside the survey universe")
        for hs in c.get("hs_prefixes") or []:
            if not HS.match(str(hs)):
                err(f"hs prefix {hs} is not a digit code")

        url = c.get("url") or ""
        parts = urlsplit(url)
        host = _host(url)
        if parts.scheme not in {"http", "https"} or not host:
            err("url must be http(s)")
        elif parts.scheme == "http" and host not in HTTP_OK_HOSTS:
            err("url should be https")
        if c.get("confidence") == "high":
            if host in NEWS_HOSTS or host.endswith(".medium.com"):
                err("high confidence cannot cite a news host")
            if parts.path in {"", "/"}:
                err("high confidence needs a document path, not a homepage")

        if c.get("level") == "lifted":
            lifted = _parse_day(c.get("lifted_at"))
            if lifted is None:
                err("lifted row needs lifted_at YYYY-MM-DD")
            elif c.get("effective_to") != c.get("lifted_at"):
                err("effective_to must equal lifted_at")
            elif (today - lifted).days > 372:
                err("lifted more than 12 months ago; delete the row")
        if c.get("until"):
            if not DAY.match(str(c.get("until"))):
                err("until must be YYYY-MM-DD")
            elif c.get("effective_to") != c.get("until"):
                err("effective_to must equal until")
        if "needs_reconfirm" in c and not isinstance(c["needs_reconfirm"], bool):
            err("needs_reconfirm must be a boolean")
        if not (c.get("measure_ko") and c.get("source")):
            err("measure_ko and source are required")
        if "pending_update" in c:
            pending = c["pending_update"] if isinstance(c["pending_update"], dict) else {}
            if not pending.get("note_ko"):
                err("pending_update needs note_ko")
            for field in ("date", "checked_at"):
                if not _parse_day(pending.get(field)):
                    err(f"pending_update {field} must be YYYY-MM-DD")
            points = pending.get("points_ko", [])
            if not isinstance(points, list) or any(not isinstance(x, str) or not x for x in points):
                err("pending_update points_ko must be a list of text")
            links = pending.get("sources") or []
            if not links or any(not s.get("label") or urlsplit(s.get("url") or "").scheme != "https" for s in links):
                err("pending_update needs https sources with labels")
            if c.get("needs_reconfirm") is not True:
                err("pending_update requires needs_reconfirm")
    return errors


def validate_trade_scope(scope, export_ids):
    if not isinstance(scope, dict) or scope.get("schema_version") != "commodity-trade-scope-v1":
        return ["trade scope: invalid schema version"]
    errors = []
    if not _parse_day(scope.get("as_of")):
        errors.append("trade scope: as_of must be a date")
    countries, categories = scope.get("countries"), scope.get("categories")
    if not isinstance(countries, dict) or not countries or not isinstance(categories, dict) or not categories:
        return errors + ["trade scope: countries and categories must be nonempty objects"]
    for key in ("markets", "imports", "processing", "production"):
        if key == "production" and key not in scope:
            continue
        rows = scope.get(key)
        if not isinstance(rows, list) or not rows:
            errors.append(f"trade scope: {key} must be a nonempty list")
            continue
        seen = set()
        required = {
            "markets": ("role_ko", "suppliers", "markets"),
            "imports": ("iso", "status_ko", "origin_ko", "measure_ko"),
            "processing": ("iso", "status_ko", "raw_ko", "processed_ko"),
            "production": ("iso", "status_ko", "scope_ko", "measure_type_ko", "measure_ko",
                           "quota_ko", "follow_up_ko"),
        }[key]
        for row in rows:
            name = row.get("id") if key != "markets" else row.get("commodity_ko")
            prefix = f"trade scope {key}/{name}"
            if not name or name in seen:
                errors.append(f"{prefix}: row identifier missing or duplicate")
            seen.add(name)
            if row.get("category") not in categories or not row.get("commodity_ko"):
                errors.append(f"{prefix}: missing commodity or unknown category")
            if any(not row.get(field) for field in required):
                errors.append(f"{prefix}: missing required field")
            if "commodities" in row:
                commodities = row["commodities"]
                if (not isinstance(commodities, list) or not commodities
                        or any(not isinstance(slug, str) or not COMMODITY_ID.fullmatch(slug) for slug in commodities)
                        or len(set(commodities)) != len(commodities)):
                    errors.append(f"{prefix}: invalid commodity IDs")
            if "products" in row:
                products = row["products"]
                if (key != "processing" or not isinstance(products, list) or not products
                        or any(not isinstance(product, dict) or any(
                            not isinstance(product.get(field), str) or not product[field].strip()
                            for field in ("form_ko", "stage_ko", "rule_ko")
                        ) for product in products)):
                    errors.append(f"{prefix}: invalid processing products")
            isos = [*(row.get("suppliers") or []), *(row.get("markets") or [])] if key == "markets" else [row.get("iso")]
            if any(iso not in countries for iso in isos):
                errors.append(f"{prefix}: unknown country")
            source_list = row.get("sources") or []
            if not source_list or any(not s.get("label") or urlsplit(s.get("url") or "").scheme != "https"
                                      or not _host(s.get("url") or "") for s in source_list):
                errors.append(f"{prefix}: missing or invalid sources")
            start, end = (_parse_day(row.get(field)) for field in ("effective_from", "until"))
            if (row.get("effective_from") and not start) or (row.get("until") and not end) or (start and end and end < start):
                errors.append(f"{prefix}: invalid date range")
            if row.get("review_valid_until") and not _parse_day(row["review_valid_until"]):
                errors.append(f"{prefix}: invalid review date")
            if row.get("export_control_id") and row["export_control_id"] not in export_ids:
                errors.append(f"{prefix}: unknown linked export control")
    return errors


US_CHINA_FILE = "us_china.json"
USCN_SIDES = {"USA", "CHN", "both"}
USCN_KINDS = {"export_control", "entity_list", "tariff", "sanction", "countermeasure",
              "suspension", "extension", "talks", "investigation"}
USCN_VERIFY = {"primary_text_checked", "pending_original"}


def _gov_host(url):
    """A government original: *.gov, *.gov.cn (MOFCOM, MOF), federalregister/govinfo."""
    host = _host(url)
    return host.endswith(".gov") or host.endswith(".gov.cn") or host in {"federalregister.gov", "govinfo.gov"}


def validate_us_china(body, export_ids):
    """The 미국 vs 중국 card. Every entry has a government original; an entry
    whose original was not read says so (pending_original)."""
    errors = []
    if body.get("schema_version") != "us-china-clash-v1":
        return ["us_china: schema_version must be us-china-clash-v1"]
    if not _parse_day(body.get("checked_on")):
        errors.append("us_china: checked_on must be YYYY-MM-DD")

    def check_common(x, prefix):
        if x.get("side") not in USCN_SIDES:
            errors.append(f"{prefix}: side must be one of {sorted(USCN_SIDES)}")
        if not (x.get("title_ko") or "").strip() or not (x.get("summary_ko") or "").strip():
            errors.append(f"{prefix}: needs title_ko and summary_ko")
        if x.get("verification") not in USCN_VERIFY:
            errors.append(f"{prefix}: verification must be one of {sorted(USCN_VERIFY)}")
        if x.get("verification") == "primary_text_checked" and not _parse_day(x.get("checked_on")):
            errors.append(f"{prefix}: a checked original needs checked_on")
        sources = x.get("sources") or []
        if not sources:
            errors.append(f"{prefix}: needs at least one government source")
        for s in sources:
            url = s.get("url") or ""
            if not s.get("label") or not url.startswith("https://"):
                errors.append(f"{prefix}: source needs a label and an https url")
            elif not _gov_host(url):
                errors.append(f"{prefix}: {_host(url)} is not a government host")
        for rid in x.get("catalogue_row_ids") or []:
            if rid not in export_ids:
                errors.append(f"{prefix}: unknown catalogue row {rid}")

    events = body.get("events") or []
    if not events:
        errors.append("us_china: no events")
    by_id = {}
    for i, e in enumerate(events):
        prefix = f"us_china event {e.get('id') or i}"
        if not ID.match(e.get("id") or ""):
            errors.append(f"{prefix}: bad id")
        elif e["id"] in by_id:
            errors.append(f"{prefix}: duplicate id")
        by_id[e.get("id")] = e
        if not _parse_day(e.get("date")):
            errors.append(f"{prefix}: date must be YYYY-MM-DD")
        if e.get("kind") not in USCN_KINDS:
            errors.append(f"{prefix}: kind must be one of {sorted(USCN_KINDS)}")
        check_common(e, prefix)
    for e in events:
        for ref in e.get("responds_to") or []:
            other = by_id.get(ref)
            if not other:
                errors.append(f"us_china event {e.get('id')}: responds_to unknown {ref}")
            elif (other.get("date") or "") > (e.get("date") or ""):
                errors.append(f"us_china event {e.get('id')}: responds to a later event {ref}")
    seen = set()
    for i, t in enumerate(body.get("truces") or []):
        prefix = f"us_china truce {t.get('id') or i}"
        if not ID.match(t.get("id") or "") or t.get("id") in seen:
            errors.append(f"{prefix}: bad or duplicate id")
        seen.add(t.get("id"))
        # A notice that says "for 2 months from 2026-11-10" gives no end date;
        # it is kept as written (until_ko) rather than computed.
        if not _parse_day(t.get("until")) and not (t.get("until") is None and (t.get("until_ko") or "").strip()):
            errors.append(f"{prefix}: until must be YYYY-MM-DD, or null with until_ko")
        if t.get("from") and not _parse_day(t["from"]):
            errors.append(f"{prefix}: from must be YYYY-MM-DD")
        check_common(t, prefix)
    return errors


def main(argv=None):
    catalogue_path = CATALOGUE
    if argv:
        catalogue_path = Path(argv[0])
    doc = load_catalogue(catalogue_path)
    errors = validate_document(doc, load_universe())
    if doc.get("trade_scope_file"):
        try:
            scope = load_trade_scope(doc, catalogue_path)
            errors.extend(validate_trade_scope(scope, {row["id"] for row in doc["controls"]}))
        except (OSError, ValueError) as e:
            errors.append(f"trade scope: {e}")
    uscn = Path(catalogue_path) / US_CHINA_FILE
    if uscn.exists():
        try:
            body = json.loads(uscn.read_text(encoding="utf-8"))
            errors.extend(validate_us_china(body, {row["id"] for row in doc["controls"]}))
        except (OSError, ValueError) as e:
            errors.append(f"us_china: {e}")
    if errors:
        print(f"{len(errors)} problem(s) in {catalogue_path}")
        for line in errors:
            print(f"  {line}")
        return 1
    print(f"ok {len(doc['controls'])} controls")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
