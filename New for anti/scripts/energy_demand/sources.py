"""Free Korean fuel statistics and archived NOAA NMME-issued weather."""

import csv
import io
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime

import fitz
import numpy as np
import requests
from scipy.io import netcdf_file

KEEI = "https://kesis.keei.re.kr"
KEEI_LIST = KEEI + "/board.es?bid=0013&mid=a10301010000"
PORTAL = "https://www.data.go.kr"
KOGAS = PORTAL + "/data/15049902/fileData.do"
NOAA = "https://ftp.cpc.ncep.noaa.gov/NMME"
KOREA_POINTS = [(37.57, 126.98), (36.35, 127.38), (35.87, 128.60), (35.16, 126.85), (35.18, 129.07)]


RETRY_STATUS = {429, 500, 502, 503, 504}


def get(url, attempts=4, pause=5, **kwargs):
    """GET with retries. NOAA's archive drops reads mid-body under load: one timeout used to
    abort a whole build after minutes of downloads, so the body is read inside the retry."""
    stream = kwargs.get("stream", False)
    for attempt in range(1, attempts + 1):
        try:
            response = requests.get(url, timeout=(20, 90), **kwargs)
            if response.status_code in RETRY_STATUS and attempt < attempts:
                raise requests.ConnectionError(f"HTTP {response.status_code}")
            response.raise_for_status()
            if not stream:
                response.content
            return response
        except (requests.ConnectionError, requests.Timeout, requests.exceptions.ChunkedEncodingError):
            if attempt == attempts:
                raise
            time.sleep(pause * attempt)


def publications(html):
    downloads = {}
    for issue, seq in re.findall(r"/pdfOpen\.es\?bid=0013&list_no=(\d+)&seq=(\d+)", html):
        downloads.setdefault(issue, []).append(f"{KEEI}/boardDownload.es?bid=0013&list_no={issue}&seq={seq}")
    for part in html.split('<ul class="tit">')[1:]:
        if "에너지통계월보" not in part.split("</ul>", 1)[0]:
            continue
        stamp = re.search(r"등록일</strong>\s*(\d{4}/\d{2}/\d{2})", part)
        issue = re.search(r'data-list-no="(\d+)"', part)
        if stamp and issue and issue[1] in downloads:
            published = date.fromisoformat(stamp[1].replace("/", "-"))
            yield published, list(dict.fromkeys(downloads[issue[1]]))


def power_rows(content):
    with fitz.open(stream=content, filetype="pdf") as pdf:
        for page in pdf:
            text = page.get_text(sort=True)
            if not re.search(r"6\.[46]\s+발전연료 소비", text) or not all(
                word in text for word in ("Bituminous", "Anthracite", "LNG", "한전 및 자회사", "1,000")
            ):
                continue
            for match in re.split(r"\n\s*\n", text):
                # Years with monthly figures start with a four-digit year and a month.
                year = None
                for line in match.splitlines():
                    cols = re.sub(r"(20\d{2})[pPᵖ]", r"\1 p", line.strip()).split()
                    if len(cols) in (9, 10) and re.fullmatch(r"20\d\d", cols[0]):
                        candidate = [c for c in cols[1:] if c.lower() != "p"]
                        if len(candidate) == 8 and candidate[0].isdigit() and 1 <= int(candidate[0]) <= 12:
                            year, cols = int(cols[0]), candidate
                    if not year or len(cols) != 8 or not (cols[0].isdigit() and 1 <= int(cols[0]) <= 12):
                        continue
                    if not all(re.fullmatch(r"[\d,]+|[-–—]", col) for col in cols[1:]):
                        continue
                    def number(col):
                        return int(col.replace(",", "")) if col[0].isdigit() else 0

                    total, anthracite, coal = map(number, cols[1:4])
                    if coal > 0 and abs(total - anthracite - coal) <= 2 and number(cols[7]) > 0:
                        yield f"{year}-{int(cols[0]):02}", coal * 1000, number(cols[7]) * 1000


def power_issue(entry):
    published, urls = entry
    for url in urls:
        rows = list(power_rows(get(url).content))
        if len(rows) >= 12 and len({row[0] for row in rows}) == len(rows):
            return published, url, rows
    raise ValueError(f"No valid KEPCO monthly fuel table found for {published}")


def semiannual_publications(as_of):
    # One issue per half year provides overlapping recent-month tables.
    slots = {}
    for page in range(1, 17):
        entries = list(publications(get(f"{KEEI_LIST}&nPage={page}").text))
        if not entries:
            raise ValueError(f"Could not read KEEI publications page {page}")
        for published, urls in entries:
            if published > as_of:
                continue
            if published >= date(2021, 7, 1):
                slots.setdefault((published.year, (published.month - 1) // 6), (published, urls))
        if min(d for d, _ in entries) < date(2021, 7, 1):
            break
    return sorted(slots.values(), reverse=True)


def power_history(as_of, workers):
    with ThreadPoolExecutor(max_workers=workers) as pool:
        issues = list(pool.map(power_issue, semiannual_publications(as_of)))
    coal, gas = {}, {}
    for published, _, rows in issues:
        for month, bituminous, lng in rows:
            if month >= published.isoformat()[:7]:
                raise ValueError(f"Future KEPCO fuel row {month} in {published}")
            coal.setdefault(month, bituminous)
            gas.setdefault(month, lng)
    published, url, _ = issues[0]
    if len(coal) != month_index(max(coal)) - month_index(min(coal)) + 1:
        raise ValueError("Missing months in KEPCO actuals")
    return coal, gas, {"released_at": str(published), "url": url,
                       "editions": [{"date": str(stamp), "url": link} for stamp, link, _ in issues]}


def portal_csv(public_id):
    url = PORTAL + f"/data/{public_id}/fileData.do"
    with requests.Session() as client:
        landing = client.get(url, timeout=45)
        landing.raise_for_status()
        detail = re.search(rf"fn_fileDataDown\('{public_id}',\s*'([^']+)'", landing.text)
        if not detail:
            raise ValueError(f"Public portal download link is missing for {public_id}")
        meta = client.post(PORTAL + "/tcs/dss/selectFileDataDownload.do", timeout=45, headers={
            "X-Requested-With": "XMLHttpRequest", "Referer": url,
        }, data={"publicDataDetailPk": detail[1], "publicDataPk": public_id, "atchFileId": "",
                 "fileDetailSn": "1", "publicDataTyCode": "PR0051"})
        meta.raise_for_status()
        metadata = meta.json()
        if not metadata.get("status"):
            raise ValueError(f"Public portal file lookup failed for {public_id}")
        payload = client.get(PORTAL + "/cmm/cmm/fileDownload.do", timeout=45, params={
            "atchFileId": metadata["atchFileId"], "fileDetailSn": metadata["fileDetailSn"],
        })
        payload.raise_for_status()
    return payload.content, {"url": url,
        "released_at": metadata["dataSetFileDetailInfo"]["updtDt"][:10]}


def kogas_history():
    content, meta = portal_csv("15049902")
    return parse_kogas(content), meta


def parse_kogas(content):
    for encoding in ("utf-8-sig", "cp949"):
        try:
            text = content.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise ValueError("Invalid KOGAS file encoding")
    groups = {}
    reader = csv.DictReader(io.StringIO(text))
    for row in reader:
        year, month = int(row["년도"]), int(row["월"])
        if not 1 <= month <= 12:
            raise ValueError("Invalid KOGAS reporting month")
        values = groups.setdefault(f"{year}-{month:02}", {})
        region = row["지역본부"].strip().replace(".", "")
        if region in values:
            raise ValueError(f"Duplicate KOGAS region {region} in {year}-{month}")
        values[region] = int(row["도시가스 공급량"].replace(",", ""))
    regions = {"서울", "인천", "경기", "강원", "대전충청", "전북", "광주전남", "대구경북", "부산경남"}
    # Drop incomplete months rather than interpreting missing regions as zeros.
    return {month: sum(values.values()) for month, values in groups.items()
            if regions == values.keys() and all(v >= 0 for v in values.values())}


def nmme_url(issue, variable):
    key = issue.replace("-", "")
    return f"{NOAA}/realtime_anom/ENSMEAN/{key}0800/NMME.{variable}.{key}.ENSMEAN.anom.nc"


def month_index(month):
    year, m = map(int, month.split("-"))
    return year * 12 + m - 1


def month_name(index):
    return f"{index // 12:04}-{index % 12 + 1:02}"


def read_nmme(content, issue, variable, air_points=KOREA_POINTS):
    with netcdf_file(io.BytesIO(content), mmap=False) as dataset:
        fields = dataset.variables
        if fields["fcst"].dimensions != ("target", "lat", "lon") or fields["fcst"].units not in (b"K", b"C", b"degC"):
            raise ValueError("Unexpected NOAA NMME coordinates or units")
        lat, lon = fields["lat"].data, fields["lon"].data % 360
        origin = re.search(rb"months since (\d{4}-\d{2})", fields["target"].units)
        if not origin or fields["target"].units != fields["initial_time"].units:
            raise ValueError("Unrecognized NOAA NMME dates")
        offset = month_index(origin[1].decode())
        if offset + int(fields["initial_time"].data[0]) != month_index(issue):
            raise ValueError("NOAA initial month does not match request")
        targets = [month_name(offset + int(t)) for t in fields["target"].data]
        raw = fields["fcst"].data
        if variable == "tmp2m":
            # Equal-weight city grid points provide a regional temperature proxy.
            regions = {"air_c": np.stack([
                raw[:, np.abs(lat - y).argmin(), np.abs((lon - x + 180) % 360 - 180).argmin()]
                for y, x in air_points
            ], axis=1)}
        else:
            regions = {
                "nino34_c": raw[:, (lat >= -5) & (lat <= 5), :][:, :, (lon >= 190) & (lon <= 240)],
                "local_sst_c": raw[:, (lat >= 33) & (lat <= 37), :][:, :, (lon >= 130) & (lon <= 134)],
            }
        result = {}
        for i, target in enumerate(targets):
            record = {}
            for field, array in regions.items():
                samples = array[i].ravel()
                samples = samples[np.isfinite(samples) & (np.abs(samples) < 25)]
                if len(samples) < (min(5, len(air_points)) if variable == "tmp2m" else 10):
                    break
                record[field] = round(float(samples.mean()), 3)
            else:
                result[target] = record
    if not result:
        raise ValueError(f"No usable NOAA fields for {issue} {variable}")
    return result


def nmme_issue(issue, as_of):
    # The nominal archive date is the 8th. Last-Modified can indicate a late release.
    released = date.fromisoformat(issue + "-08")
    if released > as_of:
        return {}
    records = {}
    for variable in ("tmp2m", "tmpsfc"):
        try:
            response = get(nmme_url(issue, variable))
        except requests.HTTPError as error:
            if error.response.status_code == 404:
                if variable == "tmp2m":
                    return {}
                continue
            raise
        modified = response.headers.get("Last-Modified")
        available = max(released, datetime.strptime(modified, "%a, %d %b %Y %H:%M:%S GMT").date()) if modified else released
        if available > as_of:
            continue
        for target, signal in read_nmme(response.content, issue, variable).items():
            row = records.setdefault(target, {})
            row.update(signal)
            row["released_at"] = max(row.get("released_at", ""), str(available))
    return {target: record for target, record in records.items() if "air_c" in record}
