"""Alberta's ST37 "List of Wells", read into counts of wells by field, licensee and status for canada.py.

(c) Alberta Energy Regulator. Its terms allow copying for non-commercial use, free and without asking, when the AER is
named as the source. This site is run non-commercially (the owner's statement, 2026-12-30). Should that change,
take this province out or ask the AER first.

The list gives codes. The field and company names come from the AER's own code lists.
"""
import io
import re
import urllib.request
import zipfile
from collections import Counter
from urllib.parse import urljoin

import search

TERMS = "https://www.aer.ca/copyright-disclaimer"
LIST_PAGES = ("https://www.aer.ca/node/792", "https://portal.aer.ca/providing-information/data-and-reports/statistical-reports/st37.html")
CODE_PAGES = ("https://www.aer.ca/node/196", "https://www.aer.ca/node/814", "https://portal.aer.ca/providing-information/data-and-reports/activity-and-data/reference-codes.html")


def fetch(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": search.UA}), timeout=300) as r:
        return r.read()


def links(pages):
    """(address, words of the link) of every data file on the pages."""
    out, errors = {}, []
    for page in pages:
        try:
            body = fetch(page).decode("utf-8", "replace")
        except Exception as e:  # noqa: BLE001 -- the page has two addresses
            errors.append(f"{page}: {e}")
            continue
        for href, words in re.findall(r"""(?is)<a\b[^>]*href=["']([^"']+)["'][^>]*>(.*?)</a>""", body):
            if re.search(r"\.(?:zip|txt|csv|xlsx?|pdf)(?:$|\?)", href, re.I):
                out[urljoin(page, href)] = " ".join(re.sub(r"<[^>]+>", " ", words).split())
    if not out:
        raise RuntimeError("no files on the pages: " + "; ".join(errors))
    return out


def main():
    for name, pages in (("list", LIST_PAGES), ("codes", CODE_PAGES)):
        found = links(pages)
        print(name, len(found))
        for url, words in found.items():
            print("   ", url, "|", words[:90])


if __name__ == "__main__":
    main()
