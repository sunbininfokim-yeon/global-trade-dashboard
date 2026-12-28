"""Read the deposit tables printed in four USGS reports (pdftotext -layout output).

Used by prospective_metals.py. Every row has one line with a latitude and a
longitude; names and commodities can wrap onto neighbouring lines.
"""
import re

CHUNK = re.compile(r"\S+(?: \S+)*")
DECIMAL = r"-?\d{1,3}\.\d+"
DMS = r"\d{1,3}(?: \d{1,3}){1,2}(?:\.\d+)? [NSEW]"


def degrees(text):
    if re.fullmatch(DECIMAL, text):
        return float(text)
    *parts, side = text.split()
    value = sum(float(p) / 60 ** i for i, p in enumerate(parts))
    return -value if side in "SW" else value


def chunks(line):
    # Some long cells leave a single space before the latitude, and a few hemisphere letters are glued on.
    line = re.sub(rf"(?<=[^\s\d]) (?=(?:\d{{1,3}} \d{{1,3}}(?: \d{{1,3}})? [NS]|{DECIMAL})\s{{3}})", "  ", line)
    line = re.sub(r"(?<=\d)(?=[NSEW]\s{3})", " ", line)
    return [(m.start(), m.group()) for m in CHUNK.finditer(line)]


def anchor(line):
    """Position of the latitude chunk when the next one is a longitude."""
    found = chunks(line)
    for i in range(len(found) - 1):
        if all(re.fullmatch(f"{DECIMAL}|{DMS}", t) for _, t in found[i:i + 2]):
            return found, i
    return None


def cell(line, start, width=4):
    """Text of a wrapped line that begins in the column at `start`."""
    return next((t for x, t in chunks(line) if abs(x - start) <= width), "")


def join(parts):
    return re.sub(r"\s+", " ", " ".join(p for p in parts if p)).strip()


def rows(text, centred=False, name_first=False):
    """Name, place (country or state), position, commodities and type of each row.

    In a centred table the other lines of a cell stand above and below its row,
    not only below.
    """
    lines = text.split("\n")
    marks = [i for i, line in enumerate(lines) if anchor(line)]
    head = None
    result = []
    columns, names, first_column = {}, {}, {}
    for i, line in enumerate(lines):
        if "Commodities" in line and re.search(r"Lat|DD|Reference|Type", line):
            head = {t: x for x, t in chunks(line)}
        columns[i] = next((x for t, x in (head or {}).items() if t.startswith("Commodities")), None)
        names[i] = next((x for t, x in (head or {}).items() if t.startswith("Deposit")), None)
        first_column[i] = min(head.values()) if head else None
    marks = [i for i in marks if columns[i] is not None]
    for n, i in enumerate(marks):
        found, k = anchor(lines[i])
        before, after = found[:k], found[k + 2:]
        start = columns[i]
        first = after[0] if after and abs(after[0][0] - start) <= 8 else None
        start = first[0] if first else start
        below = lines[i + 1:marks[n + 1] if n + 1 < len(marks) else i + 6][:5]
        above = lines[marks[n - 1] + 1 if n else max(0, i - 3):i][-1:]
        if len(before) < 2 and centred:  # the other cells stand on the neighbouring lines
            before = [before[0] if before else (first_column[i], ""), (names[i], "")]
        elif len(before) == 1:  # a long cell runs into the next one
            x, both = before[0]
            cut = both.rindex(" ") if name_first else names[i] - x
            before = [(x, both[:cut].strip()), (x + cut + name_first, both[cut:].strip())]
        if len(before) != 2:
            raise ValueError(f"Unreadable row: {lines[i]}")
        name, place = before if name_first else before[::-1]

        def wrapped(at, own):
            if centred:
                if own and not own.endswith(","):
                    return join([own])
                return join([cell(above[0], at) if above else "", own, cell(below[0], at) if below else ""])
            more = []
            for line in below:
                if "Deposit" in line and "Lat" in line or not line.strip():
                    break
                part = cell(line, at)
                if not part:
                    break
                more.append(part)
            return join([own, *more])
        kind = after[1][1] if first and len(after) > 1 else (after[0][1] if after else "")
        result.append({
            "name": wrapped(*name), "place": wrapped(*place),
            "lat": degrees(found[k][1]), "lon": degrees(found[k + 1][1]),
            "commodities": wrapped(start, first[1] if first else ""), "type": kind,
            "line": re.sub(r"\s{2,}", " | ", lines[i].strip())})
    return result

