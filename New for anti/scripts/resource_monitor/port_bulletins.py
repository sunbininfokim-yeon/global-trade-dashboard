"""Dated public port authority PDFs. Keep only dated totals and public links."""

import hashlib
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path

from port_movements import Page, fetch
import port_local_sources as local

PARADIP = "https://paradipport.gov.in/traffic/"
BAHIA = "https://puertobahiablanca.com/situacion_operativa/posicion.pdf"
SEPT = "https://www.portsi.com/cedule-psi/"
# Official 301 destination verified 2026-12-29. Still validate the date and layout.
SEPT_PDF = "https://www.portsi.com/wp-content/uploads/2026/05/Cedule-PSI.pdf"
PORTS = {"port883": PARADIP, "port1048": BAHIA, "port1181": SEPT}
DTR = re.compile(
    r"https://paradipport\.gov\.in/uploads/20\d\d/\d\d/dtr[\w.-]+\.pdf", re.I
)


def expected_mv(text, day):
    """Listed MV arrivals on the report date and next two calendar days."""
    section = re.search(
        r"C\. EXPECTED VESS+EL\b(.*?)D\. BERTHING MOVEMENTS", text, re.S
    )
    if not section:
        return None
    n = total = 0
    stamp = None
    names = set()
    for line in section[1].splitlines():
        if re.fullmatch(r"\d{1,2}-[A-Za-z]{3}-\d{4}", line):
            try:
                stamp = datetime.strptime(line, "%d-%b-%Y").date()
            except ValueError:
                return None
            continue
        if not re.match(r"^\d+\s+", line):
            continue
        row = re.match(r"^(\d+) (MV|MT)\. (.+?) \d+\.\d+ .*? (\d\d-\d\d) \d{4}\b", line)
        if (
            not row
            or int(row[1]) != n + 1
            or not stamp
            or row[4] != stamp.strftime("%d-%m")
            or stamp < day
            or row[3] in names
        ):
            return None
        names.add(row[3])
        n += 1
        if row[2] == "MV" and (stamp - day).days < 3:
            total += 1
    return total if n and stamp and stamp >= day + timedelta(days=2) else None


def service_day(text, day):
    """Only the working table and the previous day's authority totals."""
    header = text.partition("B. VESSELS WAITING")[0]
    result = {
        "digest": hashlib.sha256(text.encode()).hexdigest(),
        "status": "missing",
        "mv": None,
    }
    prior = day - timedelta(days=1)
    for label, key in (("BERTHED", "total"), ("SAILOFF", "departures")):
        matches = re.findall(
            r"DAYS VESSEL " + label + r" :: DT:([.0-9]+) :: (\d+)\b", header
        )
        if len(matches) == 1 and matches[0][0] == prior.strftime("%d.%m.%y"):
            result[key] = int(matches[0][1])
    if "total" not in result:
        return result
    events = {}
    lines = header.splitlines()
    result["status"] = "unreadable"
    for i, line in enumerate(lines):
        if not re.match(r"^\S+ M[VT]\. ", line):
            continue
        row = re.match(
            r"^([\w/-]+) (M[VT])\. (.+?) \d\d:\d\d \d\d:\d\d (\d\d:\d\d) ", line
        )
        days = re.findall(
            r"\b\d{2}-\d{2}\b", lines[i + 1] if i + 1 < len(lines) else ""
        )
        if not row or len(days) < 3:
            return result
        berth, kind, name, clock = row.groups()
        try:
            time = datetime.strptime(clock, "%H:%M").time()
            stamp = datetime.strptime(days[2] + "-" + str(day.year), "%d-%m-%Y").date()
        except ValueError:
            return result
        if stamp > day and day.month == 1 and stamp.month == 12:
            stamp = stamp.replace(year=day.year - 1)
        cutoff = datetime.min.replace(hour=6).time()
        if (stamp == prior and time > cutoff) or (stamp == day and time <= cutoff):
            events.setdefault((kind, name, stamp, time), set()).add(berth)
    result.update(unique=len(events), status="mismatch")
    if len(events) != result["total"]:
        return result
    codes = {}
    ambiguous = 0
    for (kind, _, _, _), berths in events.items():
        if kind != "MV":
            continue
        if len(berths) > 1:
            ambiguous += 1
        else:
            code = next(iter(berths))
            codes[code] = codes.get(code, 0) + 1
    result.update(
        status="matched",
        codes=codes,
        ambiguous=ambiguous,
        mv=sum(codes.values()) + ambiguous,
    )
    return result


def paradip(text):
    stamp = re.search(r"WORKING VESSELS AS ON (\d{2}-\d{2}-\d{4}) AT 0600", text)
    block = re.search(r"B\. VESSELS WAITING AT ANCHORAGE(.*?)C\. EXPECTED", text, re.S)
    if not stamp or not block or "PARADIP PORT AUTHORITY" not in text:
        raise ValueError("invalid daily traffic update")
    ships = {}
    for line in block[1].splitlines():
        if not re.match(r"^\d+ MV\.", line):
            continue
        match = re.match(
            r"^\d+ MV\. (.+?) (?:[A-Z0-9-]+/)?(NR|R|\$) \d+\.\d+ \d+\.\d+ \d+\.\d+ (.+?) [DL] (\d+) ",
            line,
        )
        if not match:
            raise ValueError("unreadable readiness row")
        name, state, cargo, tons = match.groups()
        if state == "$" or int(tons) == 0:
            continue
        if name in ships:
            raise ValueError("duplicate vessel")
        ships[name] = (state, cargo)
    if not ships:
        raise ValueError("no confirmed waiting rows")
    day = datetime.strptime(stamp[1], "%d-%m-%Y").date()
    return dict(
        kind="paradip",
        day=str(day),
        expected3=expected_mv(text, day),
        service=service_day(text, day),
        anchor=len(ships),
        ready=sum(x == "R" for x, _ in ships.values()),
        coal=sum("COAL" in c for _, c in ships.values()),
    )


def bahia(text):
    day = re.search(r"POSICION DE BUQUES\s+(\d{2}-\d{2}-\d{4})", text)
    section = re.search(r"BUQUES EN FONDEADERO(.*?)MOVIMIENTOS PREVISTOS", text, re.S)
    if not day or not section or "Bahía Blanca" not in text:
        raise ValueError("invalid Bahia Blanca bulletin")
    lines = [
        x
        for x in section[1].splitlines()
        if re.match(r"^\d{2}/\d{2}/\d{4} \d\d:\d\d ", x)
    ]
    if (
        not lines
        or any("Fond." not in x for x in lines)
        or len(set(lines)) != len(lines)
    ):
        raise ValueError("incomplete anchorage section")
    grain = sum(
        bool(re.search(r"\b(TRIGO|MAIZ|SOJA|CEBADA|SORGO|MALTA)\b", x)) for x in lines
    )
    return dict(
        kind="bahia",
        day=str(datetime.strptime(day[1], "%d-%m-%Y").date()),
        anchor=len(lines),
        grain=grain,
    )


def sept(text):
    stamp = re.search(r"CED\d+\s+(20\d\d-\d\d-\d\d)", text)
    if not stamp or "1. Minerai de fer" not in text or "SHIP DOCK BERTH" not in text:
        raise ValueError("unknown schedule")
    day = date.fromisoformat(stamp[1])
    months = "janv févr mars avr mai juin juil août sept oct nov déc".split()
    count = 0
    seen = 0
    for line in text.splitlines():
        if not re.search(r"\b1C \d", line):
            continue
        m = re.match(r"(\d+)-([a-zéû]+)\.? \d+:\d+ ", line.lower())
        if not m:
            raise ValueError("unknown schedule date")
        month = months.index(m[2].replace("dec", "déc")) + 1
        when = date(day.year + int(day.month == 12 and month == 1), month, int(m[1]))
        seen += 1
        count += 0 <= (when - day).days < 7
    if not seen:
        raise ValueError("missing iron ore rows")
    return dict(kind="sept", day=str(day), ore=count)


def extract(raw):
    # The parser process receives no CI credentials or API keys.
    import io
    import resource

    if sys.platform == "linux":
        resource.setrlimit(resource.RLIMIT_AS, (512 * 1024**2, 512 * 1024**2))
    if len(sys.argv) > 1:
        sys.path.insert(0, sys.argv[1])
    from pypdf import PdfReader

    pdf = PdfReader(io.BytesIO(raw))
    cargo = len(sys.argv) > 2 and sys.argv[2] == "weekly-za"
    if not 1 <= len(pdf.pages) <= (30 if cargo else 18):
        raise ValueError("page count")
    if cargo:
        return " ".join(" ".join(page.extract_text().split()) for page in pdf.pages)
    return "\n".join(
        " ".join(line.split())
        for page in pdf.pages
        for line in page.extract_text(extraction_mode="layout").splitlines()
        if line.strip()
    )


def download_pdf(url):
    return subprocess.check_output(
        [
            "curl",
            "-fsSL",
            "--proto-redir",
            "=https",
            "--max-filesize",
            "3000000",
            "--max-time",
            "20",
            url,
        ]
    )


def read(url, lib):
    try:
        raw = download_pdf(url)
    except subprocess.CalledProcessError as exc:
        if exc.returncode != 28:
            raise
        raw = download_pdf(SEPT_PDF if url == SEPT else url)
    if not raw.startswith(b"%PDF"):
        raise ValueError("not PDF")
    return subprocess.check_output(
        [sys.executable, "-B", __file__, lib]
        + (["weekly-za"] if local.PDF.fullmatch(url) else []),
        input=raw,
        timeout=18,
        env={"PATH": os.defpath, "PYTHONIOENCODING": "utf-8"},
        stderr=subprocess.DEVNULL,
    ).decode()


def update(pid, now, lib, previous):
    url = PORTS[pid]
    if pid == "port883":
        urls = list(
            dict.fromkeys(x for x in Page(fetch(url)).links if DTR.fullmatch(x))
        )
        if not urls:
            raise ValueError("missing daily bulletin")
        data = paradip(read(urls[0], lib))
        url = urls[0]
        # Recover intervening publication days following a missed daily run.
        additions = []
        scheduled = {}
        throughput = {}
        last = previous.get("day", data["day"])
        for link in urls[1:5]:
            if (
                date.fromisoformat(data["day"]) - date.fromisoformat(last)
            ).days <= 1 or link == previous.get("url"):
                break
            try:
                row = paradip(read(link, lib))
                if last < row["day"] < data["day"]:
                    additions.append([row["day"], row["ready"], link])
                    throughput[row["day"]] = dict(row["service"], url=link)
                    if row.get("expected3") is not None:
                        scheduled[row["day"]] = row["expected3"]
                else:
                    break
            except Exception:
                break
        data["catchup"] = additions
        if throughput:
            data["previousService"] = throughput
        if scheduled:
            data["previousExpected"] = scheduled
    else:
        data = (bahia if pid == "port1048" else sept)(read(url, lib))
    if data["day"] > str(now.date()) or data["day"] < previous.get("day", ""):
        raise ValueError("report date")
    return dict(data, at=now.isoformat(), url=url)


def collect(ports, old, now):
    targets = PORTS.keys() & ports.keys()
    week = local.TERMINALS.keys() & ports.keys()
    if not targets and not week:
        return
    for k in week:
        ports[k].pop("saWeekly", None)
        prev = old.get(k, {}).get("saWeekly")
        if prev:
            ports[k]["saWeekly"] = dict(prev, fallback=True)
    for k in targets:
        prev = old.get(k, {}).get("bulletin")
        ports[k].pop("bulletin", None)
        if prev:
            ports[k]["bulletin"] = dict(prev, fallback=True)
    with tempfile.TemporaryDirectory() as tmp:
        lib = ""
        if os.getenv("GITHUB_ACTIONS") == "true":
            lib = tmp
            try:
                subprocess.run(
                    [
                        sys.executable,
                        "-I",
                        "-m",
                        "pip",
                        "--isolated",
                        "install",
                        "--disable-pip-version-check",
                        "--no-deps",
                        "--only-binary=:all:",
                        "--require-hashes",
                        "--target",
                        tmp,
                        "-r",
                        str(Path(__file__).with_name("port_pdf_requirements.txt")),
                    ],
                    check=True,
                    timeout=60,
                    env={"PATH": os.defpath},
                )
            except (OSError, subprocess.SubprocessError):
                print("::warning::PDF reader unavailable")
                return
        with ThreadPoolExecutor(max_workers=4) as pool:
            weekly = (
                pool.submit(local.reports, old, now, lambda url: read(url, lib))
                if week
                else None
            )
            jobs = {
                k: pool.submit(update, k, now, lib, old.get(k, {}).get("bulletin", {}))
                for k in targets
            }
            for pid, job in jobs.items():
                try:
                    ports[pid]["bulletin"] = job.result()
                except Exception as exc:
                    print(f"::warning::bulletin {pid} {type(exc).__name__}")

            if weekly:
                try:
                    for pid, group in weekly.result().items():
                        if pid in week:
                            ports[pid]["saWeekly"] = group
                except Exception as exc:
                    print(f"::warning::SAAFF {type(exc).__name__}")


if __name__ == "__main__":
    print(extract(sys.stdin.buffer.read()))
