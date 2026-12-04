#!/usr/bin/env python3
"""GovInfo 관보 일괄 XML/ZIP에서 232조 포고문과 관련 공고를 추출한다."""

import argparse
from datetime import date, datetime
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from zipfile import ZipFile


ISSUE_NAME = re.compile(r"FR-(\d{4}-\d{2}-\d{2})\.xml$", re.I)
FR_DOC = re.compile(r"\bFR Doc\.\s*(\d{4}-\d+)\b", re.I)
PROCLAMATION = re.compile(r"\bProclamation\s+(\d+)\s+of\s+([A-Za-z]+ \d{1,2}, \d{4})", re.I)
REFERENCE = re.compile(r"\bProclamation\s+(\d{4,6})\b", re.I)
SECTION_232 = re.compile(r"\b(?:section\s+232\b|19\s+U\.?\s*S\.?\s*C\.?\s*(?:§\s*)?1862\b)", re.I)
MINIMUM_PRICE = re.compile(r"\bminimum import prices?\b", re.I)
TRADE_CONTEXT = re.compile(r"\b(?:imports?|importers?|importation|tariffs?|duties|customs|trade)\b", re.I)
TRADE_AGENCY = re.compile(
    r"\b(?:commerce|industry and security|international trade commission|international trade administration|"
    r"trade representative|customs and border protection|homeland security|treasury|foreign[- ]trade zones board)\b", re.I,
)
UNRELATED_NOTICE = re.compile(r"^(?:Foreign[- ]Trade Zone\b|Privacy Act\b)|\b(?:antidumping|countervailing duty)\b", re.I)


def content(element):
    return " ".join("".join(element.itertext()).split()) if element is not None else ""


def documents(issue, publication):
    for document in issue.iter():
        if document.tag not in {"PROCLA", "NOTICE"}:
            continue
        number = FR_DOC.search(content(document.find(".//FRDOC")))
        if not number:
            continue
        preamble = document.find("PREAMB")
        title = next((content(node) for node in document.iter("HD")
                      if node.get("SOURCE") == "HED"), "")
        if document.tag == "NOTICE" and preamble is not None:
            title = content(preamble.find("SUBJECT")) or title
        agencies = [content(node) for node in preamble.findall("AGENCY") if content(node)] if preamble is not None else []
        if not title or (document.tag == "NOTICE" and (
            UNRELATED_NOTICE.search(title) or (agencies and not any(TRADE_AGENCY.search(name) for name in agencies))
        )):
            continue
        paragraphs = [content(node) for node in document.iter() if node.tag in {"P", "FP"}]
        evidence = next((paragraph for paragraph in [title, *paragraphs]
                         if SECTION_232.search(paragraph) and TRADE_CONTEXT.search(paragraph)), "")
        proclamation = PROCLAMATION.search(content(document.find("PROC")))
        if document.tag == "PROCLA" and not (proclamation and evidence):
            continue
        if not evidence:
            evidence = next((paragraph for paragraph in [title, *paragraphs]
                             if MINIMUM_PRICE.search(paragraph)), "")
        references = set(REFERENCE.findall(" ".join([title, *paragraphs])))
        if not evidence and not references:
            continue
        abstract = content(preamble.find("SUM")) if preamble is not None else ""
        abstract = abstract or next((text for text in paragraphs if MINIMUM_PRICE.search(text)), evidence)
        row = {
            "archive_type": document.tag,
            "document_number": number.group(1),
            "publication_date": publication,
            "title": title,
            "abstract": abstract[:3000] or None,
            "scope_evidence": evidence,
            "cited_proclamation_numbers": sorted(references),
        }
        if preamble is not None:
            row["action"] = content(preamble.find("ACT")) or None
            row["agency_names"] = agencies
        if proclamation:
            row["proclamation_number"] = proclamation.group(1)
            row["signing_date"] = datetime.strptime(proclamation.group(2), "%B %d, %Y").date().isoformat()
        yield row


def issue_rows(inputs, start, end):
    def read(stream, publication):
        issue = ET.parse(stream).getroot()
        if issue.tag != "FEDREG":
            raise ValueError(f"{publication}: GovInfo FEDREG XML이 아닙니다")
        return list(documents(issue, publication))

    result = {}
    issues = set()
    for path in inputs:
        if path.suffix.lower() == ".zip":
            with ZipFile(path) as archive:
                for name in archive.namelist():
                    match = ISSUE_NAME.fullmatch(Path(name).name)
                    if match and start <= match[1] <= end and match[1] not in issues:
                        with archive.open(name) as stream:
                            for row in read(stream, match[1]):
                                result[row["document_number"]] = row
                        issues.add(match[1])
        else:
            match = ISSUE_NAME.fullmatch(path.name)
            if not match:
                raise ValueError(f"관보 발행일을 파일명에서 확인할 수 없습니다: {path.name}")
            if start <= match[1] <= end and match[1] not in issues:
                with path.open("rb") as stream:
                    for row in read(stream, match[1]):
                        result[row["document_number"]] = row
                issues.add(match[1])
    if not issues:
        raise ValueError("지정한 기간의 관보 XML이 없습니다")
    numbers = {row["proclamation_number"] for row in result.values() if "proclamation_number" in row}
    selected = []
    for row in result.values():
        if row["scope_evidence"]:
            selected.append(row)
        elif numbers.intersection(row["cited_proclamation_numbers"]):
            row["scope_evidence"] = " ".join(f"Proclamation {n}" for n in sorted(numbers.intersection(row["cited_proclamation_numbers"])))
            selected.append(row)
    return {
        "source": "govinfo.gov",
        "issue_count": len(issues),
        "first_issue": min(issues),
        "last_issue": max(issues),
        "documents": sorted(selected, key=lambda row: (row["publication_date"], row["document_number"])),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from-date", required=True, type=date.fromisoformat)
    parser.add_argument("--to-date", required=True, type=date.fromisoformat)
    parser.add_argument("files", nargs="+", type=Path)
    args = parser.parse_args()
    if args.from_date > args.to_date:
        parser.error("--from-date가 --to-date보다 늦습니다")
    print(json.dumps(issue_rows(args.files, args.from_date.isoformat(), args.to_date.isoformat()), ensure_ascii=False))


if __name__ == "__main__":
    main()
