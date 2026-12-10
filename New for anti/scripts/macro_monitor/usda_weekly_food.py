"""Normalize keyless national USDA wholesale reports for the US CPI food watch."""
import io
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from urllib.request import Request, urlopen

from usda_weekly_produce import (MIN_ADS, MIN_MOVE_PCT, SECTION_ENDS, SOURCE as PRODUCE_SOURCE,
                                 URL as PRODUCE_URL, parse_produce, produce_rows)

PDF_ROOT = "https://www.ams.usda.gov/mnreports/"
REPORTS = {
    "beef": ("lswwcbs", "2465", "SEFC", "쇠고기·송아지고기", "USD_per_100_lb", "전국 종합 박스 쇠고기"),
    "pork": ("ams_2680", "2680", "SEFD", "돼지고기", "USD_per_100_lb", "전국 종합 돼지고기 지육 환산가"),
    "chicken": ("ams_3646", "3646", "SEFF01", "닭고기", "cents_per_lb", "전국 신선 통닭 도매 평균"),
    "cheese": ("dywdairyproductssales", "2993", "SEFJ02", "치즈 및 관련 제품", "USD_per_lb", "미국 40lb 블록 체더"),
    "butter": ("dywdairyproductssales", "2993", "SS10011", "버터", "USD_per_lb", "미국 Grade AA 벌크 가염버터"),
}
STALE_DAYS = 12  # weekly cadence plus the publication lag
THRESHOLD = 2.0  # Editorial wholesale move, not a calibrated CPI threshold.
DATE = r"\d{1,2}/\d{1,2}/\d{4}"
PRICE = r"[+-]?\d+\.\d+"
MAX_BYTES = 4 * 1024 * 1024


def match(pattern, text):
    hits = list(re.finditer(pattern, text, re.MULTILINE | re.IGNORECASE))
    if len(hits) != 1:
        raise ValueError("expected exactly one USDA table or quote")
    return hits[0]


def day(text):
    return datetime.strptime(text, "%m/%d/%Y").date()


def section(text, start, end):
    _, marker, body = text.partition(start)
    if not marker or end not in body:
        raise ValueError("USDA section markers missing")
    return body.split(end, 1)[0]


def posted(text):
    # The beef summary's layout text glues the date to the title ("SummaryDec 07, 2026"),
    # so a word boundary never matched there: anchor on the month names instead.
    hits = re.findall(r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]{0,6}\s+\d{1,2},\s+\d{4}",
                      text, re.ASCII)
    if not hits:
        raise ValueError("missing USDA publication date")
    month, tail = hits[0].split(maxsplit=1)
    return datetime.strptime(month[:3] + " " + tail, "%b %d, %Y").date()


def parse(key, page1, page2=""):
    published = posted(page1)
    prior_day = None
    if key == "beef":
        match(r"National Weekly Cattle And Beef Summary", page1)
        end = day(match(rf"For Week Ending:\s*({DATE})", page1)[1])
        block = section(page1, "NATIONAL COMPREHENSIVE BOXED BEEF", "Primal Rib")
        match(r"This Week\s+Prior Week\s+Last Year", page1)
        row = match(rf"^CUTOUT VALUES\s+({PRICE})\s+({PRICE})\s+{PRICE}", block)
        now, prior = (float(row[i]) for i in (1, 2))
    elif key == "pork":
        match(r"LM_PK680", page1)
        match(r"U\.S\. dollars per 100 pounds", page1)
        block = section(page1, "Barrow/Gilt Only", "Total Load Count")
        match(r"Carcass\s+Loin\s+Butt", block)
        row = match(rf"^({DATE})[ \t]+({PRICE})[ \t]+{PRICE}", block)
        delta = float(match(rf"^Change:[ \t]+({PRICE})[ \t]+{PRICE}", block)[1])
        end, now = day(row[1]), float(row[2])
        prior = round(now - delta, 2)
    elif key == "chicken":
        match(r"Weekly National Chicken Report", page1)
        match(r"Chicken, Whole - Cents Per Lb\s+Domestic - Fresh - Conventional - Delivered", page1)
        end = day(match(rf"Report For:\s*{DATE} to ({DATE})", page1)[1])
        row = match(rf"^National Composite Whole(?: Bird:)?[ \t]+({PRICE})\s*-\s*({PRICE})"
                    rf"[ \t]+({PRICE})[ \t]+({PRICE})[ \t]+([\d,]+)[ \t]+({PRICE})[ \t]+([\d,]+)",
                    page1.split("WOG Trading by Size", 1)[0])
        low, high, now, delta, prior = (float(row[i]) for i in (1, 2, 3, 4, 6))
        if not (low <= now <= high and abs(now - prior - delta) < .011
                and all(int(row[i].replace(",", "")) > 0 for i in (5, 7))):
            raise ValueError("inconsistent whole-chicken quote")
    elif key in ("cheese", "butter"):
        end = day(match(rf"National Dairy Products Sales Report for Weeks Ending:\s*{DATE}\s*-\s*({DATE})", page1)[1])
        block = (section(page2, "40-Pound Block Cheddar Cheese Prices and Sales", "Dry Whey Prices and Sales")
                 if key == "cheese" else section(page1, "Butter Prices and Sales", "(pounds)"))
        match(r"\(dollars per pound\)", block)
        dates = match(r"United States[ \t]+((?:\d{1,2}-[A-Za-z]{3}[ \t]*){2,5})", block)[1].split()
        prices = match(r"Weighted Price[ \t]+((?:\*?\d+\.\d{4}[ \t]*){2,5})", block)[1].split()
        prior_day = end - timedelta(days=7)
        tail = [f"{d.day}-{d:%b}" for d in (prior_day, end)]
        if len(prices) != len(dates) or [x.lstrip("0") for x in dates[-2:]] != tail:
            raise ValueError("dairy week columns do not match report dates")
        prior, now = (float(x.lstrip("*")) for x in prices[-2:])
    else:
        raise ValueError("unsupported USDA food report")
    if not (0 <= (published - end).days <= 8 and prior > 0 and now > 0):
        raise ValueError("USDA date or price out of range")
    return {"reference_date": end.isoformat(), "published_on": published.isoformat(),
            "prior_reference_date": prior_day.isoformat() if prior_day else None,
            "price": now, "prior_price": prior, "change_pct": round((now / prior - 1) * 100, 4),
            "comparison": "prior_reporting_week_not_retail_cpi"}


def read_report(key, pdf):
    from pypdf import PdfReader
    from pypdf.errors import PyPdfError
    if not pdf.startswith(b"%PDF-") or len(pdf) > MAX_BYTES:
        raise ValueError("invalid USDA PDF")
    try:
        pages = PdfReader(io.BytesIO(pdf)).pages
        required = 2 if key == "cheese" else 1
        if not required <= len(pages) <= 12:
            raise ValueError("unexpected USDA PDF page count")
        return parse(key, *(p.extract_text(extraction_mode="layout") for p in pages[:required]))
    except PyPdfError as exc:
        raise ValueError("unable to read USDA PDF") from exc


def download(url):
    with urlopen(Request(url, headers={"Accept": "application/pdf"}), timeout=15) as response:
        return response.read(MAX_BYTES + 1)


def cpi_context(contrib, code, label):
    ref = contrib["latest_month"]
    indices = [str(i) for i, n in enumerate(contrib["nodes"]) if n.get("code") == code]
    month = contrib["baskets"]["headline"].get(ref, {})
    mom = month.get("mom", {}).get("rows", {}).get(indices[0]) if len(indices) == 1 else None
    return {"reference_period": ref, "bls_item_code": code, "label_ko": label, "headline_only": True,
            "mom_pct": mom[0] if mom else None, "estimated_contribution_pp": mom[1] if mom else None,
            "estimated_weight_pct": mom[2] if mom else None,
            "basis": "dashboard_estimate_not_official_table_6"}


def build_produce(contrib, today, load):
    from pypdf import PdfReader
    from pypdf.errors import PyPdfError

    pdf = load(PRODUCE_URL)
    if not pdf.startswith(b"%PDF-") or len(pdf) > MAX_BYTES:
        raise ValueError("invalid USDA produce PDF")
    try:
        pdf_pages = PdfReader(io.BytesIO(pdf)).pages
        if not 4 <= len(pdf_pages) <= 64:
            raise ValueError("unexpected USDA produce PDF page count")
        pages = []
        for pdf_page in pdf_pages:
            content = pdf_page.extract_text(extraction_mode="layout")
            pages.append(content)
            if any(line.strip() in SECTION_ENDS for line in content.splitlines()):
                break
    except PyPdfError as exc:
        raise ValueError("unable to read USDA produce PDF") from exc
    rows = produce_rows(today, posted(pages[0]), parse_produce(pages),
                        lambda code, label: cpi_context(contrib, code, label))
    return {"status": "observed" if any(r["status"] == "observed" for r in rows)
            else "no_comparable_ads", "rows": rows}


def build_weekly(contrib, today, load=download):
    def collect(entry):
        key, (slug, source, code, label, unit, scope) = entry
        url = f"{PDF_ROOT}{slug}.pdf"
        row = {"id": key, "unit": unit, "label_ko": scope, "latest_pdf_url": url,
               "source_url": f"https://mymarketnews.ams.usda.gov/viewReport/{source}",
               "target": cpi_context(contrib, code, label)}
        if key == "butter":
            # Some BLS contribution trees publish the parent only. Never assign
            # its weight or contribution to butter itself.
            row["parent_context"] = cpi_context(contrib, "SEFS01", "버터·마가린")
        try:
            obs = read_report(key, downloads[url].result())
            end, pub = (date.fromisoformat(obs[k]) for k in ("reference_date", "published_on"))
            # Weekly reports land 2-5 days after the week ends, so the copy still online the
            # morning before the next release is up to ~12 days old (cheese/butter on 12/09: 11).
            if not pub <= today or not 0 <= (today - end).days <= STALE_DAYS:
                raise ValueError("future or stale report")
        except (ValueError, OSError, ImportError) as exc:
            return {**row, "status": "unavailable", "diagnostic": type(exc).__name__}
        ref = end.isoformat()[:7]
        eligible = ref > contrib["latest_month"] and abs(obs["change_pct"]) >= THRESHOLD
        return {**row, "status": "observed", "observation": obs, "alert": ({
            "id": f"usda_weekly:{key}:{end.isoformat()}", "target_reference_period": ref,
            "direction": "up" if obs["change_pct"] > 0 else "down",
            "expires_on_us_eastern": (end + timedelta(days=10)).isoformat(),
            "interpretation": "wholesale_watch_not_cpi_forecast",
        } if eligible else None)}

    with ThreadPoolExecutor(max_workers=5) as pool:
        produce_task = pool.submit(build_produce, contrib, today, load)
        # Cheese and butter must use the same publication vintage.
        urls = dict.fromkeys(f"{PDF_ROOT}{r[0]}.pdf" for r in REPORTS.values())
        downloads = {url: pool.submit(load, url) for url in urls}
        rows = list(pool.map(collect, REPORTS.items()))
        try:
            produce = produce_task.result()
        except (ValueError, OSError, ImportError) as exc:
            produce = {"status": "unavailable", "diagnostic": type(exc).__name__, "rows": []}

    def rank(row):
        t = row["target"]
        return (-abs(t["estimated_contribution_pp"] or 0), -(t["estimated_weight_pct"] or 0), row["id"])
    return {"schema": "us-cpi-weekly-food-v1", "threshold_pct": THRESHOLD, "rows": sorted(rows, key=rank),
            "retail_produce": {**produce, "source_url": PRODUCE_SOURCE, "rows": sorted(produce["rows"], key=rank),
                               "minimum_ads_each_week": MIN_ADS, "threshold_pct": MIN_MOVE_PCT,
                               "price_basis": "USDA national conventional advertised promotion; excludes AK/HI",
                               "forecast_active": False}}
