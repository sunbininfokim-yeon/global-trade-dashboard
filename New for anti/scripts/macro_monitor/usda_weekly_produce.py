"""USDA conventional produce promotions: exact product, variety and package."""
import re
from datetime import timedelta


URL = "https://www.ams.usda.gov/mnreports/fvwretail.pdf"
SOURCE = "https://mymarketnews.ams.usda.gov/viewReport/3324"
NATIONAL = "NATIONAL CONVENTIONAL SUMMARY"
SECTION_ENDS = ("REGIONAL CONVENTIONAL DETAILS", "NATIONAL ORGANIC SUMMARY")
MIN_ADS = 3000
MIN_MOVE_PCT = 10
MAX_AGE_DAYS = 9
PRODUCTS = {
    "hass_avocados": ("Avocados Hass each", "하스 아보카도 (1개)", "SEFK04", "기타 신선 과일", "USD_per_each"),
    "broccoli_crowns": ("Broccoli CROWN CUT per lb", "브로콜리 크라운 (1lb)", "SEFL04", "기타 신선 채소", "USD_per_lb"),
    "navel_oranges": ("Oranges Navel 4 lb bag", "네이블 오렌지 (4lb 봉지)", "SEFK03", "감귤류", "USD_per_4lb_bag"),
    "grape_tomatoes": ("Tomatoes GRAPE TYPE 10 oz package", "그레이프 토마토 (10oz 팩)", "SEFL03", "토마토", "USD_per_10oz_package"),
    "romaine_hearts": ("Lettuce Romaine (Hearts) 3 count", "로메인 하트 (3개입)", "SEFL02", "상추", "USD_per_3_count"),
    "baby_carrots": ("Carrots BABY PEELED 1 lb bag", "껍질 벗긴 베이비 당근 (1lb 봉지)", "SEFL04", "기타 신선 채소", "USD_per_1lb_bag"),
    "granny_smith_apples": ("Apples Granny Smith per lb", "그래니 스미스 사과 (1lb)", "SEFK01", "사과", "USD_per_lb"),
    "bananas": ("Bananas per lb", "바나나 (1lb)", "SEFK02", "바나나", "USD_per_lb"),
    "red_seedless_grapes": ("Grapes Red Seedless per lb", "적색 씨 없는 포도 (1lb)", "SEFK04", "기타 신선 과일", "USD_per_lb"),
    "russet_potatoes": ("Potatoes RUSSET 5 lb bag", "러셋 감자 (5lb 봉지)", "SEFL01", "감자", "USD_per_5lb_bag"),
    "yellow_onions": ("Onions, Dry YELLOW 3 lb bag", "황색 양파 (3lb 봉지)", "SEFL04", "기타 신선 채소", "USD_per_3lb_bag"),
}
_HEADER = re.compile(r"^\s*(THIS WEEK)\s+(LAST WEEK)\s+(LAST YEAR)\s*$")
_PAIR = re.compile(r"\s*([\d,]+)\s+(\d+\.\d{2})\s*")


def _quote(column):
    match = _PAIR.fullmatch(column)
    if match:
        ads, price = int(match[1].replace(",", "")), float(match[2])
        if ads > 0 and price > 0:
            return ads, price
    return None


def parse_produce(pages):
    """Match by layout, never by token count: a missing last week can be blank."""
    if not pages or "Weekly Grocery Store Specialty Crops Feature Activity" not in pages[0]:
        raise ValueError("unexpected USDA specialty crop report")
    wanted = {spec[0].casefold(): item_id for item_id, spec in PRODUCTS.items()}
    national, finished, matches = False, False, {}
    for page in pages[1:]:
        columns = None
        for line in page.splitlines():
            if line.strip() in SECTION_ENDS:
                finished = national
                break
            if line.strip() == NATIONAL:
                national = True
            if not national:
                continue
            if header := _HEADER.match(line):
                # Ad counts begin near the centered labels. Leave room for
                # leftward expansion of larger numbers.
                columns = tuple(header.start(i) - 5 for i in (1, 2, 3))
            elif columns:
                start, prev, year = columns
                if item_id := wanted.get(" ".join(line[:start].split()).casefold()):
                    matches.setdefault(item_id, []).append((_quote(line[start:prev]), _quote(line[prev:year])))
        if finished:
            break
    if not finished or not matches:
        raise ValueError("USDA national conventional section unavailable")
    return {key: pairs[0] for key, pairs in matches.items() if len(pairs) == 1}


def produce_rows(today, ref, observed, context):
    if not 0 <= (today - ref).days <= MAX_AGE_DAYS:
        raise ValueError("stale or future USDA produce report")
    rows = []
    for item_id, (identity, label, code, target_label, unit) in PRODUCTS.items():
        row = {"id": item_id, "label_ko": label, "product_spec": identity, "unit": unit,
               "target": context(code, target_label), "source_url": SOURCE, "latest_pdf_url": URL}
        current, prior = observed.get(item_id, (None, None))
        if not current or not prior:
            rows.append({**row, "status": "no_comparable_ads", "alert": None})
            continue
        ads, price = current
        prior_ads, prior_price = prior
        move = round((price / prior_price - 1) * 100, 4)
        day = ref.isoformat()
        # Promotions and retailer mix can move these prices. Surface a move
        # only as context, never as a prediction.
        eligible = (min(ads, prior_ads) >= MIN_ADS and abs(move) >= MIN_MOVE_PCT
                    and day[:7] > row["target"]["reference_period"])
        rows.append({**row, "status": "observed", "observation": {
            "report_date": day, "price": price, "prior_price": prior_price,
            "ads": ads, "prior_ads": prior_ads, "change_pct": move, "comparison": "prior_advertised_week",
        }, "alert": {
            "id": f"usda_3324:{item_id}:{day}",
            "direction": "up" if move > 0 else "down",
            "target_reference_period": day[:7],
            "expires_on_us_eastern": (ref + timedelta(days=MAX_AGE_DAYS)).isoformat(),
            "interpretation": "retail_promotion_watch_not_cpi_forecast",
        } if eligible else None})
    return rows
