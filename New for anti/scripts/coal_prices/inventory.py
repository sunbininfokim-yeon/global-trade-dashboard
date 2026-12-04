"""Official coal inventories, with each provider's coverage preserved."""
from __future__ import annotations

import calendar
import csv
import io
import json
import math
import re
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlencode

EIA_XLSX = "https://www.eia.gov/electricity/monthly/xls/table_3_01.xlsx"
CEA_INDEX = "https://npp.gov.in/publishedReports"
CEA_HOST = "https://npp.gov.in"
COMIPO_CATALOG = "https://www.data.go.kr/data/15132890/fileData.do"
COMIPO_HOST = "https://www.data.go.kr"
MANUAL = Path(__file__).with_name("inventory_announcements.json")
SHORT_TON_TO_TONNES = 0.90718474
MONTHS = {name[:3].casefold(): n for n, name in enumerate(calendar.month_name) if n}

SOURCES = {
    "USA": {"name": "미국", "scope": "전국 전력 부문 석탄", "source": "미국 EIA · 전력월보 표 3.1",
            "source_url": EIA_XLSX, "frequency": "monthly", "stale_days": 100,
            "note": "미국 단톤을 미터톤으로 환산"},
    "IND": {"name": "인도", "scope": "CEA 모니터링 석탄화력발전소 합계", "source": "인도 CEA · 일일 석탄 재고 보고서",
            "source_url": CEA_INDEX, "frequency": "daily", "stale_days": 5},
    "CHN": {"name": "중국", "scope": "전국 통합급전 대상 발전소", "source": "중국 국가에너지국 · 공개 발표",
            "source_url": "https://www.nea.gov.cn/", "frequency": "announcement", "stale_days": 60},
    "KOR": {"name": "한국", "scope": "신보령발전소 유연탄 · 개별 시설", "source": "한국중부발전 · 공공데이터포털",
            "source_url": COMIPO_CATALOG, "frequency": "monthly", "stale_days": 425,
            "note": "월말 관측 · 파일 연간 공개"},
}


class InventoryError(Exception):
    """Categorical reason for rejecting a source."""


def period_end(year: int, month: int) -> date:
    return date(year, month, calendar.monthrange(year, month)[1])


def parse_eia(rows: list, today: date) -> list[dict]:
    if len(rows) < 4 or len(rows[1]) < 2 or len(rows[2]) < 2:
        raise InventoryError("eia_header")
    sector = " ".join(str(rows[1][1]).split())
    unit = " ".join(str(rows[2][1]).split())
    if sector != "Electric Power Sector" or unit not in ("Coal (Thousand Tons)", "Coal (Thousand Short Tons)"):
        raise InventoryError("eia_header")
    year = None
    points = []
    for row in rows[3:]:
        if not row:
            continue
        label = str(row[0]).strip()
        heading = re.fullmatch(r"Year (\d{4}), End of Month Stocks", label)
        if heading:
            year = int(heading[1])
            continue
        if label.startswith("Notes:"):
            break
        month = MONTHS.get(label[:3].casefold())
        if year is None or month is None or len(row) < 2:
            continue
        value = row[1]
        period = period_end(year, month)
        if isinstance(value, (int, float)) and math.isfinite(value) and value >= 0 and period <= today:
            points.append({"period": period.isoformat(), "tonnes": round(value * 1000 * SHORT_TON_TO_TONNES)})
    if not points:
        raise InventoryError("eia_series_empty")
    return points


def cea_url(day: date) -> str:
    return f"{CEA_HOST}/public-reports/cea/daily/fuel/{day:%d-%m-%Y}/dailyCoal1-{day.isoformat()}.pdf"


def cea_date(html: str, today: date) -> date:
    date_strings = re.findall(r"/daily/fuel/\d{2}-\d{2}-\d{4}/dailyCoal1-(\d{4}-\d{2}-\d{2})\.pdf", html)
    days = []
    for value in date_strings:
        try:
            day = date.fromisoformat(value)
        except ValueError:
            continue
        if day <= today:
            days.append(day)
    if not days:
        raise InventoryError("cea_report_link_missing")
    return max(days)


def parse_cea_layout(text: str, day: date) -> dict:
    if not re.search(r"AS ON\s+" + day.strftime("%d-%m-%Y"), text, re.I):
        raise InventoryError("cea_date_mismatch")
    if not re.search(r"(?:Actual Stock|Total Actual Stock).*Tonnes", text, re.I):
        raise InventoryError("cea_header")
    matches = re.findall(
        r"Grand Total\s*=\s*A\s*\+\s*B\s*\+\s*C\s*\+\s*D[ \t]+(.+)", text, re.I,
    )
    if len(matches) != 1:
        raise InventoryError("cea_total_missing")
    columns = matches[0].split()
    if len(columns) < 9 or not columns[1].endswith("%") or not columns[8].endswith("%"):
        raise InventoryError("cea_layout")
    try:
        normative, indigenous, imported, total = [float(value.replace(",", "")) for value in columns[4:8]]
        adequacy = int(columns[8][:-1])
    except ValueError as error:
        raise InventoryError("cea_number") from error
    if (not all(math.isfinite(v) and v >= 0 for v in (normative, indigenous, imported, total))
            or not normative or abs(indigenous + imported - total) > .21
            or abs(total / normative * 100 - adequacy) > 1):
        raise InventoryError("cea_total_inconsistent")
    return {"period": day.isoformat(), "tonnes": round(total * 1000),
            "norm_pct": adequacy, "source_url": cea_url(day)}


def parse_cea(blob: bytes, day: date) -> dict:
    try:
        from pypdf import PdfReader
        from pypdf.errors import PyPdfError
    except ImportError as error:
        raise InventoryError("cea_pdf_library") from error
    try:
        reader = PdfReader(io.BytesIO(blob))
        text = "\n".join(page.extract_text(extraction_mode="layout") for page in reader.pages)
    except (PyPdfError, ValueError, OSError, TypeError) as error:
        raise InventoryError("cea_pdf_read") from error
    return parse_cea_layout(text, day)


def comipo_csv_url(get) -> str:
    html = get(COMIPO_CATALOG).decode("utf-8", "replace")
    detail = re.search(r'name="publicDataDetailPk"\s+value="(uddi:[\w-]+)"', html)
    if not detail:
        raise InventoryError("comipo_catalog_layout")
    query = urlencode({"publicDataPk": "15132890", "publicDataDetailPk": detail[1],
                       "fileDetailSn": "1", "publicDataTyCode": "PR0051"})
    try:
        meta = json.loads(get(f"{COMIPO_HOST}/tcs/dss/selectFileDataDownload.do?{query}"))
    except (UnicodeError, ValueError) as error:
        raise InventoryError("comipo_catalog_json") from error
    if not isinstance(meta, dict):
        raise InventoryError("comipo_catalog_json")
    attachment = meta.get("atchFileId", "")
    if not meta.get("status") or not re.fullmatch(r"FILE_\d+", str(attachment)):
        raise InventoryError("comipo_attachment_missing")
    query = urlencode({"atchFileId": attachment, "fileDetailSn": "1", "dataNm": "신보령발전소 유연탄 재고"})
    return f"{COMIPO_HOST}/cmm/cmm/fileDownload.do?{query}"


def parse_comipo(blob: bytes, today: date) -> list[dict]:
    try:
        text = blob.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:
            text = blob.decode("cp949")
        except UnicodeDecodeError as error:
            raise InventoryError("comipo_encoding") from error
    reader = csv.DictReader(io.StringIO(text))
    columns = ("기간", "월말 재고량(톤)")
    if not reader.fieldnames or not set(columns) <= set(reader.fieldnames):
        raise InventoryError("comipo_header")
    points = []
    for row in reader:
        period, value = (row.get(col) for col in columns)
        if not period or not value or not re.fullmatch(r"\d{4}-(?:0[1-9]|1[0-2])", period.strip()):
            continue
        year, month = map(int, period.strip().split("-"))
        day = period_end(year, month)
        tonnes = value.strip().replace(",", "")
        if day <= today and tonnes.isdecimal():
            points.append({"period": day.isoformat(), "tonnes": int(tonnes)})
    if not points:
        raise InventoryError("comipo_series_empty")
    return points


def merge_points(old: list, new: list, limit: int) -> list:
    points = {row["period"]: row for row in [*old, *new]}
    return [points[period] for period in sorted(points)[-limit:]]


def collect_inventory(previous, today, get, read_sheet, source_error, *, history=6):
    """Keep each last good series separately. An inventory outage never blocks prices."""
    previous = {series["country"]: series for series in (previous or {}).get("series", [])}
    output = []
    for country, metadata in SOURCES.items():
        old = previous.get(country, {}).get("observations", [])
        result = {"country": country, **metadata}
        try:
            if country == "USA":
                new = parse_eia(read_sheet(get(EIA_XLSX), "Table_3_01"), today)
            elif country == "IND":
                latest = cea_date(get(CEA_INDEX).decode("utf-8", "replace"), today)
                if old and old[-1]["period"] >= latest.isoformat():
                    # Re-read the latest still so same-day corrections can be published.
                    days = 1
                else:
                    gap = (latest - date.fromisoformat(old[-1]["period"])).days if old else history
                    days = min(history, gap)
                new = [parse_cea(get(cea_url(latest)), latest)]
                for offset in range(1, days):
                    day = latest - timedelta(days=offset)
                    try:
                        new.append(parse_cea(get(cea_url(day)), day))
                    except (InventoryError, source_error):
                        # Historical gaps are left as gaps. The latest was validated above.
                        continue
            elif country == "KOR":
                new = parse_comipo(get(comipo_csv_url(get)), today)
            else:
                # Add NEA announcements here only after confirming scope and the
                # stated observation date. Use publication when it is unstated.
                try:
                    manual_rows = json.loads(MANUAL.read_text(encoding="utf-8"))
                    new = [row for row in manual_rows if row["period"] <= today.isoformat()]
                except (OSError, ValueError, KeyError, TypeError) as error:
                    raise InventoryError("announcement_manifest") from error
            result["observations"] = merge_points(old, new, 180 if country == "IND" else 60)
            result["status"] = "reference" if country == "CHN" else "ok"
        except (InventoryError, source_error) as error:
            result.update(observations=old, status="error", error=str(error))
        output.append(result)
    return {"series": output}
