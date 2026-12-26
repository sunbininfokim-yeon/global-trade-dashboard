"""Government sanctions lists, reduced to organisations: names, aliases, date, programme.

Only the governments' own files are read:
  US  OFAC SDN + Consolidated (public domain)
  EU  consolidated financial sanctions list (Commission, reuse allowed)
  GB  UK Sanctions List (Open Government Licence)
  UN  Security Council consolidated list
  CA  Consolidated Canadian Autonomous Sanctions List
  AU  DFAT consolidated list (CC BY)
  CH  SECO

A list that cannot be read is reported as unread; it is never taken as "not listed".
"""

from __future__ import annotations

import csv
import io
import re
import sys
import urllib.request
import zipfile
import xml.etree.ElementTree as ET
from typing import Any, Dict, List

UA = "Mozilla/5.0 (compatible; global-trade-dashboard sanctions check)"
SOURCES = {
    "US": ["https://sanctionslistservice.ofac.treas.gov/api/PublicationPreview/exports/SDN_ADVANCED.XML", "https://www.treasury.gov/ofac/downloads/sdn.xml"],
    "US_CONS": ["https://www.treasury.gov/ofac/downloads/consolidated/consolidated.xml"],
    "EU": ["https://webgate.ec.europa.eu/fsd/fsf/public/files/xmlFullSanctionsList_1_1/content?token=dG9rZW4tMjAxNw"],
    "GB": ["https://sanctionslist.fcdo.gov.uk/docs/UK-Sanctions-List.csv", "https://assets.publishing.service.gov.uk/media/UK_Sanctions_List.csv"],
    "UN": ["https://scsanctions.un.org/resources/xml/en/consolidated.xml"],
    "CA": ["https://www.international.gc.ca/world-monde/assets/office_docs/international_relations-relations_internationales/sanctions/sema-lmes.xml"],
    "AU": ["https://www.dfat.gov.au/sites/default/files/regulation8_consolidated.xlsx", "https://www.dfat.gov.au/sites/default/files/Australian_Sanctions_Consolidated_List.xlsx"],
    "CH": ["https://www.sesam.search.admin.ch/sesam-search-web/pages/downloadXmlGesamtliste.xhtml?lang=en&action=downloadXmlGesamtlisteAction"],
}


def fetch(url: str, timeout: float = 90) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


if __name__ == "__main__":
    from pathlib import Path
    out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
    for key, urls in SOURCES.items():
        for i, url in enumerate(urls):
            try:
                data = fetch(url)
                (out / f"{key}_{i}").write_bytes(data)
                print("OK", key, i, len(data), data[:160])
            except Exception as exc:  # noqa: BLE001
                print("FAIL", key, i, type(exc).__name__, exc)
