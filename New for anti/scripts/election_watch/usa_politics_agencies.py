"""Read the Treasury's public dated release index and the linked article text."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date
from html.parser import HTMLParser
import json
import re
from urllib.parse import urljoin, urlsplit
from xml.etree import ElementTree as ET


RELEASE_PATH = re.compile(r"/news/press-releases/[a-z]{2}\d{4,}/?")
TREASURY_HOST = "home.treasury.gov"
MAX_DOCUMENTS = 30


class ReleaseBody(HTMLParser):
    def __init__(self):
        super().__init__()
        self.div_depth = 0
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag == "div":
            classes = (dict(attrs).get("class") or "").split()
            if self.div_depth or "field--name-field-news-body" in classes:
                self.div_depth += 1
        elif self.div_depth and tag in {"br", "p", "h2", "h3", "li"}:
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag == "div" and self.div_depth:
            self.div_depth -= 1

    def handle_data(self, data):
        if self.div_depth:
            self.parts.append(data)


def treasury_body(html):
    parser = ReleaseBody()
    parser.feed(html.decode("utf-8", errors="replace"))
    parser.close()
    return " ".join("".join(parser.parts).split())[:6500]


def treasury_entries(manifest_url, since, until, reader):
    manifest = json.loads(reader(manifest_url))
    if (not isinstance(manifest, dict) or manifest.get("category") != "press-releases"
            or not isinstance(manifest.get("searchShards"), list)):
        raise ValueError("Unrecognized Treasury release index")

    selected = {}
    years = range(since.year, until.year + 1)
    for shard in manifest["searchShards"]:
        if not isinstance(shard, dict):
            continue
        year = shard.get("startYear")
        path = f"/news-data/press-releases/search/{year}.json"
        if year not in years or shard.get("path") != path:
            continue
        payload = json.loads(reader(urljoin(manifest_url, path)))
        if (not isinstance(payload, dict) or payload.get("category") != "press-releases"
                or not isinstance(payload.get("items"), list)):
            raise ValueError("Unrecognized Treasury release shard")
        for row in payload["items"]:
            if not isinstance(row, dict):
                continue
            path = str(row.get("url") or "")
            raw_date = str(row.get("date") or "")
            if not RELEASE_PATH.fullmatch(path) or not all(isinstance(row.get(k), str) and row[k]
                                                           for k in ("title", "datetime")):
                continue
            try:
                published = date.fromisoformat(raw_date)
            except ValueError:
                continue
            if since <= published <= until:
                selected[path.rstrip("/") + "/"] = row
    if not selected:
        raise ValueError("Treasury index contained no recent releases")

    recent = sorted(selected.items(), key=lambda pair: pair[1]["datetime"], reverse=True)[:MAX_DOCUMENTS]

    def adapt(pair):
        path, row = pair
        url = urljoin(manifest_url, path)
        if urlsplit(url).hostname != TREASURY_HOST:
            raise ValueError("Unexpected Treasury release host")
        try:
            description = treasury_body(reader(url))
        except (OSError, ValueError):
            description = ""
        entry = ET.Element("item", {"body_state": "verified" if description else "title_only"})
        category = row.get("subcategory")
        slug = category.get("slug", "") if isinstance(category, dict) else ""
        for name, value in {
            "title": row["title"], "link": url, "pubDate": row["datetime"],
            "documentDate": row["date"], "description": description,
            "category": slug,
        }.items():
            ET.SubElement(entry, name).text = value
        return entry

    with ThreadPoolExecutor(max_workers=4) as workers:
        return list(workers.map(adapt, recent))
