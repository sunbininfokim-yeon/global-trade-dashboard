#!/usr/bin/env python3
"""Pull mine-level tables out of annual SEC filings (10-K, 20-F, 40-F).

Resource-monitor sessions cannot call SEC: it refuses clients that give no
contact, and the contact lives only in the SEC_USER_AGENT repository secret.
.github/workflows/sec_mine_filings.yml runs this on an Actions runner instead.
Output is the text of table rows from public filings plus their source URLs.
The contact is never printed or written.
"""
import argparse
import gzip
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

FORMS = ("10-K", "20-F", "40-F")
TOPIC = re.compile(r"reserve|resource|proven|probable|measured|indicated|inferred|production|produced|payable", re.I)
MAX_BYTES = 45_000_000
CAP = 900_000


def get(url):
    agent = os.environ.get("SEC_USER_AGENT", "").strip()
    if not agent:
        sys.exit("SEC_USER_AGENT is not set")
    for attempt in range(5):
        time.sleep(0.25)
        try:
            request = urllib.request.Request(url, headers={"User-Agent": agent, "Accept-Encoding": "gzip"})
            with urllib.request.urlopen(request, timeout=90) as response:
                body = response.read(MAX_BYTES)
                return gzip.decompress(body) if response.headers.get("Content-Encoding") == "gzip" else body
        except urllib.error.HTTPError as error:
            if error.code not in (429, 500, 502, 503, 504) or attempt == 4:
                raise
            time.sleep(10 * (attempt + 1))


class Text(HTMLParser):
    """Blocks of text; every table row is one line with ' | ' between cells."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocks, self.buffer, self.cells, self.rows, self.depth, self.skip = [], [], [], [], 0, 0

    def words(self):
        text = " ".join("".join(self.buffer).split())
        self.buffer = []
        return text

    def flush(self):
        text = self.words()
        if text:
            self.blocks.append(("text", text))

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.skip += 1
        elif tag == "table":
            if not self.depth:
                self.flush()
                self.rows = []
            self.depth += 1
        elif tag == "br":
            self.buffer.append(" ")
        elif not self.depth and tag in ("p", "div", "h1", "h2", "h3", "h4", "li"):
            self.flush()

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.skip = max(0, self.skip - 1)
        elif self.depth and tag in ("td", "th"):
            text = self.words()
            if text:
                self.cells.append(text)
        elif self.depth and tag == "tr":
            if self.cells:
                self.rows.append(" | ".join(self.cells))
            self.cells = []
        elif tag == "table" and self.depth:
            self.depth -= 1
            if not self.depth and self.rows:
                self.blocks.append(("table", "\n".join(self.rows)))
        elif not self.depth and tag in ("p", "div", "li"):
            self.flush()

    def handle_data(self, data):
        if not self.skip:
            self.buffer.append(data)


def excerpts(html, mines):
    parser = Text()
    parser.feed(html)
    parser.flush()
    named = re.compile("|".join(re.escape(m) for m in mines), re.I)
    out = []
    for index, (kind, text) in enumerate(parser.blocks):
        if kind != "table" or not named.search(text):
            continue
        near = parser.blocks[max(0, index - 4):index]
        lead = "\n".join(t[:600] for k, t in near if k == "text")
        if not TOPIC.search(lead + text):
            continue
        after = [t[:900] for k, t in parser.blocks[index + 1:index + 6] if k == "text"]
        out.append(f"{lead}\n[TABLE]\n{text}\n[/TABLE]\n" + "\n".join(after))
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    config = json.loads((Path(__file__).with_name("sec_mine_targets.json")).read_text(encoding="utf-8"))
    args.out.mkdir(parents=True, exist_ok=True)
    tickers = {v["ticker"]: v["cik_str"] for v in json.loads(get("https://www.sec.gov/files/company_tickers.json")).values()}
    summary, failed = [], 0
    for company in config["companies"]:
        key = company.get("ticker") or company["name"]
        try:
            cik = company.get("cik") or tickers[company["ticker"]]
            recent = json.loads(get(f"https://data.sec.gov/submissions/CIK{int(cik):010d}.json"))["filings"]["recent"]
            rows = [i for i, form in enumerate(recent["form"]) if form in FORMS][: config["years"]]
            parts = []
            for i in rows:
                accession = recent["accessionNumber"][i].replace("-", "")
                base = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession}"
                names = [f["name"] for f in json.loads(get(base + "/index.json"))["directory"]["item"]
                         if f["name"].lower().endswith((".htm", ".html")) and "index" not in f["name"].lower()
                         and not re.fullmatch(r"R\d+\.htm", f["name"])]
                for name in names:
                    found = excerpts(get(f"{base}/{name}").decode("utf-8", "replace"), company["mines"])
                    if found:
                        parts.append(f"##### {recent['form'][i]} filed {recent['filingDate'][i]} period {recent['reportDate'][i]}\n"
                                     f"##### {base}/{name}\n\n" + "\n\n----\n\n".join(found))
            text = "\n\n".join(parts)
            (args.out / f"{re.sub(r'[^A-Za-z0-9]+', '_', key)}.txt").write_text(text[:CAP], encoding="utf-8")
            summary.append(f"{key}: {len(rows)} filings, {len(text)} characters" + (" (cut)" if len(text) > CAP else ""))
        except (KeyError, ValueError, OSError) as error:
            failed += 1
            code = getattr(error, "code", "")
            summary.append(f"{key}: failed {type(error).__name__} {code}")
        print(summary[-1], flush=True)
    (args.out / "SUMMARY.txt").write_text("\n".join(summary) + "\n", encoding="utf-8")
    return 1 if failed == len(config["companies"]) else 0


if __name__ == "__main__":
    sys.exit(main())
